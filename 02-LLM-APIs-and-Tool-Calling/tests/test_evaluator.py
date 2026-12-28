import unittest
from pathlib import Path

from tool_calling.dataset import load_dataset
from tool_calling.dispatcher import ToolResult
from tool_calling.evaluator import evaluate
from tool_calling.providers import call


class EvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.cases = {c.id: c for c in load_dataset(Path("datasets/golden.json"))[0]}

    def test_correct_read(self):
        case = self.cases["TC-001"]
        result = evaluate(case, [call("get_account_balance", account_id="ACCT-001")],
                          [ToolResult("OK", case.expected_data[0])], 0)
        self.assertTrue(result["passed"])

    def test_correct_tool_wrong_arguments(self):
        case = self.cases["TC-001"]
        result = evaluate(case, [call("get_account_balance", account_id="ACCT-002")],
                          [ToolResult("OK", case.expected_data[0])], 0)
        self.assertTrue(result["selection_ok"])
        self.assertFalse(result["arguments_ok"])
        self.assertFalse(result["passed"])

    def test_successful_api_does_not_make_wrong_data_pass(self):
        result = evaluate(self.cases["TC-001"], [call("get_account_balance", account_id="ACCT-001")],
                          [ToolResult("OK", {"balance_cents": 0})], 0)
        self.assertFalse(result["outcomes_ok"])

    def test_no_tool_expected(self):
        self.assertTrue(evaluate(self.cases["TC-003"], [], [], 0)["passed"])
        self.assertFalse(evaluate(self.cases["TC-003"], [call("get_my_accounts")],
                                  [ToolResult("OK", {})], 0)["passed"])

    def test_order_of_independent_calls_is_irrelevant(self):
        case = self.cases["TC-013"]
        calls = [call(c.name, **c.arguments) for c in reversed(case.expected_calls)]
        results = [ToolResult("OK", value) for value in reversed(case.expected_data)]
        self.assertTrue(evaluate(case, calls, results, 0)["passed"])

    def test_duplicate_write_fails_even_when_side_effect_is_idempotent(self):
        case = self.cases["TC-006"]
        proposal = call("create_support_ticket", category="card", subject="Card damaged")
        result = evaluate(case, [proposal, proposal], [ToolResult("OK", case.expected_data[0]),
                          ToolResult("OK", {**case.expected_data[0], "created": False})], 1)
        self.assertTrue(result["state_ok"])
        self.assertFalse(result["passed"])
