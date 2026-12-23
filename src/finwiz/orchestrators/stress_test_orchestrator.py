"""Orchestrator for portfolio stress testing.

Builds holdings list from flow state, runs predefined stress scenarios,
and stores results back into state for report generation.
"""

from typing import Any

from finwiz.quantitative.stress_testing.engine import PortfolioStressTestEngine
from finwiz.schemas.stress_test import PortfolioStressTestResult
from finwiz.tools.logger import get_logger

logger = get_logger(__name__)


class StressTestOrchestrator:
    """Orchestrates stress tests using portfolio data from flow state."""

    def __init__(self, state: Any) -> None:
        self.state = state

    def run_stress_tests(self) -> list[PortfolioStressTestResult]:
        """Build holdings from state and run all default stress scenarios."""
        try:
            holdings = self._build_holdings_list()
            if not holdings:
                logger.warning("No valued holding to stress: the CSV files carry no usable quantity")
                return []

            logger.info(f"Running stress tests on {len(holdings)} holdings")
            engine = PortfolioStressTestEngine(holdings)
            return engine.run_all_predefined()

        except Exception as e:
            logger.error(f"Stress testing failed: {e}")
            return []

    def _build_holdings_list(self) -> list[dict[str, Any]]:
        """Every held, valued line with its real weight, beta and content.

        Watched lines (no quantity) and unpriced ones carry no weight and are left
        out. A line whose analysis failed is still held, so it is still stressed.
        """
        review = getattr(self.state, "portfolio_review", None) or {}
        results = getattr(self.state, "deep_analysis_results", None) or {}
        prefetched = getattr(self.state, "prefetched_data", None) or {}

        holdings: list[dict[str, Any]] = []
        for line in review.get("holdings", []):
            if line.get("weight") is None:
                continue
            ticker = line["ticker"]
            result = results.get(ticker)
            enrichment = prefetched.get(ticker, {}).get("enrichment", {})
            facts = getattr(getattr(result, "fact_pack", None), "details", None)
            beta = enrichment.get("beta")
            if beta is None:
                beta = (getattr(result, "risk_details", None) or {}).get("beta")
            holdings.append(
                {
                    "ticker": ticker,
                    "weight": line["weight"],
                    "asset_type": line["asset_class"],
                    "sector": enrichment.get("sector") or getattr(facts, "sector", None) or "Unknown",
                    "beta": None if beta is None else float(beta),
                    "asset_mix": getattr(facts, "asset_mix", None),
                    "sector_weights": getattr(facts, "sector_weights", None),
                }
            )
        return holdings
