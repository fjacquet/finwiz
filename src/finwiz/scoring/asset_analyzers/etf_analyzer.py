"""
ETF Analyzer Strategy.

Implements asset-specific analysis for ETFs.
Part of Phase 2A refactoring using Strategy Pattern.
Updated in Phase 2A.3 to use centralized ScoringThresholds.
"""

from __future__ import annotations

import logging
from typing import Any

from finwiz.scoring.asset_analyzers.base import AssetAnalyzer
from finwiz.scoring.thresholds import get_thresholds

logger = logging.getLogger(__name__)


class ETFAnalyzer(AssetAnalyzer):
    """
    ETF-specific analysis strategy.

    Focuses on:
    - Expense ratio
    - Tracking error
    - Assets Under Management (AUM)
    - Diversification quality

    Phase 2A.3: Uses centralized ScoringThresholds for all thresholds.
    """

    def __init__(self) -> None:
        """Initialize the ETF analyzer."""
        super().__init__()  # Initialize base class
        self.logger = logger
        self.thresholds = get_thresholds()  # Default thresholds

    def calculate_fundamental_score(self, data: dict[str, Any]) -> tuple[float | None, dict[str, Any]]:
        """
        Calculate fundamental score for ETFs.

        Scoring components:
        - Expense ratio (50%): Lower is better
        - Tracking error (30%): Lower is better
        - AUM (20%): Higher is better for liquidity

        A component without data is left out and the other weights are rescaled.
        Yahoo gives no tracking error for most funds, so a neutral stand-in used
        to cap every such fund at 0.85.

        Args:
            data: Dictionary containing ETF analysis data

        Returns:
            Tuple of (score or None, details_dict)

        """
        t = self.thresholds
        if data.get("aum") == 0:
            data = {**data, "aum": None}  # Yahoo writes 0 for "unknown"; no fund manages nothing
        return self._score_observed(
            data,
            [
                ("expense_ratio", t.weight_etf_expense, "expense_score", self._score_expense_ratio),
                ("tracking_error", t.weight_etf_tracking, "tracking_score", self._score_tracking_error),
                ("aum", t.weight_etf_aum, "aum_score", self._score_aum),
            ],
        )

    def _score_expense_ratio(self, expense_ratio: float) -> float:
        """Score expense ratio (lower is better) using configured thresholds."""
        if expense_ratio <= self.thresholds.expense_excellent:
            return 1.0
        elif expense_ratio <= self.thresholds.expense_very_good:
            return 0.8
        elif expense_ratio <= self.thresholds.expense_good:
            return 0.6
        elif expense_ratio <= self.thresholds.expense_acceptable:
            return 0.4
        else:
            return 0.2

    def _score_tracking_error(self, tracking_error: float) -> float:
        """Score tracking error (lower is better) using configured thresholds."""
        if tracking_error <= self.thresholds.tracking_excellent:
            return 1.0
        elif tracking_error <= self.thresholds.tracking_very_good:
            return 0.8
        elif tracking_error <= self.thresholds.tracking_good:
            return 0.6
        elif tracking_error <= self.thresholds.tracking_acceptable:
            return 0.4
        else:
            return 0.2

    def _score_aum(self, aum: float) -> float:
        """Score Assets Under Management (higher is better) using configured thresholds."""
        if aum >= self.thresholds.aum_excellent:
            return 1.0
        elif aum >= self.thresholds.aum_very_good:
            return 0.8
        elif aum >= self.thresholds.aum_good:
            return 0.6
        elif aum >= self.thresholds.aum_acceptable:
            return 0.4
        else:
            return 0.2
