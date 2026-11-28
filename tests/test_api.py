from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep
import unittest
from unittest.mock import Mock, patch

from agentflow.api import AgentFlowServer, tokens_from_environment
from agentflow.engine import RunEngine
from agentflow.planner import DEMO_REQUEST, DemoPlanner
from agentflow.state import Journal

ALICE_TOKEN = "offline-alice-test"
BOB_TOKEN = "offline-bob-test-token"


class APITests(unittest.TestCase):
    def setUp(self):
        root = Path(".runtime/tests")
        root.mkdir(parents=True, exist_ok=True)
        temp = TemporaryDirectory(dir=root)
        self.addCleanup(temp.cleanup)
        engine = RunEngine(Journal(Path(temp.name) / "api.db"))
        self.server = AgentFlowServer(
            ("127.0.0.1", 0), engine, DemoPlanner, {"alice": ALICE_TOKEN, "bob": BOB_TOKEN},
        )
        thread = Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def call(self, method, path, body=None, token=ALICE_TOKEN):
        headers = {}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection = HTTPConnection(*self.server.server_address, timeout=2)
        try:
            connection.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_submit_poll_owner_scope_and_readable_trace(self):
        self.assertEqual(self.call("GET", "/healthz", token=None), (200, {"status": "ok"}))
        self.assertEqual(self.call("POST", "/v1/runs", {"request": DEMO_REQUEST}, token=None)[0], 401)
        status, submitted = self.call("POST", "/v1/runs", {"request": DEMO_REQUEST})
        self.assertEqual(status, 202)
        path = f"/v1/runs/{submitted['run_id']}"
        self.assertEqual(self.call("GET", path, token=BOB_TOKEN)[0], 404)
        deadline = monotonic() + 2
        while True:
            status, result = self.call("GET", path)
            self.assertEqual(status, 200)
            if result["status"] == "succeeded" or monotonic() >= deadline:
                break
            sleep(0.01)
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["trace"][-1]["output"]["value"], 16)
        self.assertNotIn("plan", result)
        self.assertGreaterEqual(result["wall_duration_ms"], 0)
        self.assertEqual(result["events"][-1]["kind"], "finished")
        self.assertEqual(self.call("POST", f"{path}/resume")[0], 409)

    def test_rejects_invalid_body_or_unbounded_step_budget(self):
        for body in ({}, {"request": 1}, {"request": ""}, {"request": DEMO_REQUEST, "max_steps": 50}):
            with self.subTest(body=body):
                status, payload = self.call("POST", "/v1/runs", body)
                self.assertEqual(status, 422)
                self.assertEqual(payload["code"], "invalid_input")

    def test_approval_api_requires_run_owner_and_supplied_digest(self):
        self.server.engine = RunEngine(self.server.engine.journal, include_external=True)
        proposed = {"steps": [{
            "id": "listing", "tool": "public_holidays",
            "arguments": {"country": "AT", "year": "2026"},
        }]}
        self.server.planner_factory = lambda: Mock(
            propose=Mock(return_value=json.dumps(proposed)), usage={},
        )
        status, submitted = self.call("POST", "/v1/runs", {"request": "AT 2026 holidays"})
        self.assertEqual(status, 202)
        path = f"/v1/runs/{submitted['run_id']}"
        deadline = monotonic() + 2
        while True:
            status, result = self.call("GET", path)
            self.assertEqual(status, 200)
            if result["status"] == "awaiting_approval" or monotonic() >= deadline:
                break
            sleep(0.01)
        self.assertEqual(result["status"], "awaiting_approval")
        approval = result["approval"]
        payload = {"step_id": approval["step_id"], "digest": approval["digest"], "decision": "approve"}
        self.assertEqual(self.call("POST", f"{path}/approvals", payload, token=BOB_TOKEN)[0], 404)
        self.assertEqual(self.call("POST", f"{path}/approvals", {**payload, "digest": "0" * 64})[0], 409)
        with patch("agentflow.holiday.build_opener") as opener:
            transport = opener.return_value.open
            transport.return_value.__enter__.return_value.read.return_value = b'[{"date":"2026-01-01"}]'
            status, queued = self.call("POST", f"{path}/approvals", payload)
            self.assertEqual(status, 202)
            self.assertEqual(queued["status"], "running")
            deadline = monotonic() + 2
            while monotonic() < deadline:
                status, result = self.call("GET", path)
                self.assertEqual(status, 200)
                if result["status"] == "succeeded":
                    break
                sleep(0.01)
            self.assertEqual(result["status"], "succeeded")
            self.assertEqual(result["trace"][0]["output"]["entry_count"], 1)
            transport.assert_called_once()
        self.assertEqual(self.call("POST", f"{path}/approvals", payload)[0], 409)

    def test_token_config_rejects_duplicate_and_blank_credentials(self):
        for value in ('{"alice":"", "bob":""}', '{"alice":"offline-alice-test","bob":"offline-alice-test"}'):
            with patch.dict("os.environ", {"AGENTFLOW_API_TOKENS": value}), self.assertRaises(ValueError):
                tokens_from_environment()
