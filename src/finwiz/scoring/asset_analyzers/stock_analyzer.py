"""
Stock Analyzer Strategy.

Implements asset-specific analysis for stocks.
Part of Phase 2A refactoring using Strategy Pattern.
Updated in Phase 2A.3 to use centralized ScoringThresholds.
"""

from __future__ import annotations

import logging
from typing import Any

from finwiz.scoring.asset_analyzers.base import AssetAnalyzer
from finwiz.scoring.thresholds import get_thresholds

logger = logging.getLogger(__name__)


class StockAnalyzer(AssetAnalyzer):
    """
    Stock-specific analysis strategy.

    Focuses on:
    - ROE (Return on Equity)
    - Debt-to-Equity ratio
    - Revenue growth
    - Profit margins

    Phase 2A.3: Uses centralized ScoringThresholds for all thresholds.
    """

    def __init__(self) -> None:
        """Initialize the stock analyzer."""
        super().__init__()  # Initialize base class
        self.logger = logger
        self.thresholds = get_thresholds()  # Default thresholds

    def calculate_fundamental_score(self, data: dict[str, Any]) -> tuple[float | None, dict[str, Any]]:
        """
        Calculate fundamental score for stocks.

        Scoring components:
        - ROE (40%): Return on Equity
        - Debt (30%): Debt-to-Equity ratio
        - Growth (20%): Revenue growth
        - Margin (10%): Profit margin

        A component without data is left out and the other weights are rescaled.
        A stock without any company figure is not scored: that is a failed fetch,
        and price action alone is not an opinion on a company.

        Args:
            data: Dictionary containing stock analysis data

        Returns:
            Tuple of (score, details_dict)

        Raises:
            ValueError: If no company figure was found

        """
        t = self.thresholds
        score, details = self._score_observed(
            data,
            [
                ("roe", t.weight_stock_roe, "roe_score", self._score_roe),
                ("debt_to_equity", t.weight_stock_debt, "debt_score", self._score_debt_to_equity),
                ("revenue_growth", t.weight_stock_growth, "growth_score", self._score_revenue_growth),
                ("profit_margin", t.weight_stock_margin, "margin_score", self._score_profit_margin),
            ],
        )
        if score is None:
            raise ValueError("Stock scoring requires at least one company figure")
        return score, details

    def _score_roe(self, roe: float) -> float:
        """Score ROE (Return on Equity) using configured thresholds."""
        if roe >= self.thresholds.roe_excellent:
            return 1.0
        elif roe >= self.thresholds.roe_very_good:
            return 0.8
        elif roe >= self.thresholds.roe_good:
            return 0.6
        elif roe >= self.thresholds.roe_acceptable:
            return 0.4
        else:
            return 0.2

    def _score_debt_to_equity(self, debt_equity: float) -> float:
        """Score Debt-to-Equity ratio (lower is better) using configured thresholds."""
        if debt_equity <= self.thresholds.debt_very_low:
            return 1.0
        elif debt_equity <= self.thresholds.debt_low:
            return 0.8
        elif debt_equity <= self.thresholds.debt_moderate:
            return 0.6
        elif debt_equity <= self.thresholds.debt_high:
            return 0.4
        else:
            return 0.2

    def _score_revenue_growth(self, revenue_growth: float) -> float:
        """
        Score revenue growth rate using configured thresholds.

        Updated to be more tolerant of mature companies with low-single digit growth.
        """
        if revenue_growth >= self.thresholds.growth_excellent:
            return 1.0
        elif revenue_growth >= self.thresholds.growth_very_good:
            return 0.8
        elif revenue_growth >= self.thresholds.growth_good:
            return 0.6
        elif revenue_growth >= self.thresholds.growth_acceptable:
            return 0.4  # 0-5% growth is acceptable for mature companies
        elif revenue_growth >= self.thresholds.growth_poor:
            return 0.2  # 0 to -5% decline is concerning but not disastrous
        else:
            return 0.1  # Significant revenue decline >5%

    def _score_profit_margin(self, profit_margin: float) -> float:
        """Score profit margin using configured thresholds."""
        if profit_margin >= self.thresholds.margin_excellent:
            return 1.0
        elif profit_margin >= self.thresholds.margin_very_good:
            return 0.8
        elif profit_margin >= self.thresholds.margin_good:
            return 0.6
        elif profit_margin >= self.thresholds.margin_acceptable:
            return 0.4
        else:
            return 0.2
