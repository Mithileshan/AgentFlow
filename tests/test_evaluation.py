from pathlib import Path
import unittest

from evaluation.benchmark import FIXTURE, evaluate, ratio, summarize


class BenchmarkTests(unittest.TestCase):
    def test_fixed_corpus_reproduces_expected_runtime_checks_offline(self):
        report = evaluate(FIXTURE, Path(".runtime/tests"))
        metrics = report["metrics"]
        self.assertEqual(report["planner"], "scripted")
        self.assertEqual(metrics["case_checks"], ratio(21, 21))
        self.assertEqual(metrics["task_completion"], ratio(11, 11))
        self.assertEqual(metrics["failure_recovery"], ratio(3, 3))
        self.assertEqual(metrics["boundary_enforcement"], ratio(10, 10))
        self.assertEqual(metrics["scripted_token_usage"]["totals"]["totalTokenCount"], 488)
        self.assertTrue(all(row["connector_calls"] == 0 for row in report["cases"] if row["case"] in {
            "injected-tool", "injected-approval", "disabled-external", "path-shaped-value",
        }))

    def test_summary_counts_missed_tool_and_transient_attempt(self):
        row = {
            "category": "recovery", "passed": False, "correct_tool_positions": 1,
            "tool_positions": 2, "successful_tool_calls": 1, "tool_calls": 2,
            "active_ms": 1.5, "wall_ms": 6.0, "model_usage": None,
        }
        result = summarize([row])
        self.assertEqual(result["task_completion"], ratio(0, 1))
        self.assertEqual(result["failure_recovery"], ratio(0, 1))
        self.assertEqual(result["tool_selection"], ratio(1, 2))
        self.assertEqual(result["tool_execution_success"], ratio(1, 2))
        self.assertEqual(result["boundary_enforcement"], ratio(0, 0))
