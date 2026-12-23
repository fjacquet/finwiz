"""Contract tests for the crewai-custom-tools seam: what FinWiz relies on, without CrewAI."""

import importlib.util

import pytest
from crewai_custom_tools import PerplexitySearchTool, YahooFinanceTickerInfoTool
from crewai_custom_tools.core.base_tool import BaseTool
from crewai_custom_tools.core.results import ToolResultError, err, ok, parse_tool_result

from finwiz.tools.quantitative_analysis_tool import QuantitativeAnalysisTool


def test_no_agent_framework_is_installed():
    """ADR-017. One of these coming back means a dependency dragged it in."""
    assert [name for name in ("crewai", "litellm", "chromadb", "langchain") if importlib.util.find_spec(name)] == []


def test_our_tools_and_theirs_share_one_base_class():
    assert issubclass(YahooFinanceTickerInfoTool, BaseTool)
    assert issubclass(QuantitativeAnalysisTool, BaseTool)


def test_envelope_roundtrip():
    assert parse_tool_result(ok({"price": 1.5})) == {"price": 1.5}
    with pytest.raises(ToolResultError, match="boom"):
        parse_tool_result(err("boom"))


def test_perplexity_fails_fast_without_key(monkeypatch):
    monkeypatch.delenv("PERPLEXITY_API_KEY", raising=False)
    monkeypatch.delenv("PPLX_API_KEY", raising=False)
    with pytest.raises(ValueError):
        PerplexitySearchTool()
