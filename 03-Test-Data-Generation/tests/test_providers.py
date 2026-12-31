import json
import os
from types import SimpleNamespace
import pytest

from synthetic_data.models import CandidateBatch
from synthetic_data.providers import OpenAIProvider
from synthetic_data.templates import render_prompt
from synthetic_data.validation import review_generated


class FakeResponses:
    def __init__(self, plans, *, status="completed", parsed=True):
        self.by_id = {p.id:p for p in plans}
        self.calls = []
        self.status = status
        self.parsed = parsed

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        raw = json.loads(kwargs["input"])
        # Test double: consumes input contract, no network access.
        items = [{"id":x["id"], "prompt":render_prompt(self.by_id[x["id"]])} for x in raw]
        return SimpleNamespace(status=self.status,
                               output_parsed=CandidateBatch.model_validate({"items":items}) if self.parsed else None,
                               model="fixture-model", usage=SimpleNamespace(input_tokens=20, output_tokens=30))


def test_openai_protocol_and_batching_without_a_key(plans):
    responses = FakeResponses(plans)
    provider = OpenAIProvider("fixture-model", client=SimpleNamespace(responses=responses))
    result = provider.generate(plans)
    assert len(result.rows) == 30
    assert result.metadata["api_calls"] == 4
    assert result.metadata["input_tokens"] == 80
    assert result.metadata["output_tokens"] == 120
    assert len(responses.calls) == 4
    assert all(call["store"] is False for call in responses.calls)
    assert all(call["text_format"] is CandidateBatch for call in responses.calls)
    assert all("expected_code" not in item and "customer" not in item
               for call in responses.calls for item in json.loads(call["input"]))
    assert all(r.accepted for r in review_generated(plans,result.rows,"live"))


def test_api_budget_enforced_before_any_request(plans):
    responses = FakeResponses(plans)
    provider = OpenAIProvider("fixture-model", max_calls=3, client=SimpleNamespace(responses=responses))
    with pytest.raises(ValueError,match="cap"):
        provider.generate(plans)
    assert responses.calls == []


@pytest.mark.parametrize("status,parsed",[("incomplete",True),("completed",False),("failed",False)])
def test_bad_responses_fail_closed(plans,status,parsed):
    client = SimpleNamespace(responses=FakeResponses(plans,status=status,parsed=parsed))
    with pytest.raises(RuntimeError,match="Incomplete"):
        OpenAIProvider("fixture",client=client).generate(plans)


def test_missing_api_key_rejected(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY","")
    with pytest.raises(ValueError,match="OPENAI_API_KEY"):
        OpenAIProvider("fixture")


def test_missing_model_rejected():
    with pytest.raises(ValueError,match="OPENAI_MODEL"):
        OpenAIProvider("")


def test_real_sdk_adapter_with_mock_http_transport(plans):
    """Optional SDK integration: real SDK serialization/parsing, zero network."""
    openai = pytest.importorskip("openai")
    httpx = pytest.importorskip("httpx")
    plan = plans[0]
    requests = []

    def handle(request):
        requests.append(request)
        body = json.loads(request.content)
        assert request.url.path == "/v1/responses"
        assert body["model"] == "fixture-model"
        assert body["store"] is False
        assert body["text"]["format"]["type"] == "json_schema"
        return httpx.Response(200, json={
            "id":"resp-test","object":"response","created_at":0,"model":"fixture-model",
            "status":"completed","error":None,"incomplete_details":None,
            "output":[{"type":"message","id":"msg-test","role":"assistant","status":"completed",
                        "content":[{"type":"output_text","annotations":[],
                                    "text":json.dumps({"items":[{"id":plan.id,"prompt":render_prompt(plan)}]})}]}],
            "usage":None,
        })

    with httpx.Client(transport=httpx.MockTransport(handle)) as http:
        with openai.OpenAI(api_key="mock-key-not-real", base_url="https://example.invalid/v1", http_client=http) as client:
            result = OpenAIProvider("fixture-model",client=client).generate([plan])
    assert len(requests) == 1
    assert len(result.rows) == 1
    assert review_generated([plan], result.rows, "live")[0].accepted


@pytest.mark.live
def test_live_openai_smoke(plans):
    if os.getenv("RUN_LIVE") != "1":
        pytest.skip("Set RUN_LIVE=1 explicitly to authorize one paid API call")
    if not os.getenv("OPENAI_API_KEY", "").strip() or not os.getenv("OPENAI_MODEL", "").strip():
        pytest.skip("Live smoke requires OPENAI_API_KEY and OPENAI_MODEL")
    pytest.importorskip("openai")
    chosen = plans[:3]  # 3 languages, just one batch
    result = OpenAIProvider(os.environ["OPENAI_MODEL"],max_calls=1).generate(chosen)
    reviews = review_generated(chosen,result.rows,"live")
    assert len(reviews) == 3 and all(r.accepted for r in reviews)
