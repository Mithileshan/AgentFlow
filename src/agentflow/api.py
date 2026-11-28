"""Small authenticated HTTP service for durable AgentFlow runs."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
import re
import sqlite3
from threading import BoundedSemaphore
from uuid import uuid4

from .contracts import MAX_STEPS, unique_object
from .engine import RunEngine
from .state import StateConflict

MAX_BODY = 8192
RUN_ROUTE = re.compile(r"/v1/runs/([a-f0-9]{32})(?:/(approvals|resume))?\Z")


class Busy(RuntimeError):
    """The local work queue has reached capacity."""


def tokens_from_environment() -> dict[str, str]:
    try:
        tokens = json.loads(os.getenv("AGENTFLOW_API_TOKENS", "{}"), object_pairs_hook=unique_object)
        if not isinstance(tokens, dict) or not 1 <= len(tokens) <= 20:
            raise ValueError
        if any(
            not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,31}", owner)
            or type(token) is not str or not 16 <= len(token) <= 256
            or not token.isascii() or any(char.isspace() or not char.isprintable() for char in token)
            for owner, token in tokens.items()
        ) or len(set(tokens.values())) != len(tokens):
            raise ValueError
        return tokens
    except (ValueError, RecursionError):
        raise ValueError("Set AGENTFLOW_API_TOKENS to a JSON object of unique owner-to-token entries.") from None


class AgentFlowServer(ThreadingHTTPServer):
    def __init__(self, address, engine: RunEngine, planner_factory, tokens: dict[str, str]):
        super().__init__(address, Handler)
        self.engine = engine
        self.planner_factory = planner_factory
        self.tokens = {owner: sha256(token.encode()).digest() for owner, token in tokens.items()}
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="agentflow-run")
        self.capacity = BoundedSemaphore(8)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address

    def owner(self, authorization: str) -> str | None:
        if not authorization.startswith("Bearer ") or len(authorization) > 263:
            return None
        digest = sha256(authorization[7:].encode()).digest()
        for owner, token in self.tokens.items():
            if compare_digest(token, digest):
                return owner
        return None

    def enqueue(self, prepare) -> dict:
        if not self.capacity.acquire(blocking=False):
            raise Busy
        try:
            response, operation = prepare()
            if operation is None:
                self.capacity.release()
            else:
                self.executor.submit(self._work, operation)
        except BaseException:
            self.capacity.release()
            raise
        return response

    def _work(self, operation) -> None:
        try:
            operation()
        except StateConflict:
            logging.info("Run worker did not acquire or retain its lease.")
        except Exception:
            logging.error("Run worker stopped before writing a final state.")
        finally:
            self.capacity.release()

    def server_close(self) -> None:
        super().server_close()
        self.executor.shutdown()


class Handler(BaseHTTPRequestHandler):
    server: AgentFlowServer

    def log_message(self, format, *args):
        pass

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self.reply(200, {"status": "ok"})
            return
        self.dispatch()

    def do_POST(self) -> None:
        self.dispatch()

    def dispatch(self) -> None:
        owner = self.server.owner(self.headers.get("Authorization", ""))
        if owner is None:
            self.error(401, "unauthenticated", "Valid bearer credentials required.")
            return
        try:
            if self.command == "POST" and self.path == "/v1/runs":
                self.submit(owner)
                return
            match = RUN_ROUTE.fullmatch(self.path)
            if match is None:
                self.error(404, "not_found", "Run or route not found.")
                return
            run_id, action = match.groups()
            state = self.server.engine.journal.get(owner, run_id)
            if state is None:
                self.error(404, "not_found", "Run or route not found.")
            elif self.command == "GET" and action is None:
                self.reply(200, run_view(state))
            elif self.command == "POST" and action == "approvals":
                self.approve(owner, state)
            elif self.command == "POST" and action == "resume":
                self.resume(owner, state)
            else:
                self.error(405, "method_not_allowed", "Method does not apply to this route.")
        except (ValueError, RecursionError):
            self.error(422, "invalid_input", "Request JSON or fields are invalid.")
        except StateConflict:
            self.error(409, "state_conflict", "Run or approval state has changed.")
        except Busy:
            self.error(503, "busy", "Run queue is full. Retry later.")
        except sqlite3.Error:
            self.error(503, "journal_unavailable", "The run journal is temporarily unavailable.")

    def read_object(self) -> dict:
        values = self.headers.get_all("Content-Length", [])
        if len(values) != 1 or not re.fullmatch(r"[0-9]{1,5}", values[0]):
            raise ValueError
        length = int(values[0])
        if (
            not 1 <= length <= MAX_BODY or self.headers.get("Transfer-Encoding")
            or self.headers.get_content_type() != "application/json"
        ):
            raise ValueError
        body = self.rfile.read(length)
        if len(body) != length:
            raise ValueError
        value = json.loads(body, object_pairs_hook=unique_object)
        if type(value) is not dict:
            raise ValueError
        return value

    def submit(self, owner: str) -> None:
        body = self.read_object()
        if type(body.get("request")) is not str or body.keys() - {"request", "max_steps"}:
            raise ValueError
        engine = self.server.engine

        def prepare():
            state, request = engine.create(owner, body["request"], body.get("max_steps", MAX_STEPS))
            run_id = state["run_id"]
            return (
                {"run_id": run_id, "status": "pending"},
                lambda: engine.start(owner, run_id, request, self.server.planner_factory()),
            )

        self.reply(202, self.server.enqueue(prepare))

    def approve(self, owner: str, state: dict) -> None:
        body = self.read_object()
        if body.keys() != {"step_id", "digest", "decision"} or any(type(value) is not str for value in body.values()):
            raise ValueError
        engine = self.server.engine
        run_id = state["run_id"]

        def prepare():
            engine.approve(owner, run_id, body["step_id"], body["digest"], body["decision"])
            if body["decision"] == "deny":
                return run_view(engine.journal.get(owner, run_id)), None
            return {"run_id": run_id, "status": "running"}, lambda: engine.resume(owner, run_id)

        self.reply(202, self.server.enqueue(prepare))

    def resume(self, owner: str, state: dict) -> None:
        if state["status"] not in {"running", "planning"}:
            raise StateConflict("Run is not resumable.")
        engine = self.server.engine
        run_id = state["run_id"]
        self.reply(202, self.server.enqueue(lambda: (
            {"run_id": run_id, "status": state["status"]},
            lambda: engine.resume(owner, run_id),
        )))

    def error(self, status: int, code: str, detail: str) -> None:
        self.reply(status, {"code": code, "message": detail, "request_id": uuid4().hex})

    def reply(self, status: int, payload: dict) -> None:
        content = json.dumps(payload, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def run_view(state: dict) -> dict:
    keys = ("run_id", "status", "answer", "error", "trace", "events", "duration_ms",
            "planning_attempts", "model_usage", "created_at", "finished_at")
    response = {key: state[key] for key in keys}
    response["duration_ms"] = round(response["duration_ms"], 3)
    if state["finished_at"] is not None:
        response["wall_duration_ms"] = round(max(0, state["finished_at"] - state["created_at"]) * 1000, 3)
    if state["status"] == "awaiting_approval":
        response["approval"] = state["approval"]
    return response
