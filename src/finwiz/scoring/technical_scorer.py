"""
Technical Scoring Module.

Handles technical analysis scoring based on RSI, trend analysis, and momentum indicators.
Extracted from DeepAnalysisScorer as part of Phase 2A refactoring.
Updated in Phase 2A.3 to use centralized ScoringThresholds.
"""

from __future__ import annotations

import logging
from typing import Any

from finwiz.scoring.components import observed, weighted_mean
from finwiz.scoring.thresholds import ScoringThresholds, get_thresholds

logger = logging.getLogger(__name__)


class TechnicalScorer:
    """
    Technical analysis scorer for all asset classes.

    Calculates technical scores based on:
    - RSI (Relative Strength Index)
    - Trend analysis (moving averages)
    - MACD momentum indicators

    Phase 2A.3: Uses centralized ScoringThresholds for all thresholds.
    """

    def __init__(self, thresholds: ScoringThresholds | None = None) -> None:
        """
        Initialize the technical scorer.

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

    def calculate_technical_score(self, data: dict[str, Any]) -> tuple[float, dict[str, Any]]:
        """
        Calculate technical score based on RSI, trend analysis, and momentum.

        A signal without data is left out and the other weights are rescaled.

        Args:
            data: Dictionary containing technical analysis data

        Returns:
            Tuple of (score, details_dict)

        Raises:
            ValueError: If no technical signal was observed at all

        """
        t = self.thresholds
        rsi, price, ma_50, ma_200, macd, macd_signal = (self._observed(data, key) for key in ("rsi", "current_price", "moving_avg_50", "moving_avg_200", "macd", "macd_signal"))
        trend_score, trend_direction = self._score_trend(price, ma_50, ma_200)
        details: dict[str, Any] = {
            "rsi": rsi,
            "rsi_score": self._score_rsi(rsi),
            "current_price": price,
            "moving_avg_50": ma_50,
            "moving_avg_200": ma_200,
            "trend_score": trend_score,
            "trend_direction": trend_direction,
            "macd": macd,
            "macd_signal": macd_signal,
            "macd_diff": None if macd is None or macd_signal is None else macd - macd_signal,
            "momentum_score": self._score_momentum(macd, macd_signal),
        }
        technical_score, excluded = weighted_mean(
            [
                ("rsi", t.weight_technical_rsi, details["rsi_score"]),
                ("trend", t.weight_technical_trend, trend_score),
                ("momentum", t.weight_technical_momentum, details["momentum_score"]),
            ]
        )
        if technical_score is None:
            raise ValueError("Technical scoring requires at least one observed signal")
        details["excluded_components"] = excluded
        details["technical_score"] = technical_score
        return technical_score, details

    def _score_rsi(self, rsi: float | None) -> float | None:
        """Score RSI: 1.0 in the neutral zone, less towards either extreme."""
        if rsi is None:
            return None
        t = self.thresholds
        bands = (
            (t.rsi_neutral_min, t.rsi_neutral_max, 1.0),
            (t.rsi_good_min, t.rsi_good_max, 0.8),
            (t.rsi_acceptable_min, t.rsi_acceptable_max, 0.6),
            (t.rsi_warning_min, t.rsi_warning_max, 0.4),
        )
        return next((score for low, high, score in bands if low <= rsi <= high), 0.2)

    @staticmethod
    def _score_trend(price: float | None, ma_50: float | None, ma_200: float | None) -> tuple[float | None, str | None]:
        """Score price against both moving averages; needs all three."""
        if price is None or ma_50 is None or ma_200 is None:
            return None, None
        if price > ma_50 > ma_200:
            return 1.0, "strong_uptrend"
        if price > ma_50 and price > ma_200:
            return 0.8, "uptrend"
        if price > ma_200:
            return 0.6, "weak_uptrend"
        if price < ma_50 < ma_200:
            return 0.2, "strong_downtrend"
        if price < ma_50 or price < ma_200:
            return 0.4, "downtrend"
        return 0.5, "sideways"

    def _score_momentum(self, macd: float | None, macd_signal: float | None) -> float | None:
        """Score MACD against its signal line; needs both."""
        if macd is None or macd_signal is None:
            return None
        diff = macd - macd_signal
        if diff > 0:
            return 1.0 if macd > 0 else 0.8
        return 0.6 if abs(diff) < self.thresholds.macd_neutral_threshold else 0.4

    def _observed(self, data: dict[str, Any], key: str) -> float | None:
        """Read one signal and record whether it was there."""
        value = observed(data, key)
        self._track_calculated_field(key, value, None)
        return value

    def _track_calculated_field(self, field_name: str, value: Any, default: Any) -> None:
        """
        Track whether a field was successfully calculated or defaulted.

        Args:
            field_name: Name of the field
            value: Actual value extracted
            default: Default value that would be used

        """
        if self._data_quality_metrics is None:
            return

        # If value equals default, it means we're using fallback
        if value == default or value is None:
            self._data_quality_metrics.record_defaulted_field(field_name, default)
        else:
            self._data_quality_metrics.record_calculated_field(field_name)
