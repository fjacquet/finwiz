"""Per-holding page shows the grade's basis and, for a SELL, its reason."""

from finwiz.reporting.enriched_analysis_report_generator import EnrichedAnalysisReportGenerator
from tests.unit.reporting.test_per_holding_sentiment_rendering import _make_enriched_data


def _render(**fields):
    return EnrichedAnalysisReportGenerator().generate_report({**_make_enriched_data(), **fields})


def test_relative_sell_shows_basis_and_reason():
    html = _render(final_recommendation="SELL", final_grade="F", grade_basis="relative", absolute_grade="D", decision_reason="score absolu < 0,50")
    assert "rang dans la classe d&#39;actifs" in html or "rang dans la classe d'actifs" in html
    assert "Raison : score absolu &lt; 0,50" in html


def test_absolute_basis_is_labelled():
    html = _render(final_recommendation="HOLD", final_grade="C", grade_basis="absolute")
    assert "échelle absolue" in html
    assert "Raison :" not in html
