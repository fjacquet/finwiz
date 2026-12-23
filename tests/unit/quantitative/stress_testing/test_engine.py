"""Tests for PortfolioStressTestEngine."""

import pytest

from finwiz.quantitative.stress_testing.engine import PortfolioStressTestEngine
from finwiz.schemas.stress_test import StressScenarioType, StressTestScenario


def _stock(ticker: str, weight: float = 0.05, beta: float = 1.0, sector: str = "Technology") -> dict:
    return {"ticker": ticker, "weight": weight, "asset_type": "stock", "beta": beta, "sector": sector}


def _crypto(ticker: str, weight: float = 0.02) -> dict:
    return {"ticker": ticker, "weight": weight, "asset_type": "crypto", "beta": 1.0}


CRASH = StressTestScenario(name="Crash", scenario_type=StressScenarioType.MARKET_CRASH, description="test", market_shock_pct=-0.20)
RATE = StressTestScenario(name="Rate", scenario_type=StressScenarioType.RATE_SHOCK, description="test", rate_change_bps=200)
SECTOR = StressTestScenario(
    name="Sector",
    scenario_type=StressScenarioType.SECTOR_SHOCK,
    description="test",
    target_sector="Technology",
    sector_shock_pct=-0.35,
    non_target_spillover_pct=-0.05,
)


class TestMarketCrash:
    def test_high_beta_more_impact(self):
        holdings = [_stock("AAPL", beta=1.5), _stock("KO", beta=0.6)]
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(CRASH)

        impacts = {i.ticker: i for i in result.holding_impacts}
        assert abs(impacts["AAPL"].projected_change_pct) > abs(impacts["KO"].projected_change_pct)

    def test_crypto_amplified(self):
        holdings = [_stock("AAPL", beta=1.0), _crypto("BTC")]
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(CRASH)

        impacts = {i.ticker: i for i in result.holding_impacts}
        # Crypto has 1.5x multiplier vs stock at same beta
        assert abs(impacts["BTC"].projected_change_pct) > abs(impacts["AAPL"].projected_change_pct)

    def test_portfolio_impact_weighted(self):
        holdings = [_stock("AAPL", weight=1.0, beta=1.0)]  # 100% weight
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(CRASH)
        assert result.total_portfolio_impact_pct == pytest.approx(-0.20)


class TestRateShock:
    def test_growth_hurt_by_rates(self):
        holdings = [_stock("AAPL", sector="Technology")]
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(RATE)
        assert result.holding_impacts[0].projected_change_pct < 0

    def test_financials_benefit(self):
        holdings = [_stock("JPM", sector="Financials")]
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(RATE)
        assert result.holding_impacts[0].projected_change_pct > 0

    def test_crypto_hurt_by_rates(self):
        holdings = [_crypto("BTC")]
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(RATE)
        assert result.holding_impacts[0].projected_change_pct < 0


class TestSectorShock:
    def test_target_sector_full_impact(self):
        holdings = [_stock("AAPL", sector="Technology")]
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(SECTOR)
        assert result.holding_impacts[0].projected_change_pct == -0.35

    def test_non_target_spillover(self):
        holdings = [_stock("XOM", sector="Energy")]
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(SECTOR)
        assert result.holding_impacts[0].projected_change_pct == -0.05


class TestSensitivityClassification:
    def test_high(self):
        assert PortfolioStressTestEngine._classify_sensitivity(-0.20) == "HIGH"

    def test_medium(self):
        assert PortfolioStressTestEngine._classify_sensitivity(-0.10) == "MEDIUM"

    def test_low(self):
        assert PortfolioStressTestEngine._classify_sensitivity(-0.03) == "LOW"


class TestRunAllPredefined:
    def test_returns_default_scenarios(self):
        holdings = [_stock("AAPL"), _stock("MSFT"), _crypto("BTC")]
        engine = PortfolioStressTestEngine(holdings)
        results = engine.run_all_predefined()
        assert len(results) == 3  # get_default_scenarios returns 3

    def test_most_and_least_affected(self):
        holdings = [_stock("AAPL", beta=2.0), _stock("KO", beta=0.3), _stock("MSFT", beta=1.0)]
        engine = PortfolioStressTestEngine(holdings)
        result = engine.run_scenario(CRASH)
        assert result.most_affected[0] == "AAPL"  # highest beta = most impact


def _fund(ticker: str, asset_mix: dict | None = None, sector_weights: dict | None = None, beta: float | None = None) -> dict:
    return {"ticker": ticker, "weight": 1.0, "asset_type": "etf", "sector": "Unknown", "beta": beta, "asset_mix": asset_mix, "sector_weights": sector_weights}


def _change(holding: dict, scenario: StressTestScenario) -> float:
    return PortfolioStressTestEngine([holding]).run_scenario(scenario).holding_impacts[0].projected_change_pct


class TestYahooSectorsAndFunds:
    @pytest.mark.parametrize("name", ["Financial Services", "Financials", "financial_services"])
    def test_banks_gain_from_rates_whatever_the_spelling(self, name):
        """Yahoo says "Financial Services"; only the GICS name was known, so banks lost."""
        assert _change(_stock("JPM", sector=name), RATE) == pytest.approx(0.02 * 2)

    def test_bond_fund_loses_by_duration_and_ignores_a_tech_crash(self):
        bonds = _fund("AGG", asset_mix={"bondPosition": 1.0, "stockPosition": 0.0})
        assert _change(bonds, RATE) == pytest.approx(-6 * 0.02)
        assert _change(bonds, SECTOR) == 0.0
        assert _change(bonds, CRASH) == 0.0

    def test_fund_is_hit_by_the_share_it_holds(self):
        world = _fund("VWCE.DE", asset_mix={"stockPosition": 1.0}, sector_weights={"technology": 0.3, "realestate": 0.1, "energy": 0.6})
        assert _change(world, SECTOR) == pytest.approx(0.3 * -0.35 + 0.7 * -0.05)
        assert _change(world, RATE) == pytest.approx(0.02 * (0.3 * -5 + 0.1 * -4 + 0.6 * -2))

    def test_a_beta_of_zero_is_a_measurement(self):
        assert _change(_stock("X", beta=0.0), CRASH) == 0.0

    def test_an_assumed_beta_is_not_reported_as_measured(self):
        impact = PortfolioStressTestEngine([_fund("X")]).run_scenario(CRASH).holding_impacts[0]
        assert impact.projected_change_pct == pytest.approx(-0.20)
        assert impact.beta is None
