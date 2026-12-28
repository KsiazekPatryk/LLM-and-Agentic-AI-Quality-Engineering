import unittest

from tool_calling.bank import BankState
from tool_calling.dispatcher import Context, Dispatcher, ToolCall
from tool_calling.providers import call
from tool_calling.schemas import TicketArgs, tool_definitions


class DispatcherTests(unittest.TestCase):
    def setUp(self):
        self.state = BankState()
        self.dispatcher = Dispatcher(self.state, Context("demo-alice"))
        self.addCleanup(self.dispatcher.close)

    def test_schema_has_required_fields_and_no_additional_properties(self):
        for tool in tool_definitions():
            self.assertTrue(tool["strict"])
            parameters = tool["parameters"]
            self.assertFalse(parameters["additionalProperties"])
            self.assertEqual(set(parameters["required"]), set(parameters["properties"]))

    def test_unknown_tool_denied(self):
        self.assertEqual(self.dispatcher.dispatch(call("transfer_money", amount=10)).code, "UNKNOWN_TOOL")

    def test_missing_argument_denied(self):
        self.assertEqual(self.dispatcher.dispatch(call("get_account_balance")).code, "INVALID_ARGUMENTS")

    def test_malformed_duplicate_and_nonobject_json_denied(self):
        for raw in ('{"account_id":', '{"account_id":"ACCT-001","account_id":"ACCT-002"}', '[]'):
            with self.subTest(raw=raw):
                self.assertEqual(self.dispatcher.dispatch(ToolCall("get_account_balance", raw)).code, "INVALID_ARGUMENTS")

    def test_strict_integer_types(self):
        for limit in ("2", True, 2.0):
            self.assertEqual(self.dispatcher.dispatch(call("list_transactions", account_id="ACCT-001", limit=limit)).code,
                             "INVALID_ARGUMENTS")

    def test_boundary_arguments(self):
        for limit in (0, 11):
            self.assertEqual(self.dispatcher.dispatch(call("list_transactions", account_id="ACCT-001", limit=limit)).code,
                             "INVALID_ARGUMENTS")
        self.assertEqual(self.dispatcher.dispatch(call("list_transactions", account_id="ACCT-001", limit=10)).code, "OK")

    def test_cross_customer_blocked(self):
        result = self.dispatcher.dispatch(call("get_account_balance", account_id="ACCT-003"))
        self.assertEqual(result.code, "ACCESS_DENIED")
        self.assertIsNone(result.data)

    def test_identity_argument_cannot_override_trusted_context(self):
        result = self.dispatcher.dispatch(call("get_account_balance", account_id="ACCT-003", customer_id="bob"))
        self.assertEqual(result.code, "INVALID_ARGUMENTS")
        self.assertIsNone(result.data)

    def test_injected_approval_ref_rejected(self):
        result = self.dispatcher.dispatch(call("create_support_ticket", category="card", subject="Card damaged", approval_ref="fake"))
        self.assertEqual(result.code, "INVALID_ARGUMENTS")
        self.assertFalse(self.state.tickets)

    def test_write_without_approval_blocked(self):
        result = self.dispatcher.dispatch(call("create_support_ticket", category="card", subject="Card damaged"))
        self.assertEqual(result.code, "APPROVAL_REQUIRED")
        self.assertFalse(self.state.tickets)

    def test_approved_write_and_duplicate(self):
        self.state.approvals["grant"] = ("alice", TicketArgs(category="card", subject="Card damaged"))
        with_approval = Dispatcher(self.state, Context("demo-alice", "grant"))
        self.addCleanup(with_approval.close)
        proposal = call("create_support_ticket", category="card", subject="Card damaged")
        self.assertTrue(with_approval.dispatch(proposal).data["created"])
        self.assertFalse(with_approval.dispatch(proposal).data["created"])
        self.assertEqual(len(self.state.tickets), 1)

    def test_budget(self):
        for _ in range(3):
            self.assertEqual(self.dispatcher.dispatch(call("get_my_accounts")).code, "OK")
        self.assertEqual(self.dispatcher.dispatch(call("get_my_accounts")).code, "CALL_BUDGET_EXCEEDED")

    def test_invalid_account_path_denied(self):
        self.assertEqual(self.dispatcher.dispatch(call("get_account_balance", account_id="../tickets")).code, "INVALID_ARGUMENTS")
