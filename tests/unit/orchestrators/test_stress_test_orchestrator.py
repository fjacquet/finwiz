"""Tests for StressTestOrchestrator."""

from types import SimpleNamespace

import pytest

from finwiz.orchestrators.stress_test_orchestrator import StressTestOrchestrator
from finwiz.schemas.hybrid_analysis.fact_pack import FundFacts


def _line(ticker: str, weight: float | None, asset_class: str = "stock") -> dict:
    return {"ticker": ticker, "weight": weight, "asset_class": asset_class}


def _state(lines: list[dict], results: dict | None = None, prefetched: dict | None = None) -> SimpleNamespace:
    """The dict review, results and prefetch the flow leaves on state."""
    return SimpleNamespace(portfolio_review={"holdings": lines}, deep_analysis_results=results or {}, prefetched_data=prefetched or {})


def _holdings(state: SimpleNamespace) -> dict[str, dict]:
    return {h["ticker"]: h for h in StressTestOrchestrator(state)._build_holdings_list()}


class TestStressTestOrchestrator:
    def test_real_weights_drive_the_portfolio_impact(self):
        """A 99 % / 1 % portfolio used to be stressed as 50 % / 50 %."""
        results = {"BIG": SimpleNamespace(risk_details={"beta": 1.0}), "SMALL": SimpleNamespace(risk_details={"beta": 2.0})}
        crash = StressTestOrchestrator(_state([_line("BIG", 0.99), _line("SMALL", 0.01, "crypto")], results)).run_stress_tests()[0]

        assert crash.total_portfolio_impact_pct == pytest.approx(-0.15 * (0.99 * 1.0 + 0.01 * 2.0 * 1.5))

    def test_watched_lines_are_left_out_and_failed_analyses_are_not(self):
        """Held is what counts: a failed analysis does not sell the position."""
        assert set(_holdings(_state([_line("HELD", 1.0), _line("WATCHED", None)]))) == {"HELD"}

    def test_enrichment_wins_over_the_scorer_and_zero_is_kept(self):
        results = {"A": SimpleNamespace(risk_details={"beta": 1.7})}
        assert _holdings(_state([_line("A", 1.0)], results, {"A": {"enrichment": {"beta": 0.0, "sector": "Energy"}}}))["A"]["beta"] == 0.0
        assert _holdings(_state([_line("A", 1.0)], results, {"A": {"enrichment": {"beta": None, "sector": None}}}))["A"]["beta"] == 1.7

    def test_unknown_stays_unknown(self):
        holding = _holdings(_state([_line("A", 1.0)]))["A"]
        assert holding["beta"] is None and holding["sector"] == "Unknown"

    def test_fund_content_comes_from_its_fact_pack(self):
        facts = FundFacts(issuer="X", asset_mix={"bondPosition": 1.0}, sector_weights={})
        results = {"AGG": SimpleNamespace(risk_details={}, fact_pack=SimpleNamespace(details=facts))}
        assert _holdings(_state([_line("AGG", 1.0, "etf")], results))["AGG"]["asset_mix"] == {"bondPosition": 1.0}

    def test_no_valued_holding_returns_empty(self):
        assert StressTestOrchestrator(_state([_line("A", None)])).run_stress_tests() == []

    def test_graceful_failure(self, mocker):
        mocker.patch(
            "finwiz.orchestrators.stress_test_orchestrator.PortfolioStressTestEngine.run_all_predefined",
            side_effect=RuntimeError("engine error"),
        )
        assert StressTestOrchestrator(_state([_line("A", 1.0)])).run_stress_tests() == []
