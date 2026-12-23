"""
Base Asset Analyzer.

Abstract base class defining the interface for asset-specific analysis strategies.
Part of Phase 2A refactoring using Strategy Pattern.
Updated in Phase 2A.3 to support centralized ScoringThresholds.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from finwiz.scoring.components import observed, weighted_mean

if TYPE_CHECKING:
    from finwiz.scoring.thresholds import ScoringThresholds


class AssetAnalyzer(ABC):
    """
    Abstract base class for asset-specific analysis strategies.

    Defines the interface that all asset analyzers must implement:
    - calculate_fundamental_score: Asset-specific fundamental scoring

    Phase 2A.3: Supports centralized ScoringThresholds for all thresholds.
    """

    def __init__(self) -> None:
        """Initialize base analyzer."""
        self._data_quality_metrics = None

    def set_thresholds(self, thresholds: ScoringThresholds) -> None:
        """
        Set scoring thresholds for this analyzer.

        Args:
            thresholds: ScoringThresholds instance with configured values

        """
        self.thresholds = thresholds

    def set_data_quality_metrics(self, metrics: Any) -> None:
        """
        Set data quality metrics tracker.

        Args:
            metrics: DataQualityMetrics instance for tracking field calculations

        """
        self._data_quality_metrics = metrics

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

    def _score_observed(self, data: dict[str, Any], spec: list[tuple[str, float, str, Callable[[float], float]]]) -> tuple[float | None, dict[str, Any]]:
        """Score each ``(field, weight, score_key, score_fn)`` that was observed and rescale the weights over those."""
        details: dict[str, Any] = {}
        components = []
        for field, weight, score_key, score_fn in spec:
            value = observed(data, field)
            self._track_calculated_field(field, value, None)
            details[field] = value
            details[score_key] = None if value is None else score_fn(value)
            components.append((field, weight, details[score_key]))
        score, excluded = weighted_mean(components)
        details["excluded_components"] = excluded
        details["fundamental_score"] = score
        return score, details

    @abstractmethod
    def calculate_fundamental_score(self, data: dict[str, Any]) -> tuple[float | None, dict[str, Any]]:
        """
        Calculate fundamental score for this asset type.

        Args:
            data: Dictionary containing analysis data

        Returns:
            Tuple of (score, details_dict) where:
            - score: Float between 0.0 and 1.0, or None if no scoring component
              had usable data
            - details_dict: Dictionary with scoring breakdown

        """
        pass
