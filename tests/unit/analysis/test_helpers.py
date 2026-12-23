# tests/unit/analysis/test_helpers.py
from __future__ import annotations

from typing import Any

from finwiz.analysis._helpers import (
    _filter_numeric_values,
    _summarize_metrics,
    _today_french,
    _truncate_text,
)


def test_today_french_returns_long_date_string() -> None:
    out = _today_french()
    assert any(month in out for month in ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"])


def test_filter_numeric_values_drops_non_numeric() -> None:
    assert _filter_numeric_values({"a": 1, "b": "x", "c": 2.5, "d": None}) == {"a": 1.0, "c": 2.5}


def test_truncate_text_caps_length() -> None:
    assert len(_truncate_text("x" * 1000, max_chars=100)) <= 100 + 3  # +3 for "..." ellipsis


def test_summarize_metrics_returns_string() -> None:
    out = _summarize_metrics({"pe_ratio": 18.5, "roe": 0.22}, max_items=10)
    assert "pe_ratio" in out


def _make_quant() -> Any:
    """Build a minimal valid QuantitativeAnalysis for testing."""
    from datetime import datetime

    from finwiz.schemas.hybrid_analysis import QuantitativeAnalysis
    from finwiz.schemas.hybrid_analysis.metadata import DataQualityMetrics

    return QuantitativeAnalysis(
        composite_score=0.65,
        fundamental_score=0.70,
        technical_score=0.60,
        risk_score=2.5,
        grade="B",
        preliminary_recommendation="HOLD",
        fundamental_metrics={"roe": 0.15},
        technical_indicators={"rsi": 55.0},
        risk_metrics={"volatility": 0.18},
        calculation_timestamp=datetime.now(),
        data_quality=DataQualityMetrics(
            completeness_score=0.9,
            freshness_score=1.0,
            accuracy_confidence=0.85,
            source_reliability=0.85,
            missing_fields=[],
        ),
        confidence_level=0.85,
        python_rationale="Solid fundamentals with stable technical signals",
    )


def test_build_prompt_inputs_with_fact_pack() -> None:
    """When fact_pack is provided, it renders to a single pre-labeled prompt block."""
    from datetime import UTC, datetime

    from finwiz.analysis._helpers import _build_prompt_inputs
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext
    from finwiz.schemas.hybrid_analysis.fact_pack import EquityFacts, FactPack

    fetched_at = datetime.now(UTC)
    fp = FactPack(
        asset_class="stock",
        details=EquityFacts(
            business_summary="Independent — divested VMware Nov 2021",
            recent_events=["Q4 earnings beat", "New CEO appointed"],
            leadership="Michael Dell (CEO), Yvonne McGill (CFO)",
        ),
        fetched_at=fetched_at,
        freshness=FactPack.derive_freshness(fetched_at),
        confidence=0.92,
        source_citations=[],
    )

    ctx = AnalysisContext(ticker="DELL", asset_class="stock", company_name="Dell Technologies")
    quant = _make_quant()
    raw: dict = {"sector": "Tech", "industry": "Hardware"}

    inputs = _build_prompt_inputs(ctx, quant, raw, fact_pack=fp)
    block = inputs["fact_pack_block"]
    assert "Independent — divested VMware Nov 2021" in block
    assert "Q4 earnings beat" in block
    assert "New CEO appointed" in block
    assert "Michael Dell" in block
    assert "fresh" in block
    assert "0.92" in block


def test_build_prompt_inputs_without_fact_pack_substitutes_unknowns() -> None:
    """When fact_pack=None, a fallback string makes the absence explicit to the AI."""
    from finwiz.analysis._helpers import _build_prompt_inputs
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext

    ctx = AnalysisContext(ticker="TEST", asset_class="stock", company_name="Test Corp")
    quant = _make_quant()
    raw: dict = {}

    inputs = _build_prompt_inputs(ctx, quant, raw, fact_pack=None)
    assert inputs["fact_pack_block"] == "Fact pack non disponible."


def test_build_prompt_inputs_asset_focus_per_asset_class() -> None:
    from finwiz.analysis._helpers import _build_prompt_inputs
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext

    quant = _make_quant()
    stock = _build_prompt_inputs(AnalysisContext(ticker="AAPL", asset_class="stock", company_name="Apple"), quant, {})
    etf = _build_prompt_inputs(AnalysisContext(ticker="VUSA.L", asset_class="etf", company_name="Vanguard"), quant, {})
    crypto = _build_prompt_inputs(AnalysisContext(ticker="BTC-USD", asset_class="crypto", company_name="Bitcoin"), quant, {})

    assert stock["asset_focus"].startswith("Analyse une action")
    assert "Ne décris pas un émetteur" in etf["asset_focus"]
    assert crypto["asset_focus"].startswith("Analyse un actif crypto")
    assert len({stock["asset_focus"], etf["asset_focus"], crypto["asset_focus"]}) == 3


def test_build_prompt_inputs_unknown_asset_class_falls_back_to_stock_focus() -> None:
    from finwiz.analysis._helpers import ASSET_FOCUS, _build_prompt_inputs
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext

    inputs = _build_prompt_inputs(AnalysisContext(ticker="X", asset_class="bond", company_name="X"), _make_quant(), {})
    assert inputs["asset_focus"] == ASSET_FOCUS["stock"]


def test_build_prompt_inputs_strategic_block_defaults_to_unavailable() -> None:
    from finwiz.analysis._helpers import _build_prompt_inputs
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext
    from finwiz.analysis.strategic_render import UNAVAILABLE

    inputs = _build_prompt_inputs(AnalysisContext(ticker="X", asset_class="stock", company_name="X"), _make_quant(), {})
    assert inputs["strategic_block"] == UNAVAILABLE


def test_build_prompt_inputs_renders_strategic_block() -> None:
    from finwiz.analysis._helpers import _build_prompt_inputs
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext
    from finwiz.schemas.hybrid_analysis.strategic import StrategicAnalysis, SwotAnalysis

    strategic = StrategicAnalysis(swot=SwotAnalysis(strengths=["Marque forte"], strategic_score=0.7), five_forces=None)
    inputs = _build_prompt_inputs(AnalysisContext(ticker="X", asset_class="stock", company_name="X"), _make_quant(), {}, strategic=strategic)
    assert inputs["strategic_block"].startswith("🧭 RECHERCHE STRATÉGIQUE")
    assert "Marque forte" in inputs["strategic_block"]
    assert "Porter : non disponible" in inputs["strategic_block"]


def _make_quant_no_fundamental() -> Any:
    """Quant for a crypto holding where no fundamental component survived (ADR-014)."""
    from datetime import datetime

    from finwiz.schemas.hybrid_analysis import QuantitativeAnalysis
    from finwiz.schemas.hybrid_analysis.metadata import DataQualityMetrics

    return QuantitativeAnalysis(
        composite_score=0.5,
        fundamental_score=None,
        technical_score=0.5,
        risk_score=2.5,
        grade="C",
        preliminary_recommendation="HOLD",
        fundamental_metrics={},
        technical_indicators={},
        risk_metrics={},
        calculation_timestamp=datetime.now(),
        data_quality=DataQualityMetrics(
            completeness_score=0.5,
            freshness_score=1.0,
            accuracy_confidence=0.5,
            source_reliability=0.5,
            missing_fields=["market_cap", "volume_24h", "age_years"],
        ),
        confidence_level=0.5,
        python_rationale="No fundamental component survived",
    )


def test_build_prompt_inputs_renders_missing_fundamental_score_as_unavailable() -> None:
    """LIVE-6 (post-PR review, findings.md): a crypto holding with no surviving
    fundamental component must not feed the AI crew a fabricated 0.5 as if it
    had been measured -- the exact substitution this branch removes everywhere
    else. Matches _qualify_fallbacks.py's fund_score_str convention.
    """
    from finwiz.analysis._helpers import _build_prompt_inputs
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext

    ctx = AnalysisContext(ticker="BTC-USD", asset_class="crypto", company_name="Bitcoin")
    inputs = _build_prompt_inputs(ctx, _make_quant_no_fundamental(), {})

    assert inputs["fundamental_score"] == "indisponible"


def test_build_prompt_inputs_formats_present_fundamental_score() -> None:
    from finwiz.analysis._helpers import _build_prompt_inputs
    from finwiz.analysis.deep_analysis_pipeline import AnalysisContext

    ctx = AnalysisContext(ticker="AAPL", asset_class="stock", company_name="Apple")
    inputs = _build_prompt_inputs(ctx, _make_quant(), {})

    assert inputs["fundamental_score"] == "0.70"
