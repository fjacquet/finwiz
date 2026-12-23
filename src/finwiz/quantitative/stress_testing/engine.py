"""Portfolio stress test engine with scenario-based impact calculations.

All calculations are deterministic Python (AI Minimalism principle).
A crash follows beta; rate and sector shocks follow what each line holds, funds
included. The sensitivities are round-number assumptions, not estimates.
"""

import re
from datetime import datetime
from typing import Any

from finwiz.schemas.stress_test import (
    HoldingStressImpact,
    PortfolioStressTestResult,
    StressScenarioType,
    StressTestScenario,
)
from finwiz.tools.logger import get_logger

logger = get_logger(__name__)

# Price change per 1.00 of rate change, by sector, in the spelling of _sector_key.
_RATE_SENSITIVITY = {
    "technology": -5.0,
    "communicationservices": -5.0,
    "consumercyclical": -5.0,
    "realestate": -4.0,
    "utilities": -4.0,
    "financialservices": 2.0,
}
_RATE_SENSITIVITY_OTHER = -2.0
_RATE_SENSITIVITY_CRYPTO = -8.0
# Yahoo gives no duration; this is that of a broad bond index. A short-term fund
# loses less, a long-term one two to three times more.
_ASSUMED_BOND_DURATION = 6.0
# GICS names, for the four sectors Yahoo calls something else.
_GICS_TO_YAHOO = {
    "financials": "financialservices",
    "consumerdiscretionary": "consumercyclical",
    "consumerstaples": "consumerdefensive",
    "materials": "basicmaterials",
}


def _sector_key(name: str | None) -> str:
    """One spelling for "Financial Services", "financial_services" and "Financials"."""
    key = re.sub(r"[^a-z]", "", (name or "").lower())
    return _GICS_TO_YAHOO.get(key, key)


def _sectors(holding: dict[str, Any]) -> dict[str, float]:
    """Sector shares summing to 1: a fund's own mix when known, else the holding's single sector."""
    weights = {_sector_key(k): v for k, v in (holding.get("sector_weights") or {}).items() if v > 0}
    total = sum(weights.values())
    return {k: v / total for k, v in weights.items()} if total else {_sector_key(holding.get("sector")): 1.0}


def _bond_share(holding: dict[str, Any]) -> float:
    return min(1.0, max(0.0, float((holding.get("asset_mix") or {}).get("bondPosition", 0.0))))


class PortfolioStressTestEngine:
    """Runs stress scenarios against a portfolio of holdings.

    Each holding dict must contain:
        ticker: str
        weight: float (portfolio weight as decimal, e.g. 0.05 for 5%)
        asset_type: str ("stock", "etf", "crypto")

    Optional fields:
        sector: str (GICS sector name)
        beta: float (market beta; without one the crash assumes 1.0 and the impact keeps beta=None)
        asset_mix: dict (fund only, Yahoo keys such as "bondPosition", fractions)
        sector_weights: dict (fund only, sector to fraction)
    """

    def __init__(self, holdings: list[dict[str, Any]]) -> None:
        self.holdings = holdings
        self.logger = logger

    def run_scenario(self, scenario: StressTestScenario) -> PortfolioStressTestResult:
        """Run a single stress scenario and return portfolio-level results."""
        impacts: list[HoldingStressImpact] = []

        for holding in self.holdings:
            if scenario.scenario_type == StressScenarioType.MARKET_CRASH:
                impact = self._apply_market_crash(holding, scenario)
            elif scenario.scenario_type == StressScenarioType.RATE_SHOCK:
                impact = self._apply_rate_shock(holding, scenario)
            elif scenario.scenario_type == StressScenarioType.SECTOR_SHOCK:
                impact = self._apply_sector_shock(holding, scenario)
            else:
                continue
            impacts.append(impact)

        # Weighted portfolio impact
        total_impact = sum(i.projected_change_pct * i.current_weight_pct / 100 for i in impacts)

        # Sort by absolute impact for most/least affected
        sorted_impacts = sorted(impacts, key=lambda i: abs(i.projected_change_pct), reverse=True)
        most_affected = [i.ticker for i in sorted_impacts[:3]]
        least_affected = [i.ticker for i in sorted_impacts[-3:]] if len(sorted_impacts) >= 3 else []

        return PortfolioStressTestResult(
            scenario=scenario,
            total_portfolio_impact_pct=total_impact,
            holding_impacts=impacts,
            most_affected=most_affected,
            least_affected=least_affected,
            run_timestamp=datetime.now().isoformat(),
        )

    def run_all_predefined(self) -> list[PortfolioStressTestResult]:
        """Run all predefined default scenarios."""
        from finwiz.quantitative.stress_testing.scenarios import get_default_scenarios

        results = []
        for scenario in get_default_scenarios():
            try:
                result = self.run_scenario(scenario)
                results.append(result)
                self.logger.info(f"Stress Test: {scenario.name} -- portfolio impact: {result.total_portfolio_impact_pct:.1%}")
            except Exception as e:
                self.logger.warning(f"Stress test '{scenario.name}' failed: {e}")
        return results

    def _apply_market_crash(self, holding: dict, scenario: StressTestScenario) -> HoldingStressImpact:
        """Beta-adjusted market crash impact."""
        beta = holding.get("beta")
        asset_type = holding.get("asset_type", "stock")

        # Crypto is more volatile (1.5x multiplier)
        multiplier = 1.5 if asset_type == "crypto" else 1.0
        # Without a measured beta, only the part that is not bonds follows the market.
        sensitivity = beta if beta is not None else 1.0 - _bond_share(holding)

        change_pct = scenario.market_shock_pct * sensitivity * multiplier

        return HoldingStressImpact(
            ticker=holding["ticker"],
            asset_type=asset_type,
            sector=holding.get("sector"),
            beta=beta,
            current_weight_pct=holding.get("weight", 0) * 100,
            projected_change_pct=change_pct,
            sensitivity_label=self._classify_sensitivity(change_pct),
        )

    def _apply_rate_shock(self, holding: dict, scenario: StressTestScenario) -> HoldingStressImpact:
        """Rate shock from the sector mix, and from an assumed duration for the bond part."""
        asset_type = holding.get("asset_type", "stock")
        sector = holding.get("sector", "Unknown")
        rate_decimal = scenario.rate_change_bps / 10000

        if asset_type == "crypto":
            change_pct = rate_decimal * _RATE_SENSITIVITY_CRYPTO
        else:
            bonds = _bond_share(holding)
            equity = sum(share * _RATE_SENSITIVITY.get(key, _RATE_SENSITIVITY_OTHER) for key, share in _sectors(holding).items())
            change_pct = rate_decimal * (-_ASSUMED_BOND_DURATION * bonds + equity * (1.0 - bonds))

        return HoldingStressImpact(
            ticker=holding["ticker"],
            asset_type=asset_type,
            sector=sector,
            beta=holding.get("beta"),
            current_weight_pct=holding.get("weight", 0) * 100,
            projected_change_pct=change_pct,
            sensitivity_label=self._classify_sensitivity(change_pct),
        )

    def _apply_sector_shock(self, holding: dict, scenario: StressTestScenario) -> HoldingStressImpact:
        """Sector-specific shock with spillover to other sectors."""
        sector = holding.get("sector", "Unknown")

        hit = _sectors(holding).get(_sector_key(scenario.target_sector), 0.0)
        # An equity shock; bonds are assumed not to move with it.
        change_pct = (hit * scenario.sector_shock_pct + (1.0 - hit) * scenario.non_target_spillover_pct) * (1.0 - _bond_share(holding))

        return HoldingStressImpact(
            ticker=holding["ticker"],
            asset_type=holding.get("asset_type", "stock"),
            sector=sector,
            beta=holding.get("beta"),
            current_weight_pct=holding.get("weight", 0) * 100,
            projected_change_pct=change_pct,
            sensitivity_label=self._classify_sensitivity(change_pct),
        )

    @staticmethod
    def _classify_sensitivity(impact_pct: float) -> str:
        """Classify impact magnitude into sensitivity label."""
        abs_impact = abs(impact_pct)
        if abs_impact >= 0.15:
            return "HIGH"
        if abs_impact >= 0.05:
            return "MEDIUM"
        return "LOW"
