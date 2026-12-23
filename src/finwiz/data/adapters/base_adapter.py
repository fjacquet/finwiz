"""Base adapter interface and error classes for data source adapters."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any


class DataAcquisitionError(Exception):
    """Base exception for data acquisition failures."""

    pass


class InvalidDataError(DataAcquisitionError):
    """Exception for invalid data that fails validation."""

    pass


class TimeoutError(DataAcquisitionError):
    """Exception for data acquisition timeouts."""

    pass


# Ratios, not percentages. Wide on purpose: buybacks push ROE and debt/equity far
# above usual levels, and a pre-revenue company can lose many times its sales.
_PLAUSIBLE: dict[str, tuple[float, float]] = {
    "return_on_equity": (-5.0, 5.0),
    "debt_to_equity": (0.0, 100.0),
    "revenue_growth": (-0.95, 10.0),
    "profit_margin": (-100.0, 1.0),
}


@dataclass
class FundamentalData:
    """Standardized fundamental data structure."""

    ticker: str
    source: str
    timestamp: datetime
    confidence: float  # 0.0 to 1.0

    # Core financial metrics
    return_on_equity: float | None = None
    debt_to_equity: float | None = None
    revenue_growth: float | None = None
    profit_margin: float | None = None

    # Additional context
    raw_data: dict[str, Any] | None = None
    warnings: list[str] | None = None

    def __post_init__(self) -> None:
        """Validate data after initialization."""
        if self.warnings is None:
            self.warnings = []

        # Validate confidence
        if not 0.0 <= self.confidence <= 1.0:
            raise InvalidDataError(f"Confidence must be between 0.0 and 1.0, got {self.confidence}")

    def discard_implausible(self) -> list[str]:
        """Set each out-of-range metric to None and return its name.

        One bad field says nothing about the others: rejecting the whole record
        threw away three good figures whenever ROE passed 200 % (Mastercard,
        Colgate).
        """
        discarded = []
        for name, (low, high) in _PLAUSIBLE.items():
            value = getattr(self, name)
            if value is not None and not low <= value <= high:
                setattr(self, name, None)
                discarded.append(name)
        return discarded

    def get_available_fields(self) -> list[str]:
        """Get list of fields that have non-None values."""
        fields = []
        if self.return_on_equity is not None:
            fields.append("return_on_equity")
        if self.debt_to_equity is not None:
            fields.append("debt_to_equity")
        if self.revenue_growth is not None:
            fields.append("revenue_growth")
        if self.profit_margin is not None:
            fields.append("profit_margin")
        return fields


class BaseDataAdapter(ABC):
    """Base class for all data source adapters."""

    def __init__(self, timeout_seconds: float = 3.0) -> None:
        """Initialize adapter with timeout.

        Args:
            timeout_seconds: Maximum time to wait for data acquisition (default 3.0)
        """
        self.timeout_seconds = timeout_seconds

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Return the name of this data source.

        Returns:
            String identifier for this data source
        """
        pass

    @abstractmethod
    async def get_fundamental_data(self, ticker: str) -> FundamentalData:
        """Get fundamental data for a ticker.

        Args:
            ticker: Stock ticker symbol

        Returns:
            FundamentalData object with available metrics

        Raises:
            DataAcquisitionError: If data cannot be acquired
            InvalidDataError: If data fails validation
            TimeoutError: If request times out
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this data source is currently available.

        Returns:
            True if the data source can be used, False otherwise
        """
        pass

    def get_source_info(self) -> dict[str, Any]:
        """Get information about this data source.

        Returns:
            Dictionary with source metadata
        """
        return {"name": self.source_name, "timeout_seconds": self.timeout_seconds, "class": self.__class__.__name__}
