"""Relative grades are applied once after deep analysis, before the portfolio review."""

import json

import pytest

from finwiz.flow_state import FinwizState
from finwiz.flow_state_models import DeepAnalysisResult
from finwiz.orchestrators.deep_analysis_orchestrator import DeepAnalysisOrchestrator
from finwiz.schemas.hybrid_analysis import EnrichedAnalysis
from finwiz.scoring.grading_system import score_to_grade


def _result(ticker, score, grade=None):
    grade = grade or score_to_grade(score).grade
    return DeepAnalysisResult(
        ticker=ticker,
        asset_class="stock",
        crew_name="DeepAnalysisCrew",
        composite_score=score,
        grade=grade,
        recommendation="HOLD",
        rationale="r",
        data_freshness_hours=0.0,
        confidence_level=0.8,
    )


@pytest.fixture
def run(mocker, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    results = {f"T{i}": _result(f"T{i}", 0.80 - 0.01 * i) for i in range(12)}
    results["PEND"] = _result("PEND", 0.0, grade="N/A")
    state = FinwizState(session_id="s", portfolio_review={"holdings": [{"ticker": t, "asset_class": "stock"} for t in results]})
    orch = DeepAnalysisOrchestrator(state, batch_prefetch_config=mocker.Mock(enabled=False), cache_service=None, cache_enabled=False)
    for t, r in results.items():
        if r.grade != "N/A":
            orch._enriched_analyses[t] = EnrichedAnalysis(ticker=t, asset_class="stock", final_grade=r.grade, final_score=r.composite_score, final_recommendation="HOLD")
    mocker.patch("finwiz.orchestrators.batch_prefetch_runner.run_batch_prefetch")
    mocker.patch.object(orch, "run_deep_analysis_concurrent", mocker.AsyncMock(return_value=results))
    return orch, state


async def test_relative_grades_applied_before_portfolio_review(run):
    orch, state = run
    await orch.analyze_and_update_portfolio()
    review = {h["ticker"]: h["grade"] for h in state.portfolio_review["holdings"]}
    assert review["T0"] == "A+"
    assert review["T11"] == "D"  # share 11/12 = 0.92
    assert state.deep_analysis_results["T0"].grade_basis == "relative"
    assert state.deep_analysis_results["T0"].absolute_grade == "B+"


async def test_enriched_json_rewritten_with_relative_grade(run):
    orch, _ = run
    await orch.analyze_and_update_portfolio()
    data = json.loads(open("output/stock/T0_enriched.json").read())
    assert data["final_grade"] == "A+"
    assert data["absolute_grade"] == "B+"
    assert data["grade_basis"] == "relative"


async def test_pending_result_untouched(run):
    orch, state = run
    await orch.analyze_and_update_portfolio()
    pending = state.deep_analysis_results["PEND"]
    assert pending.grade == "N/A"
    assert pending.grade_basis == "absolute"


def _with_views(orch, ticker, ai, preliminary):
    from types import SimpleNamespace

    r = orch._enriched_analyses[ticker]
    orch._enriched_analyses[ticker] = EnrichedAnalysis.model_construct(
        ticker=ticker,
        asset_class="stock",
        final_grade=r.final_grade,
        final_score=r.final_score,
        final_recommendation="HOLD",
        recommendation_conflict="stale note",
        quantitative=SimpleNamespace(preliminary_recommendation=preliminary),
        qualitative=SimpleNamespace(investment_synthesis=SimpleNamespace(final_recommendation=ai)),
    )


async def test_fallback_echo_of_python_is_not_an_ai_sell(run):
    """The fallbacks copy Python's preliminary recommendation into the AI field: never report it as the AI's view."""
    orch, state = run
    _with_views(orch, "T11", ai="SELL", preliminary="SELL")
    await orch.analyze_and_update_portfolio()
    assert state.deep_analysis_results["T11"].recommendation == "HOLD"
    assert state.deep_analysis_results["T11"].decision_reason is None


async def test_independent_ai_sell_triggers_sell_without_stale_conflict(run):
    orch, state = run
    _with_views(orch, "T11", ai="SELL", preliminary="HOLD")
    await orch.analyze_and_update_portfolio()
    assert state.deep_analysis_results["T11"].decision_reason == "analyse IA : vendre"
    assert orch._enriched_analyses["T11"].recommendation_conflict is None


async def test_conflict_note_compares_ai_with_final_decision(run):
    orch, _ = run
    _with_views(orch, "T11", ai="BUY", preliminary="HOLD")
    await orch.analyze_and_update_portfolio()
    note = orch._enriched_analyses["T11"].recommendation_conflict
    assert note.startswith("L'IA suggère BUY")
    assert "HOLD" in note
