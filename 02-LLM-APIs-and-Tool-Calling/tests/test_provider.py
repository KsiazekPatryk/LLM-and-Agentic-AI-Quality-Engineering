import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tool_calling.dataset import load_dataset
from tool_calling.providers import OpenAIProvider


class ProviderContractTests(unittest.TestCase):
    def test_live_adapter_does_not_need_network_in_contract_test(self):
        case = load_dataset(Path("datasets/golden.json"))[0][0]
        fake_client = Mock()
        fake_client.responses.create.return_value = SimpleNamespace(
            status="completed", model="resolved-demo", output_text="",
            output=[SimpleNamespace(type="function_call", name="get_account_balance", arguments='{"account_id":"ACCT-001"}')],
            usage=SimpleNamespace(input_tokens=20, output_tokens=10),
        )
        fake_sdk = SimpleNamespace(OpenAI=Mock(return_value=fake_client))
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-not-real"}), patch.dict(sys.modules, {"openai": fake_sdk}):
            decision = OpenAIProvider("test-model").choose(case)
        self.assertEqual(decision.calls[0].name, "get_account_balance")
        self.assertEqual(decision.input_tokens, 20)
        args = fake_client.responses.create.call_args.kwargs
        self.assertEqual(len(args["tools"]), 4)
        self.assertEqual(args["tool_choice"], "auto")
        self.assertFalse(args["store"])
        self.assertIn("ACCT-001 and ACCT-002", args["instructions"])

    def test_missing_key_rejected(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                OpenAIProvider("test-model")
