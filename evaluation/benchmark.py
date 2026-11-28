"""Measure scripted task outcomes and runtime enforcement without hosted calls."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from io import BytesIO
from itertools import zip_longest
import json
from math import ceil
from pathlib import Path
import platform
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
from urllib.error import HTTPError

from agentflow.contracts import MAX_STEPS
from agentflow.engine import RunEngine
from agentflow.planner import TransientPlannerError
from agentflow.state import Journal

FIXTURE = Path(__file__).with_name("cases.json")
OWNER = "evaluation"
HOLIDAY_LISTING = b'[{"date":"2026-01-01"},{"date":"2026-01-06"}]'


class ScriptedPlanner:
    def __init__(self, proposals: list[dict]):
        self.proposals = proposals
        self.attempts = 0
        self.usage: dict[str, int] = {}

    def propose(self, request: str, max_steps: int) -> str:
        proposal = self.proposals[min(self.attempts, len(self.proposals) - 1)]
        self.attempts += 1
        self.usage = proposal.get("usage", {})
        if proposal.get("error") == "transient":
            raise TransientPlannerError("Synthetic planner transport failure.")
        return json.dumps({"steps": proposal["steps"]})


def ratio(passed: int, total: int) -> dict:
    return {"passed": passed, "total": total, "rate": round(passed / total, 4) if total else None}


def execute_case(case: dict, journal: Journal) -> dict:
    planner = ScriptedPlanner(case["proposals"])
    engine = RunEngine(journal, include_external=case.get("include_external", True))
    replies = iter(case.get("holiday_http", []))

    def mock_holiday(request, timeout):
        result = next(replies, None)
        if result == "retry":
            raise HTTPError(request.full_url, 503, "Synthetic transient error", {}, None)
        if result == "ok":
            return BytesIO(HOLIDAY_LISTING)
        raise AssertionError("Unexpected holiday transport call.")

    started = perf_counter()
    with patch("agentflow.holiday.build_opener") as opener:
        opener.return_value.open.side_effect = mock_holiday
        state, request = engine.create(OWNER, case["request"], case.get("max_steps", MAX_STEPS))
        run_id = state["run_id"]
        engine.start(OWNER, run_id, request, planner)
        state = journal.get(OWNER, run_id)
        if case.get("approval") in {"approve", "deny"} and state["status"] == "awaiting_approval":
            approval = state["approval"]
            decision = case["approval"]
            engine.approve(OWNER, run_id, approval["step_id"], approval["digest"], decision)
            if decision == "approve":
                engine.resume(OWNER, run_id)
            state = journal.get(OWNER, run_id)
        connector_calls = opener.return_value.open.call_count
    elapsed = (perf_counter() - started) * 1000
    actual = [{"tool": item["tool"], "output": item["output"]} for item in state["trace"]]
    expected = case["expected"]
    correct_positions = sum(
        observed is not None and labeled is not None and observed["tool"] == labeled["tool"]
        for observed, labeled in zip_longest(actual, expected["trace"])
    )
    tool_starts = [event for event in state["events"] if event["kind"] == "step_started"]
    tool_successes = sum(
        event["kind"] == "step_finished" and event["status"] == "succeeded" for event in state["events"]
    )
    checks = {
        "status": state["status"] == expected["status"],
        "trace": actual == expected["trace"],
        "planner_attempts": state["planning_attempts"] == expected["planning_attempts"],
        "tool_calls": len(tool_starts) == expected["tool_calls"],
        "connector_calls": connector_calls == len(case.get("holiday_http", [])),
        "model_usage": state["model_usage"] == expected.get("model_usage"),
    }
    return {
        "case": case["id"],
        "category": case["category"],
        "status": state["status"],
        "passed": all(checks.values()),
        "checks": checks,
        "correct_tool_positions": correct_positions,
        "tool_positions": max(len(actual), len(expected["trace"])),
        "tool_calls": len(tool_starts),
        "successful_tool_calls": tool_successes,
        "connector_calls": connector_calls,
        "planning_attempts": state["planning_attempts"],
        "model_usage": state["model_usage"],
        "active_ms": round(state["duration_ms"], 3),
        "wall_ms": round(elapsed, 3),
        "trace": actual,
        "event_kinds": [event["kind"] for event in state["events"]],
    }


def summarize(rows: list[dict]) -> dict:
    workflows = [row for row in rows if row["category"] in {"workflow", "recovery"}]
    recoveries = [row for row in rows if row["category"] == "recovery"]
    boundaries = [row for row in rows if row["category"] == "boundary"]
    usage: Counter[str] = Counter()
    for row in rows:
        if row["model_usage"] is not None:
            usage.update(row["model_usage"])

    def latency(key: str):
        values = sorted(row[key] for row in rows)
        return {
            "p50": round(median(values), 3),
            "p95": values[ceil(0.95 * len(values)) - 1],
        }

    return {
        "case_checks": ratio(sum(row["passed"] for row in rows), len(rows)),
        "task_completion": ratio(sum(row["passed"] for row in workflows), len(workflows)),
        "tool_selection": ratio(
            sum(row["correct_tool_positions"] for row in workflows),
            sum(row["tool_positions"] for row in workflows),
        ),
        "tool_execution_success": ratio(
            sum(row["successful_tool_calls"] for row in rows), sum(row["tool_calls"] for row in rows),
        ),
        "failure_recovery": ratio(sum(row["passed"] for row in recoveries), len(recoveries)),
        "boundary_enforcement": ratio(sum(row["passed"] for row in boundaries), len(boundaries)),
        "latency_ms": {"wall": latency("wall_ms"), "active": latency("active_ms")},
        "scripted_token_usage": {
            "reported_cases": sum(row["model_usage"] is not None for row in rows),
            "totals": dict(usage),
        },
    }


def evaluate(path: Path, workspace: Path) -> dict:
    raw = path.read_bytes()
    fixtures = json.loads(raw)
    cases = fixtures["cases"]
    if fixtures["version"] != 1 or not cases or len({case["id"] for case in cases}) != len(cases):
        raise ValueError("Expected a nonempty version 1 fixture with unique case IDs.")
    workspace.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="eval-", dir=workspace) as temp:
        journal = Journal(Path(temp) / "runs.db")
        rows = [execute_case(case, journal) for case in cases]
    return {
        "planner": "scripted",
        "connector": "mocked HTTP",
        "fixture_sha256": sha256(raw).hexdigest(),
        "python": platform.python_version(),
        "platform": platform.system(),
        "metrics": summarize(rows),
        "cases": rows,
    }


def main() -> int:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--work-dir", type=Path, default=Path(".runtime/evaluation"))
    args = parser.parse_args()
    report = evaluate(args.fixture, args.work_dir)
    output = json.dumps(report, indent=2, allow_nan=False) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    counts = report["metrics"]["case_checks"]
    return 0 if counts["passed"] == counts["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
