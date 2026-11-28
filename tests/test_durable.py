import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from agentflow.engine import RunEngine
from agentflow.holiday import TransientToolError, public_holidays
from agentflow.planner import DEMO_REQUEST, DEMO_STEPS, TransientPlannerError
from agentflow.state import Journal, StateConflict


HOLIDAY = {"id": "listing", "tool": "public_holidays", "arguments": {"country": "AT", "year": "2026"}}


def proposal(*steps):
    return json.dumps({"steps": steps})


class JournalTests(unittest.TestCase):
    def setUp(self):
        root = Path(".runtime/tests")
        root.mkdir(parents=True, exist_ok=True)
        self.temp = TemporaryDirectory(dir=root)
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "runs.db"
        self.journal = Journal(self.path)

    def start(self, engine, planner):
        state, request = engine.create("alice", DEMO_REQUEST)
        engine.start("alice", state["run_id"], request, planner)
        return self.journal.get("alice", state["run_id"])

    def test_planning_retry_usage_and_storage_without_user_prompt(self):
        planner = Mock()
        planner.usage = {"totalTokenCount": 14}
        planner.propose.side_effect = [TransientPlannerError("temporary"), proposal(*DEMO_STEPS)]
        state = self.start(RunEngine(self.journal), planner)
        self.assertEqual(state["status"], "succeeded")
        self.assertEqual(state["planning_attempts"], 2)
        self.assertEqual(state["model_usage"], {"totalTokenCount": 28})
        self.assertEqual(state["trace"][-1]["output"], {"value": 16})
        self.assertNotIn(DEMO_REQUEST, json.dumps(state))
        self.assertGreaterEqual(state["duration_ms"], 0)
        self.assertIsNone(self.journal.get("bob", state["run_id"]))

    def test_repeated_invalid_plan_stops_before_any_tool(self):
        planner = Mock(propose=Mock(return_value='{"steps":[]}'), usage={})
        state = self.start(RunEngine(self.journal), planner)
        self.assertEqual(state["status"], "failed")
        self.assertEqual(planner.propose.call_count, 2)
        self.assertFalse(state["trace"])

    def test_replan_accepts_a_valid_replacement_before_dispatch(self):
        planner = Mock(propose=Mock(side_effect=['{"steps":[]}', proposal(*DEMO_STEPS)]), usage={})
        state = self.start(RunEngine(self.journal), planner)
        self.assertEqual(state["status"], "succeeded")
        self.assertEqual(state["planning_attempts"], 2)

    def test_resume_after_worker_loss_skips_committed_steps(self):
        engine = RunEngine(self.journal)
        state, request = engine.create("alice", DEMO_REQUEST)
        planner = Mock(propose=Mock(return_value=proposal(*DEMO_STEPS)), usage={})
        first_invoke = engine._invoke

        def interrupt(state, token, step_id, tool_name, args):
            if step_id == "marker":
                raise SystemExit
            return first_invoke(state, token, step_id, tool_name, args)

        with patch.object(engine, "_invoke", side_effect=interrupt), self.assertRaises(SystemExit):
            engine.start("alice", state["run_id"], request, planner)
        with self.assertRaises(StateConflict):
            engine.resume("alice", state["run_id"])
        with self.journal.connection() as connection:
            connection.execute("UPDATE runs SET lease_until=0")
        restarted = RunEngine(Journal(self.path))
        restarted.resume("alice", state["run_id"])
        result = self.journal.get("alice", state["run_id"])
        self.assertEqual(result["status"], "succeeded")
        started = [event["step_id"] for event in result["events"] if event["kind"] == "step_started"]
        self.assertEqual(started, [step["id"] for step in DEMO_STEPS])
        self.assertEqual(result["trace"][-1]["output"], {"value": 16})

    def test_budget_is_checked_before_tool_dispatch(self):
        planner = Mock(propose=Mock(return_value=proposal(*DEMO_STEPS)), usage={})
        with patch("agentflow.engine.perf_counter", side_effect=[0, 46]):
            state = self.start(RunEngine(self.journal), planner)
        self.assertEqual(state["status"], "failed")
        self.assertFalse(state["trace"])

    def test_disabled_connector_cannot_be_selected(self):
        planner = Mock(propose=Mock(return_value=proposal(HOLIDAY)), usage={})
        state = self.start(RunEngine(self.journal), planner)
        self.assertEqual(state["status"], "failed")
        self.assertFalse(state["trace"])

    def test_approval_is_owner_scoped_and_bound_then_consumed_once(self):
        engine = RunEngine(self.journal, include_external=True)
        planner = Mock(propose=Mock(return_value=proposal(HOLIDAY)), usage={})
        with patch("agentflow.holiday.build_opener") as unused_handler:
            state = self.start(engine, planner)
        unused_handler.assert_not_called()
        self.assertEqual(state["status"], "awaiting_approval")
        self.assertFalse(state["trace"])
        args = ("alice", state["run_id"], "listing", state["approval"]["digest"], "approve")
        with self.assertRaises(StateConflict):
            engine.approve("bob", *args[1:])
        with self.assertRaises(StateConflict):
            engine.approve(*args[:3], "0" * 64, "approve")
        engine.approve(*args)
        with self.assertRaises(StateConflict):
            engine.approve(*args)
        with patch("agentflow.holiday.build_opener") as opener:
            transport = opener.return_value.open
            transport.side_effect = [TransientToolError("tried once"), transport.return_value]
            transport.return_value.__enter__.return_value.read.return_value = b'[{"date":"2026-01-06"},{"date":"2026-01-01"}]'
            engine.resume("alice", state["run_id"])
        self.assertEqual(transport.call_count, 2)
        result = self.journal.get("alice", state["run_id"])
        self.assertEqual(result["status"], "succeeded")
        self.assertEqual(result["trace"][0]["output"], {"entry_count": 2, "first_date": "2026-01-01"})
        self.assertIn("2 listed public holidays", result["answer"])
        kinds = [event["kind"] for event in result["events"]]
        self.assertEqual(kinds.count("approval_consumed"), 1)
        self.assertEqual(kinds.count("step_retry"), 1)

    def test_expired_approval_never_dispatches(self):
        engine = RunEngine(self.journal, include_external=True)
        planner = Mock(propose=Mock(return_value=proposal(HOLIDAY)), usage={})
        state = self.start(engine, planner)
        with patch("agentflow.engine.time", return_value=state["approval"]["expires_at"] + 1):
            with self.assertRaises(StateConflict):
                engine.approve("alice", state["run_id"], "listing", state["approval"]["digest"], "approve")
        result = self.journal.get("alice", state["run_id"])
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["trace"])

    def test_declined_approval_preserves_prior_success(self):
        engine = RunEngine(self.journal, include_external=True)
        planner = Mock(propose=Mock(return_value=proposal(DEMO_STEPS[0], HOLIDAY)), usage={})
        state = self.start(engine, planner)
        engine.approve("alice", state["run_id"], "listing", state["approval"]["digest"], "deny")
        result = self.journal.get("alice", state["run_id"])
        self.assertEqual(result["status"], "partial")
        self.assertIn("notebook costs $4", result["answer"])
        self.assertEqual(len(result["trace"]), 1)


class ConnectorTests(unittest.TestCase):
    def test_fixed_endpoint_and_validated_input(self):
        with patch("agentflow.holiday.build_opener") as opener:
            transport = opener.return_value.open
            transport.return_value.__enter__.return_value.read.return_value = b'[{"date":"2026-01-01"}]'
            self.assertEqual(public_holidays("AT", "2026"), {"entry_count": 1, "first_date": "2026-01-01"})
            with self.assertRaises(ValueError):
                public_holidays("../AT", "2026")
        request = transport.call_args.args[0]
        self.assertEqual(request.full_url, "https://date.nager.at/api/v3/PublicHolidays/2026/AT")
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(transport.call_args.kwargs["timeout"], 4)
        self.assertIsNone(opener.call_args.args[0].redirect_request(None, None, 302, None, {}, "https://other.invalid"))
        transport.assert_called_once()

    def test_connector_rejects_malformed_payloads_and_does_not_retry_permanent_errors(self):
        with patch("agentflow.holiday.build_opener") as opener:
            transport = opener.return_value.open
            for raw in (b'[{"date":"2027-01-01"}]', b'{}', b' ' * 65537):
                transport.return_value.__enter__.return_value.read.return_value = raw
                with self.assertRaises(ValueError):
                    public_holidays("AT", "2026")
            transport.side_effect = HTTPError("", 503, "busy", {}, None)
            with self.assertRaises(TransientToolError):
                public_holidays("AT", "2026")
