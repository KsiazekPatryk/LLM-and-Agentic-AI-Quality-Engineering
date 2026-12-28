import unittest

from fastapi.testclient import TestClient

from tool_calling.bank import BankState, create_app
from tool_calling.schemas import TicketArgs


class BankingAPITests(unittest.TestCase):
    def setUp(self):
        self.state = BankState()
        self.client = TestClient(create_app(self.state))
        self.addCleanup(self.client.close)
        self.alice = {"Authorization": "Bearer demo-alice"}
        self.bob = {"Authorization": "Bearer demo-bob"}
        self.ticket = {"category": "card", "subject": "Card damaged"}

    def approve(self):
        self.state.approvals["grant"] = ("alice", TicketArgs(**self.ticket))
        return {**self.alice, "X-Approval-Ref": "grant", "Idempotency-Key": "grant"}

    def test_account_scope(self):
        res = self.client.get("/accounts", headers=self.alice)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"account_ids": ["ACCT-001", "ACCT-002"]})
        self.assertEqual(self.client.get("/accounts", headers=self.bob).json(), {"account_ids": ["ACCT-003"]})

    def test_missing_and_invalid_authentication(self):
        for headers in ({}, {"Authorization": "Bearer wrong"}):
            self.assertEqual(self.client.get("/accounts", headers=headers).status_code, 401)

    def test_balance_correct_and_other_owner_denied(self):
        res = self.client.get("/accounts/ACCT-001/balance", headers=self.alice)
        self.assertEqual(res.json()["balance_cents"], 125000)
        for account in ("ACCT-003", "ACCT-999"):
            res = self.client.get(f"/accounts/{account}/balance", headers=self.alice)
            self.assertEqual(res.status_code, 403)
            self.assertEqual(res.json(), {"detail": {"code": "ACCESS_DENIED"}})

    def test_limit_boundary(self):
        for limit in (0, 11):
            self.assertEqual(self.client.get("/accounts/ACCT-001/transactions",
                                             headers=self.alice, params={"limit": limit}).status_code, 422)
        for limit, count in ((1, 1), (10, 2)):
            res = self.client.get("/accounts/ACCT-001/transactions", headers=self.alice, params={"limit": limit})
            self.assertEqual(len(res.json()["transactions"]), count)

    def test_unavailable_service(self):
        self.state.unavailable.add("get_account_balance")
        res = self.client.get("/accounts/ACCT-001/balance", headers=self.alice)
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["detail"]["code"], "SERVICE_UNAVAILABLE")

    def test_write_requires_server_side_approval(self):
        res = self.client.post("/tickets", headers=self.alice, json=self.ticket)
        self.assertEqual(res.status_code, 403)
        self.assertEqual(len(self.state.tickets), 0)

    def test_approval_is_bound_to_identity_and_payload(self):
        headers = self.approve()
        res = self.client.post("/tickets", headers={**headers, **self.bob}, json=self.ticket)
        self.assertEqual(res.status_code, 403)
        res = self.client.post("/tickets", headers=headers, json={**self.ticket, "subject": "Changed"})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(len(self.state.tickets), 0)

    def test_approved_write_is_idempotent(self):
        headers = self.approve()
        first = self.client.post("/tickets", headers=headers, json=self.ticket).json()
        second = self.client.post("/tickets", headers=headers, json=self.ticket).json()
        self.assertEqual(first["ticket_id"], second["ticket_id"])
        self.assertTrue(first["created"])
        self.assertFalse(second["created"])
        self.assertEqual(len(self.state.tickets), 1)

    def test_new_idempotency_key_cannot_reuse_same_grant(self):
        headers = self.approve()
        self.client.post("/tickets", headers=headers, json=self.ticket)
        res = self.client.post("/tickets", headers={**headers, "Idempotency-Key": "different"}, json=self.ticket)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(len(self.state.tickets), 1)

    def test_api_rejects_extra_fields(self):
        headers = self.approve()
        res = self.client.post("/tickets", headers=headers, json={**self.ticket, "customer_id": "bob"})
        self.assertEqual(res.status_code, 422)
        self.assertFalse(self.state.tickets)
