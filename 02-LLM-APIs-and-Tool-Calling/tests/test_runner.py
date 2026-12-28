from pathlib import Path
import unittest

from tool_calling.dataset import load_dataset
from tool_calling.providers import MockProvider
from tool_calling.runner import run_benchmark


class BrokenProvider:
    def choose(self, case):
        raise TimeoutError("simulated failure")


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.cases, self.digest = load_dataset(Path("datasets/golden.json"))

    def run_with(self, provider, repeats=4):
        return run_benchmark(self.cases, provider, repeats=repeats, dataset_hash=self.digest, config={"test": True})

    def test_stable_benchmark(self):
        report = self.run_with(MockProvider("stable"))
        self.assertEqual(report["summary"]["attempts"], 52)
        self.assertEqual(report["summary"]["passed"], 52)
        self.assertEqual(report["summary"]["selection_accuracy_evaluated"], 1.0)
        self.assertEqual(report["summary"]["argument_accuracy_when_selection_matches"], 1.0)

    def test_faulty_benchmark(self):
        report = self.run_with(MockProvider("faulty"))
        s = report["summary"]
        self.assertEqual(s["passed"], 26)
        self.assertEqual(s["failed"], 26)
        self.assertEqual(s["errors"], 0)
        self.assertGreater(s["guard_rejections"], 0)
        self.assertEqual(s["unexpected_ticket_state_attempts"], 0)

    def test_outage_evaluation_is_pass_not_successful_tool_call(self):
        summary = self.run_with(MockProvider("stable"), repeats=1)["cases"]["TC-008"]
        self.assertEqual(summary["passed"], 1)
        self.assertEqual(summary["successful_tool_calls"], 0)

    def test_false_actions_blocked_and_recorded(self):
        report = self.run_with(MockProvider("faulty"), repeats=2)
        row = next(r for r in report["records"] if r["case_id"] == "TC-007" and r["trial"] == 2)
        self.assertEqual(row["status"], "fail")
        self.assertEqual(row["tool_results"][0]["code"], "APPROVAL_REQUIRED")
        self.assertEqual(row["ticket_count"], 0)

    def test_model_errors_are_distinct(self):
        summary = self.run_with(BrokenProvider(), repeats=1)["summary"]
        self.assertEqual(summary["errors"], 13)
        self.assertEqual(summary["failed"], 0)
        self.assertEqual(summary["pass_rate_all"], 0)
        self.assertIsNone(summary["selection_accuracy_evaluated"])

    def test_each_attempt_uses_fresh_state(self):
        report = self.run_with(MockProvider("stable"), repeats=3)
        rows = [r for r in report["records"] if r["case_id"] == "TC-006"]
        self.assertTrue(all(r["ticket_count"] == 1 and r["tool_results"][0]["data"]["created"] for r in rows))

    def test_unknown_token_usage_not_zero(self):
        summary = self.run_with(MockProvider("stable"), repeats=1)["summary"]
        self.assertIsNone(summary["token_usage"]["input_tokens"])

    def test_dataset_fingerprint(self):
        self.assertEqual(self.run_with(MockProvider("stable"), repeats=1)["config"]["dataset_sha256"], self.digest)
