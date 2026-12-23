"""A company figure nobody has must read as missing in the page, the JSON and the AI prompt (ADR-014).

The case is real: with negative equity, Yahoo gives neither ROE nor debt/equity
(Philip Morris, Dell). Both used to be replaced by healthy sector averages.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

import finwiz
from finwiz.analysis._helpers import _build_crew_inputs
from finwiz.analysis.deep_analysis_pipeline import AnalysisContext
from finwiz.analysis.stages._qualify_fallbacks import _create_python_qualitative
from finwiz.analysis.stages.quantify import calculate_quantitative
from finwiz.analysis.stages.synthesize import _apply_strategic_recompute, synthesize_enriched_analysis
from finwiz.data.data_source_orchestrator import OrchestrationResult
from finwiz.orchestrators.deep_analysis_data_collector import DeepAnalysisDataCollector
from finwiz.reporting.enriched_analysis_report_generator import generate_enriched_analysis_report
from finwiz.schemas.hybrid_analysis.qualitative import ScenarioProbabilities

TASKS = Path(finwiz.__file__).parent / "crews/deep_analysis/config/tasks.yaml"


@pytest.fixture
def raw(mocker):
    """What the real collector hands to scoring, with ticker_info carrying Yahoo's raw percentage."""
    collector = DeepAnalysisDataCollector(SimpleNamespace(full_date="2026-12-23"))
    found = OrchestrationResult(ticker="NEG", timestamp=None, revenue_growth=0.055, profit_margin=0.20)
    mocker.patch.object(collector.data_orchestrator, "get_fundamental_data", new=mocker.AsyncMock(return_value=found))
    info = {"current_price": 100.0, "currency": "USD", "beta": 0.6, "debt_to_equity": 450.0, "return_on_equity": 2.4}
    data = collector._collect_stock_data("NEG", {"ticker": "NEG", "asset_class": "stock", "current_price": 100.0, "ticker_info": info})
    data["quantitative_analysis"] = {"performance_metrics": {"volatility": 0.2, "max_drawdown": -0.1}, "technical_analysis": {"technical_indicators": {"rsi": 55.0}}}
    return collector.flatten_collected_data(data)


@pytest.fixture
def analysed(raw):
    ctx = AnalysisContext(ticker="NEG", asset_class="stock", company_name="Negative Equity Inc.")
    result, quant = calculate_quantitative(ctx, raw)
    return ctx, raw, result, quant


def test_the_raw_percentage_does_not_refill_the_gap(raw):
    assert raw["debt_to_equity"] is None
    assert raw["roe"] is None


def test_the_holding_is_graded(analysed):
    _, _, result, _ = analysed
    assert result.grade != "N/A"
    assert result.fundamental_details["excluded_components"] == ["roe", "debt_to_equity"]


def test_json_and_page_name_the_missing_figures(analysed):
    ctx, _, _, quant = analysed
    enriched = synthesize_enriched_analysis(ctx, quant, _create_python_qualitative(ctx, quant))

    assert {"roe", "debt_to_equity"} <= set(json.loads(enriched.model_dump_json())["quantitative"]["data_quality"]["missing_fields"])

    html = generate_enriched_analysis_report(enriched)
    assert "Données manquantes, non estimées et exclues de la note" in html
    assert "ROE) est de indisponible" in html


def test_the_prompt_names_the_missing_figures(analysed):
    ctx, raw, _, quant = analysed
    inputs = _build_crew_inputs(ctx, quant, raw)
    task = yaml.safe_load(TASKS.read_text(encoding="utf-8"))["deep_qualitative_analysis_task"]["description"]

    prompt = task.format(**inputs)

    assert "never estimate" in prompt
    assert "roe, debt_to_equity" in prompt
    assert "roe=" not in prompt


def test_headline_and_verdict_agree_after_the_grade_changes(analysed):
    """The strategic rating changes the grade after the summary is written; the page once showed "D, HOLD" above "F, SELL"."""
    ctx, _, result, quant = analysed
    qual = _create_python_qualitative(ctx, quant).model_copy(update={"strategic_analysis": SimpleNamespace(composite_strategic_score=0.0)})
    enriched = synthesize_enriched_analysis(ctx, quant, _create_python_qualitative(ctx, quant))
    enriched = enriched.model_copy(update={"qualitative": qual})
    _apply_strategic_recompute(result, enriched)
    enriched.qualitative = _create_python_qualitative(ctx, quant)

    html = generate_enriched_analysis_report(enriched)

    assert enriched.final_grade != quant.grade
    headline = html.split('class="exec-headline"')[1].split("</p>")[0]
    verdict = html.split('class="recommendation-box')[2 if html.count('class="recommendation-box') > 1 else 1].split("</div>")[0]
    for shown in (headline, verdict):
        assert f"Grade {enriched.final_grade}" in shown
        assert enriched.final_recommendation in shown


def test_odds_come_from_options_or_are_not_shown(analysed):
    """An AI guess and a formula used to fill the same bar as real option odds."""
    ctx, _, _, quant = analysed
    ai = _create_python_qualitative(ctx, quant)
    guess = ScenarioProbabilities(bull=0.9, base=0.05, bear=0.05)
    ai = ai.model_copy(update={"investment_synthesis": ai.investment_synthesis.model_copy(update={"scenario_probabilities": guess})})

    without = generate_enriched_analysis_report(synthesize_enriched_analysis(ctx, quant, ai))
    assert 'class="probability"' not in without and "aucune option cotée" in without

    market = ScenarioProbabilities(bull=0.14, base=0.67, bear=0.19)
    with_options = generate_enriched_analysis_report(synthesize_enriched_analysis(ctx, quant, ai, options_probs=market))
    assert "14%" in with_options and "environ 3 mois" in with_options and "pas une prévision" in with_options
