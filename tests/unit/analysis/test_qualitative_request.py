"""One LLM call per holding: what is sent, what is retried, what fails and what degrades."""

import json

import httpx
import pytest

from finwiz.analysis import qualitative_request as module
from finwiz.analysis._helpers import _build_prompt_inputs
from finwiz.analysis.deep_analysis_pipeline import AnalysisContext
from finwiz.analysis.stages._ledger import RunLedger
from finwiz.analysis.stages._resilience import StageContext
from finwiz.analysis.stages.qualify import qualify
from finwiz.infrastructure.monitoring import cost_monitor
from finwiz.infrastructure.research import openrouter_structured as transport
from finwiz.schemas.stage_contract import StageOutcome
from tests.unit.analysis.test_helpers import _make_quant

GOOD = {"fundamental_context": {"industry_analysis": "Le secteur change.", "growth_drivers": ["IA"], "competitive_positioning": "Solide.", "management_assessment": "Stable."}}


def _reply(content: str, finish: str = "stop") -> httpx.Response:
    body = {"choices": [{"message": {"content": content}, "finish_reason": finish}], "usage": {"prompt_tokens": 4000, "completion_tokens": 3000, "cost": 0.004}}
    return httpx.Response(200, json=body)


@pytest.fixture
def send(mocker, monkeypatch):
    """Answer the real request code from a list of canned replies; return the requests it sent."""
    for name in ("LLM_MODEL_DEEP_ANALYSIS", "LLM_MODEL_MINI", "LLM_MODEL_STANDARD", "MODEL", "LLM_REASONING_EFFORT", "LLM_MAX_TOKENS_DEEP_ANALYSIS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    mocker.patch.object(module, "backoff_delay", return_value=0.0)
    monitor = cost_monitor.CostMonitor()
    mocker.patch.object(cost_monitor, "_token_monitor", monitor)

    def install(*replies):
        queue, seen = list(replies), []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(json.loads(request.content))
            reply = queue.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply

        mocker.patch.object(transport, "_build_client", side_effect=lambda timeout: httpx.AsyncClient(transport=httpx.MockTransport(handler), timeout=timeout))
        return seen, monitor

    return install


@pytest.fixture
def inputs():
    return _build_prompt_inputs(AnalysisContext(ticker="TEST", asset_class="stock", company_name="Test Co"), _make_quant())


def test_the_request_carries_model_cap_effort_and_schema_but_no_search(send, inputs, monkeypatch):
    monkeypatch.setenv("LLM_MODEL_MINI", "openrouter/deepseek/some-model")
    seen, monitor = send(_reply(json.dumps(GOOD)))

    raw = module.request_qualitative(inputs, "stock")

    assert raw.fundamental_context.growth_drivers == ["IA"]
    body = seen[0]
    assert body["model"] == "deepseek/some-model"  # the gateway prefix is ours, not OpenRouter's
    assert body["max_tokens"] == 16_384
    assert body["reasoning"] == {"effort": "low"}
    assert "plugins" not in body
    assert body["response_format"]["json_schema"]["strict"] is True
    assert "Test Co" in body["messages"][1]["content"]
    assert monitor.get_cost_summary()["per_crew"]["deep_analysis_stock"] == {
        "cost": 0.004,
        "calls": 1,
        "tokens": {"prompt": 4000, "completion": 3000, "cached": 0},
        "cost_known": True,
    }


def test_the_dedicated_model_wins_and_effort_none_sends_nothing(send, inputs, monkeypatch):
    monkeypatch.setenv("LLM_MODEL_MINI", "a/mini")
    monkeypatch.setenv("LLM_MODEL_DEEP_ANALYSIS", "b/deep")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "none")
    seen, _ = send(_reply(json.dumps(GOOD)))
    module.request_qualitative(inputs, "stock")
    assert seen[0]["model"] == "b/deep" and "reasoning" not in seen[0]


@pytest.mark.parametrize("first", [httpx.Response(503), httpx.ConnectError("down"), _reply('{"cut": ', finish="length")])
def test_a_bad_first_attempt_is_retried(send, inputs, first):
    seen, _ = send(first, _reply(json.dumps(GOOD)))
    assert module.request_qualitative(inputs, "stock") is not None
    assert len(seen) == 2


def _stage(tmp_path, mocker):
    extras = {"analysis_ctx": AnalysisContext(ticker="TEST", asset_class="stock", company_name="Test Co")}
    mocker.patch("finwiz.config.performance.performance_config.is_maximum_speed_mode", return_value=False)
    ctx = StageContext(ticker="TEST", run_id="r", ledger=RunLedger(run_id="r", artifact_dir=tmp_path), extras=extras)
    return qualify(ctx, _make_quant(), {})


def test_an_outage_fails_the_stage(send, tmp_path, mocker):
    """Degrading here would let a run without any AI pass the coverage gate."""
    seen, _ = send(*[httpx.Response(503)] * 3)
    result = _stage(tmp_path, mocker)
    assert result.provenance.outcome is StageOutcome.FAILED
    assert "HTTP 503" in result.provenance.reason
    assert len(seen) == 3


@pytest.mark.parametrize("content", ["not json", "{}"])
def test_an_unusable_answer_degrades_the_stage(send, tmp_path, mocker, content):
    send(*[_reply(content)] * 3)
    result = _stage(tmp_path, mocker)
    assert result.provenance.outcome is StageOutcome.DEGRADED
    assert result.payload.investment_synthesis is not None  # the labelled Python text


def test_the_budget_cancels_the_request(send, inputs, mocker):
    """The crew ran in a thread that a timeout could not stop; it kept spending after the holding was given up."""
    import asyncio

    finished = []

    async def slow(**_):
        await asyncio.sleep(5)
        finished.append(True)

    send()
    mocker.patch.object(module, "openrouter_request", slow)
    mocker.patch.object(module, "AI_BUDGET_S", 0.05)
    with pytest.raises(TimeoutError):
        module.request_qualitative(inputs, "stock")
    assert finished == []
