"""The run's cost summary reports what was measured, and says so when nothing was."""

from types import SimpleNamespace

from finwiz.infrastructure.monitoring.cost_monitor import CostMonitor


def _usage(prompt=1000, completion=200, requests=1, cached=0):
    return SimpleNamespace(prompt_tokens=prompt, completion_tokens=completion, successful_requests=requests, cached_prompt_tokens=cached)


def test_costs_tokens_and_calls_add_up_per_name():
    monitor = CostMonitor()
    monitor.record_usage("deep_analysis_stock", _usage(cached=400), cost_usd=0.01)
    monitor.record_usage("deep_analysis_stock", _usage(), cost_usd=0.02)
    monitor.record_usage("research_swot", _usage(), cost_usd=0.05)

    summary = monitor.get_cost_summary()

    assert round(summary["total_cost"], 4) == 0.08 and summary["call_count"] == 3
    stock = summary["per_crew"]["deep_analysis_stock"]
    assert stock["calls"] == 2 and stock["cost_known"] is True
    assert stock["tokens"] == {"prompt": 2000, "completion": 400, "cached": 400}


def test_one_unknown_cost_makes_that_name_unknown(caplog):
    monitor = CostMonitor()
    monitor.record_usage("research_news", _usage(), cost_usd=0.01)
    monitor.record_usage("research_news", _usage())
    assert monitor.get_cost_summary()["per_crew"]["research_news"]["cost_known"] is False

    with caplog.at_level("INFO"):
        monitor.log_cost_summary()
    assert "cost n/a" in caplog.text


def test_empty_usage_is_not_a_call():
    monitor = CostMonitor()
    monitor.record_usage("x", _usage(0, 0, 0), cost_usd=0.0)
    assert monitor.get_cost_summary() == {"total_cost": 0.0, "call_count": 0, "per_crew": {}}


def test_an_unmeasured_run_does_not_claim_zero_usage(caplog):
    monitor = CostMonitor()
    monitor.record_cache_hit("research_swot")
    with caplog.at_level("INFO"):
        monitor.log_cost_summary()
    assert "no LLM usage measured" in caplog.text and "research_swot 1" in caplog.text
