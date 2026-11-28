"""Persist and resume validated tool runs without storing the user prompt."""

from dataclasses import asdict
from hashlib import sha256
from hmac import compare_digest
import re
from time import perf_counter, time

from .contracts import MAX_STEPS, PlanError, parse_plan, validate_request, validate_step_limit
from .holiday import TransientToolError
from .planner import Planner, PlannerUnavailable, TransientPlannerError
from .policy import new_approval
from .runner import TraceEntry, resolve, summarize
from .state import Journal, StateConflict
from .tools import tool_registry

MAX_ATTEMPTS = 2
WORK_BUDGET_MS = 45_000


class RunEngine:
    def __init__(self, journal: Journal, *, include_external: bool = False):
        self.journal = journal
        self.registry = tool_registry(include_external)

    def create(self, owner: str, request: str, max_steps: int = MAX_STEPS) -> tuple[dict, str]:
        request = validate_request(request)
        validate_step_limit(max_steps)
        return self.journal.create(owner, max_steps), request

    def start(self, owner: str, run_id: str, request: str, planner: Planner) -> None:
        state, token = self.journal.claim(owner, run_id, {"pending"})
        state["status"] = "planning"
        self.journal.save(state, token, "planning_started")
        rejected = set()
        for attempt in range(1, MAX_ATTEMPTS + 1):
            started = perf_counter()
            plan = None
            raw = None
            error = None
            retry = True
            state["planning_attempts"] = attempt
            try:
                raw = planner.propose(request, state["max_steps"])
                plan = parse_plan(raw, state["max_steps"], self.registry)
            except PlanError:
                digest = sha256(raw.encode("utf-8", errors="replace")).hexdigest() if isinstance(raw, str) else ""
                retry = digest not in rejected
                rejected.add(digest)
                error = "Planner returned an invalid or repeated proposal."
            except TransientPlannerError:
                error = "Planning service is temporarily unavailable."
            except PlannerUnavailable:
                error = "Planning service could not produce a proposal."
                retry = False
            state["duration_ms"] += (perf_counter() - started) * 1000
            for key, count in getattr(planner, "usage", {}).items():
                if type(count) is int and 0 <= count <= 10_000_000:
                    if state["model_usage"] is None:
                        state["model_usage"] = {}
                    state["model_usage"][key] = state["model_usage"].get(key, 0) + count
            self.journal.save(
                state, token, "planning_attempt", attempt=attempt,
                status="accepted" if plan is not None else "failed",
            )
            if state["duration_ms"] >= WORK_BUDGET_MS:
                self._finish(state, token, "Active work fell outside the run budget.")
                return
            if plan is not None:
                state["plan"] = raw
                state["status"] = "running"
                self.journal.save(state, token, "plan_accepted", planned_steps=len(plan))
                self._execute(state, token)
                return
            if not retry or attempt == MAX_ATTEMPTS:
                self._finish(state, token, error)
                return

    def resume(self, owner: str, run_id: str) -> None:
        state, token = self.journal.claim(owner, run_id, {"running", "planning"})
        if state["plan"] is None:
            self._finish(state, token, "Planning was interrupted. Submit the request again.")
            return
        self._execute(state, token)

    def approve(self, owner: str, run_id: str, step_id: str, digest: str, decision: str) -> None:
        if decision not in {"approve", "deny"} or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Decision or approval digest is invalid.")
        state, token = self.journal.claim(owner, run_id, {"awaiting_approval"})
        approval = state["approval"]
        if (
            approval["step_id"] != step_id
            or not compare_digest(approval["digest"], digest)
            or approval["consumed"]
        ):
            self.journal.save(state, token, "approval_rejected", release=True, reason="mismatch")
            raise StateConflict("Approval does not match the current step.")
        if approval["expires_at"] <= time():
            self._finish(state, token, "Approval expired.")
            raise StateConflict("Approval expired.")
        approval["decision"] = decision
        if decision == "deny":
            self._finish(state, token, "External operation was denied.")
            return
        state["status"] = "running"
        self.journal.save(state, token, "approved", release=True, step_id=step_id)

    def _execute(self, state: dict, token: str) -> None:
        try:
            plan = parse_plan(state["plan"], state["max_steps"], self.registry)
        except PlanError:
            self._finish(state, token, "Stored plan is incompatible with the current tool policy.")
            return
        if any(entry["status"] == "failed" for entry in state["trace"]):
            self._finish(state, token, "Tool failed; later steps were skipped.")
            return
        outputs = {entry["step_id"]: entry["output"] for entry in state["trace"]}
        for step in plan[len(outputs):]:
            if state["duration_ms"] >= WORK_BUDGET_MS:
                self._finish(state, token, "Active work fell outside the run budget.")
                return
            tool = self.registry[step.tool]
            args = {name: resolve(value, outputs) for name, value in step.arguments.items()}
            if tool.requires_approval and not self._authorize(state, token, step.id, step.tool, args):
                return
            result = self._invoke(state, token, step.id, step.tool, args)
            if result is None:
                self._finish(state, token, "Tool failed or its attempt budget was exhausted.")
                return
            outputs[step.id] = result
        self._finish(state, token)

    def _authorize(self, state: dict, token: str, step_id: str, tool: str, args: dict) -> bool:
        challenge = new_approval(state["run_id"], step_id, tool, args)
        prior = state["approval"]
        if prior is None or prior["digest"] != challenge["digest"]:
            state["approval"] = challenge
            state["status"] = "awaiting_approval"
            self.journal.save(state, token, "approval_requested", release=True, step_id=step_id)
            return False
        if prior["decision"] != "approve" or not prior["consumed"] and prior["expires_at"] <= time():
            self._finish(state, token, "Valid approval is required.")
            return False
        if not prior["consumed"]:
            prior["consumed"] = True
            self.journal.save(state, token, "approval_consumed", step_id=step_id)
        return True

    def _invoke(self, state: dict, token: str, step_id: str, tool_name: str, args: dict) -> dict | None:
        for attempt in range(state["attempts"].get(step_id, 0) + 1, MAX_ATTEMPTS + 1):
            state["attempts"][step_id] = attempt
            self.journal.save(state, token, "step_started", step_id=step_id, attempt=attempt)
            started = perf_counter()
            output = None
            retry = False
            try:
                output = self.registry[tool_name].invoke(args)
            except TransientToolError:
                retry = True
            except (ArithmeticError, ValueError):
                pass
            duration = (perf_counter() - started) * 1000
            state["duration_ms"] += duration
            if state["duration_ms"] >= WORK_BUDGET_MS:
                output = None
                retry = False
            if output is None and retry and attempt < MAX_ATTEMPTS:
                self.journal.save(state, token, "step_retry", step_id=step_id, attempt=attempt,
                                  duration_ms=round(duration, 3))
                continue
            status = "succeeded" if output is not None else "failed"
            state["trace"].append(asdict(TraceEntry(step_id, tool_name, status, args, output, round(duration, 3))))
            self.journal.save(state, token, "step_finished", step_id=step_id, attempt=attempt,
                              status=status, duration_ms=round(duration, 3))
            return output
        return None

    def _finish(self, state: dict, token: str, error: str | None = None) -> None:
        trace = [TraceEntry(**entry) for entry in state["trace"]]
        complete_steps = any(entry.output is not None for entry in trace)
        state["status"] = "succeeded" if error is None else ("partial" if complete_steps else "failed")
        state["error"] = error
        state["finished_at"] = time()
        state["answer"] = summarize(trace)
        self.journal.save(state, token, "finished", release=True, status=state["status"])
