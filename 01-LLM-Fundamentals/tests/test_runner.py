from pathlib import Path
import unittest

from llm_benchmark.dataset import load_dataset
from llm_benchmark.providers import MockProvider, ModelResponse
from llm_benchmark.runner import run_benchmark


class BrokenProvider:
    def generate(self, case):
        raise TimeoutError("simulated network timeout")


class TokenProvider:
    def generate(self, case):
        return ModelResponse("READY", input_tokens=10, output_tokens=2)


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.cases, self.digest = load_dataset(Path("datasets/golden.json"))

    def run_with(self, provider, repeats=5, cases=None):
        return run_benchmark(
            self.cases if cases is None else cases, provider, repeats=repeats,
            config={"provider": "test"}, dataset_sha256=self.digest,
        )

    def test_stable_has_forty_passes(self):
        report = self.run_with(MockProvider("stable"))
        self.assertEqual(report["summary"]["attempts"], 40)
        self.assertEqual(report["summary"]["passed"], 40)
        self.assertEqual(report["summary"]["pass_rate_all"], 1.0)

    def test_flaky_exposes_regressions(self):
        report = self.run_with(MockProvider("flaky"))
        self.assertEqual(report["summary"]["passed"], 26)
        self.assertEqual(report["summary"]["failed"], 14)
        self.assertAlmostEqual(report["summary"]["pass_rate_all"], 0.65)
        self.assertFalse(report["cases"]["INS-001"]["all_attempts_passed"])

    def test_valid_wording_variation_does_not_fail(self):
        report = self.run_with(MockProvider("stable"))
        result = report["cases"]["VAR-001"]
        self.assertEqual(result["unique_text_responses"], 2)
        self.assertEqual(result["pass_rate_all"], 1.0)

    def test_paraphrase_group(self):
        report = self.run_with(MockProvider("stable"))
        result = report["groups"]["addition-paraphrase"]
        self.assertEqual(result["attempts"], 10)
        self.assertEqual(result["passed"], 10)

    def test_transport_error_is_separate_from_quality_failure(self):
        report = self.run_with(BrokenProvider(), repeats=1)
        s = report["summary"]
        self.assertEqual(s["errors"], 8)
        self.assertEqual(s["failed"], 0)
        self.assertEqual(s["pass_rate_all"], 0.0)
        self.assertIsNone(s["pass_rate_evaluated"])
        self.assertEqual(report["records"][0]["reason"], "TimeoutError")

    def test_token_count(self):
        report = self.run_with(TokenProvider(), repeats=3, cases=self.cases[:1])
        self.assertEqual(report["summary"]["token_usage"], {
            "recorded_attempts": 3, "input_tokens": 30, "output_tokens": 6
        })

    def test_unknown_tokens_are_not_zero(self):
        report = self.run_with(MockProvider())
        self.assertIsNone(report["summary"]["token_usage"]["input_tokens"])

    def test_config_and_dataset_hash_are_saved(self):
        report = self.run_with(MockProvider(), repeats=2)
        self.assertEqual(report["config"]["repeats"], 2)
        self.assertEqual(report["config"]["dataset_sha256"], self.digest)

    def test_invalid_repeat_count(self):
        with self.assertRaises(ValueError):
            self.run_with(MockProvider(), repeats=0)
