"""
Risk Scoring Module.

Handles risk assessment scoring based on volatility, drawdown, and beta.
Extracted from DeepAnalysisScorer as part of Phase 2A refactoring.
Updated in Phase 2A.3 to use centralized ScoringThresholds.
"""

from __future__ import annotations

import logging
import math
from bisect import bisect_left
from typing import Any

from finwiz.scoring.thresholds import ScoringThresholds, get_thresholds

logger = logging.getLogger(__name__)


def _band_score(value: float, thresholds: tuple[float, float, float, float]) -> float:
    """Score an ascending series of inclusive upper bounds."""
    return (1.0, 0.8, 0.6, 0.4, 0.2)[bisect_left(thresholds, value)]


class RiskScorer:
    """
    Risk assessment scorer for all asset classes.

    Calculates risk scores based on:
    - Volatility (annual volatility)
    - Maximum drawdown
    - Beta (market sensitivity)

    Returns scores on 0-1 scale where 1 = low risk.

    Phase 2A.3: Uses centralized ScoringThresholds for all thresholds.
    """

    def __init__(self, thresholds: ScoringThresholds | None = None) -> None:
        """
        Initialize the risk scorer.

        Args:
            thresholds: Optional custom thresholds (defaults to DEFAULT_THRESHOLDS)

        """
        self.logger = logger
        self.thresholds = thresholds or get_thresholds()
        self._data_quality_metrics = None

    def set_data_quality_metrics(self, metrics: Any) -> None:
        """
        Set data quality metrics tracker.

        Args:
            metrics: DataQualityMetrics instance for tracking field calculations

        """
        self._data_quality_metrics = metrics

    def calculate_risk_score(self, data: dict[str, Any]) -> tuple[float, dict[str, Any]]:
        """
        Calculate risk score (0-1 scale, where 1 = low risk).

        Based on volatility, maximum drawdown, and beta.

        Args:
            data: Dictionary containing risk analysis data

        Returns:
            Tuple of (score, details_dict)

        """
        details = {}
        t = self.thresholds

        # Volatility - lower is better (annual volatility) using configured thresholds
        volatility = self._safe_get_float(data, "volatility", -1.0)
        if volatility < 0:
            raise ValueError("Risk scoring requires observed volatility")
        vol_score = _band_score(volatility, (t.volatility_very_low, t.volatility_low, t.volatility_moderate, t.volatility_high))

        details["volatility"] = volatility
        details["volatility_score"] = vol_score

        # Maximum drawdown - lower is better (negative values) using configured thresholds
        weighted = vol_score * self.thresholds.weight_risk_volatility
        weight = self.thresholds.weight_risk_volatility
        max_drawdown = self._safe_get_float(data, "max_drawdown", math.nan)
        if math.isfinite(max_drawdown):
            max_drawdown = abs(max_drawdown)  # Convert to positive for comparison

            drawdown_score = _band_score(max_drawdown, (t.drawdown_very_low, t.drawdown_low, t.drawdown_moderate, t.drawdown_high))

            details["max_drawdown"] = -max_drawdown  # Store as negative
            details["drawdown_score"] = drawdown_score

            weighted += drawdown_score * self.thresholds.weight_risk_drawdown
            weight += self.thresholds.weight_risk_drawdown

        beta = self._safe_get_float(data, "beta", math.nan)
        if math.isfinite(beta):
            beta_deviation = max(beta - 1.0, 0.0)  # low beta is defensive, not risk (Black 1972; Frazzini-Pedersen 2014)

            beta_score = _band_score(beta_deviation, (t.beta_excellent, t.beta_very_good, t.beta_good, t.beta_acceptable))

            details["beta"] = beta
            details["beta_deviation"] = beta_deviation
            details["beta_score"] = beta_score

            weighted += beta_score * self.thresholds.weight_risk_beta
            weight += self.thresholds.weight_risk_beta

        risk_score = weighted / weight
        details["risk_score"] = risk_score
        return risk_score, details

    def _safe_get_float(self, data: dict[str, Any], key: str, default: float = 0.0) -> float:
        """Only finite observations count as calculated, even if equal to a prior default."""
        try:
            value = float(data[key])
        except (KeyError, TypeError, ValueError, OverflowError):
            value = math.nan
        observed = math.isfinite(value)
        if key == "volatility":
            observed = observed and value >= 0
        elif key == "max_drawdown":
            observed = observed and abs(value) <= 1
        if self._data_quality_metrics is not None:
            if observed:
                self._data_quality_metrics.record_calculated_field(key)
            else:
                self._data_quality_metrics.record_defaulted_field(key, None)
        return value if observed else default
