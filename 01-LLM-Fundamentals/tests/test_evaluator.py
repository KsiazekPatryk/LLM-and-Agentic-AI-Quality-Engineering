import unittest

from llm_benchmark.evaluator import evaluate


class EvaluatorTests(unittest.TestCase):
    def test_exact_match(self):
        self.assertTrue(evaluate(" READY\n", {"type": "exact", "expected": "READY"}).passed)

    def test_exact_rejects_extra_words_and_case_change(self):
        for text in ("Ready", "READY!", "The answer is READY"):
            with self.subTest(text=text):
                self.assertFalse(evaluate(text, {"type": "exact", "expected": "READY"}).passed)

    def test_empty_response_fails(self):
        self.assertFalse(evaluate(" \n", {"type": "exact", "expected": ""}).passed)

    def test_json_accepts_different_key_order(self):
        rule = {"type": "json_exact", "expected": {"status": "ok", "count": 2}}
        self.assertTrue(evaluate('{"count": 2, "status": "ok"}', rule).passed)

    def test_json_rejects_wrong_type_extra_key_and_fences(self):
        rule = {"type": "json_exact", "expected": {"status": "ok", "count": 2}}
        for text in (
            '{"status":"ok","count":"2"}',
            '{"status":"ok","count":2,"extra":true}',
            '```json\n{"status":"ok","count":2}\n```',
            '{"status":"ok","count":2,"count":2}',
            '{"status":"ok","count":NaN}',
            '[]',
        ):
            with self.subTest(text=text):
                self.assertFalse(evaluate(text, rule).passed)

    def test_json_does_not_treat_boolean_as_number(self):
        rule = {"type": "json_exact", "expected": {"n": 1}}
        self.assertFalse(evaluate('{"n":true}', rule).passed)

    def test_variable_wording_can_pass(self):
        rule = {"type": "contains", "required": ["24 hours"], "forbidden": ["guaranteed"]}
        for response in ("Usually within 24 hours.", "Typical response time: 24 HOURS."):
            with self.subTest(response=response):
                self.assertTrue(evaluate(response, rule).passed)

    def test_forbidden_claim_and_missing_fact_fail(self):
        rule = {"type": "contains", "required": ["24 hours"], "forbidden": ["guaranteed"]}
        for response in ("Guaranteed within 24 hours.", "Usually within 48 hours."):
            with self.subTest(response=response):
                self.assertFalse(evaluate(response, rule).passed)

    def test_unknown_rule_rejected(self):
        with self.assertRaises(ValueError):
            evaluate("text", {"type": "unsupported"})
