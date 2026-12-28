import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from llm_benchmark.dataset import Case
from llm_benchmark.providers import OpenAIProvider


class OpenAIProviderContractTests(unittest.TestCase):
    def test_maps_response_contract_without_network(self):
        response = SimpleNamespace(
            status="completed", output_text="READY", model="resolved-model",
            usage=SimpleNamespace(input_tokens=12, output_tokens=1)
        )
        fake_client = Mock()
        fake_client.responses.create.return_value = response
        fake_sdk = SimpleNamespace(OpenAI=Mock(return_value=fake_client))
        case = Case("INS-001", "instruction", "Only the word", "Say READY",
                    {"type": "exact", "expected": "READY"})
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-placeholder"}):
            with patch.dict(sys.modules, {"openai": fake_sdk}):
                provider = OpenAIProvider("test-model")
                result = provider.generate(case)
        fake_client.responses.create.assert_called_once_with(
            model="test-model", instructions="Only the word", input="Say READY", store=False
        )
        self.assertEqual(result.text, "READY")
        self.assertEqual(result.input_tokens, 12)
        self.assertEqual(result.output_tokens, 1)
        self.assertEqual(result.resolved_model, "resolved-model")

    def test_missing_api_key_rejected(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "OPENAI_API_KEY"):
                OpenAIProvider("test-model")
