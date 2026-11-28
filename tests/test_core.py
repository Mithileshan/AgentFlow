import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import MagicMock, patch

from agentflow.contracts import PlanError, parse_plan
from agentflow.planner import DEMO_REQUEST, DEMO_STEPS, DemoPlanner, GeminiPlanner, PlannerUnavailable
from agentflow.runner import run
from agentflow.tools import TOOLS


def encoded(*steps):
    return json.dumps({"steps": steps})


def calculation(step_id, left, right=2, operation="multiply"):
    return {
        "id": step_id, "tool": "calculate",
        "arguments": {"operation": operation, "left": left, "right": right},
    }


class StubPlanner:
    def __init__(self, raw):
        self.raw = raw

    def propose(self, request, max_steps):
        return self.raw


class PlanTests(unittest.TestCase):
    def test_demo_completes_three_tools_and_returns_all_evidence(self):
        result = run(DEMO_REQUEST, DemoPlanner())
        self.assertEqual(result.status, "succeeded")
        self.assertEqual(len(result.trace), 5)
        self.assertEqual({step.tool for step in result.trace}, set(TOOLS))
        self.assertEqual(result.trace[-1].output, {"value": 16})
        self.assertIn("sum(12, 4) = 16 [total]", result.answer)

    def test_forward_reference_or_cycle_is_rejected_before_dispatch(self):
        for source in ("later", "first"):
            with self.subTest(source=source), patch("agentflow.runner.TOOLS") as registry:
                result = run("run", StubPlanner(encoded(
                    calculation("first", {"step": source, "field": "value"}), calculation("later", 3),
                )))
                self.assertEqual(result.status, "failed")
                self.assertFalse(result.trace)
                registry.__getitem__.assert_not_called()

    def test_output_field_type_must_match(self):
        wrong_field = {
            "id": "lookup", "tool": "catalog_lookup",
            "arguments": {"item": {"step": "first", "field": "value"}},
        }
        with self.assertRaises(PlanError):
            parse_plan(encoded(calculation("first", 5), wrong_field))

    def test_rejects_entire_plan_on_unknown_tool_after_valid_prefix(self):
        raw = encoded(calculation("first", 5), {
            "id": "second", "tool": "unregistered_action", "arguments": {},
        })
        with patch("agentflow.runner.TOOLS") as registry:
            result = run("run", StubPlanner(raw))
        registry.__getitem__.assert_not_called()
        self.assertEqual(result.status, "failed")
        self.assertFalse(result.trace)

    def test_step_and_shape_bounds(self):
        malformed = [
            encoded(calculation("x", True)),
            encoded(calculation("x", float("nan"))),
            encoded(calculation("x", 1e20)),
            encoded(calculation("x", 4), calculation("x", 5)),
            encoded({**calculation("x", 4), "extra": False}),
            encoded(),
            '{"steps":[],"steps":[]}',
        ]
        for raw in malformed:
            with self.subTest(raw=raw), self.assertRaises(PlanError):
                parse_plan(raw)
        with self.assertRaises(PlanError):
            parse_plan(encoded(*DEMO_STEPS), max_steps=4)

    def test_tool_error_preserves_prior_results_and_skips_remaining_steps(self):
        raw = encoded(calculation("first", 3), calculation("broken", 7, 0, "divide"),
                      calculation("skipped", 3))
        result = run("run", StubPlanner(raw))
        self.assertEqual(result.status, "partial")
        self.assertEqual([step.status for step in result.trace], ["succeeded", "failed"])
        self.assertIn("= 6 [first]", result.answer)
        self.assertNotIn("skipped", result.answer)

    def test_invalid_request_and_step_cap_never_call_provider(self):
        planner = MagicMock()
        for request, limit in [("", 2), ("run", 11)]:
            with self.assertRaises(ValueError):
                run(request, planner, limit)
        planner.propose.assert_not_called()

    def test_cli_smoke_with_no_network(self):
        result = subprocess.run(
            [sys.executable, "-m", "agentflow", "demo", "--json"],
            cwd=Path(__file__).resolve().parents[1],
            capture_output=True, text=True, check=True,
        )
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "succeeded")
        self.assertEqual(payload["trace"][-1]["output"], {"value": 16})


class GeminiTests(unittest.TestCase):
    def test_structured_response_only_uses_fixed_host_and_header_credential(self):
        with patch("agentflow.planner.build_opener") as opener:
            transport = opener.return_value.open
            transport.return_value.__enter__.return_value.read.return_value = json.dumps(
                {"candidates": [{"finishReason": "STOP", "content": {"parts": [
                    {"thought": True}, {"text": encoded(*DEMO_STEPS)},
                ]}}]},
            ).encode()
            result = run(DEMO_REQUEST, GeminiPlanner("test-credential"))
        self.assertEqual(result.status, "succeeded")
        transport.assert_called_once()
        request = transport.call_args.args[0]
        self.assertEqual(request.host, "generativelanguage.googleapis.com")
        self.assertNotIn("test-credential", request.full_url)
        self.assertEqual(request.get_header("X-goog-api-key"), "test-credential")
        payload = json.loads(request.data)
        self.assertEqual(payload["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(payload["contents"][0]["parts"][0]["text"], DEMO_REQUEST)

    def test_invalid_model_cannot_override_destination(self):
        with self.assertRaises(PlannerUnavailable):
            GeminiPlanner("test-credential", "gemini-2.5-flash-lite/../../other")

    def test_provider_failure_is_sanitized(self):
        with patch("agentflow.planner.build_opener") as opener:
            opener.return_value.open.side_effect = TimeoutError("test-credential")
            result = run(DEMO_REQUEST, GeminiPlanner("test-credential"))
        self.assertEqual(result.status, "failed")
        self.assertFalse(result.trace)
        self.assertNotIn("test-credential", result.error)


if __name__ == "__main__":
    unittest.main()
