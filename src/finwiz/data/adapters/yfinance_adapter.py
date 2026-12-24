"""Async wrapper for YFinance adapter."""

import asyncio
from datetime import datetime, timedelta
from typing import Any

try:
    import yfinance as yf
except ImportError:
    yf = None

import builtins

from finwiz.config.yfinance_config import configure_yfinance
from finwiz.tools.logger import get_logger

from .base_adapter import BaseDataAdapter, DataAcquisitionError, FundamentalData, TimeoutError


class YFinanceAdapter(BaseDataAdapter):
    """YFinance adapter for fundamental data acquisition.

    Primary adapter for US stocks. Fast and free, but sometimes missing data.
    Uses yfinance v1.0+ retry mechanism for improved reliability.
    """

    def __init__(self, timeout_seconds: float = 3.0) -> None:
        super().__init__(timeout_seconds)
        self.logger = get_logger(__name__)

        if yf is None:
            self.logger.warning("yfinance not installed, YFinanceAdapter will be unavailable")
        else:
            # Configure yfinance with centralized settings (retry mechanism, etc.)
            configure_yfinance()

    @property
    def source_name(self) -> str:
        """Return the name of this data source."""
        return "yfinance"

    def is_available(self) -> bool:
        """Check if yfinance is available."""
        return yf is not None

    async def get_fundamental_data(self, ticker: str) -> FundamentalData:
        """Get fundamental data from yfinance.

        Args:
            ticker: Stock ticker symbol

        Returns:
            FundamentalData with available metrics

        Raises:
            DataAcquisitionError: If data cannot be acquired
            TimeoutError: If request times out
        """
        if not self.is_available():
            raise DataAcquisitionError("yfinance not available")

        try:
            # Run yfinance call in thread pool to avoid blocking
            data = await asyncio.wait_for(asyncio.get_event_loop().run_in_executor(None, self._fetch_yfinance_data, ticker), timeout=self.timeout_seconds)

            return self._parse_yfinance_data(ticker, data)

        except builtins.TimeoutError:
            raise TimeoutError(f"YFinance request timed out after {self.timeout_seconds}s for {ticker}")
        except Exception as e:
            raise DataAcquisitionError(f"YFinance error for {ticker}: {e!s}")

    def _fetch_yfinance_data(self, ticker: str) -> dict:
        """Fetch data from yfinance (blocking call)."""
        try:
            stock = yf.Ticker(ticker)
            info: dict[str, Any] = stock.info

            if not info or "symbol" not in info:
                raise DataAcquisitionError(f"No data returned for {ticker}")

            return info

        except Exception as e:
            self.logger.debug(f"YFinance fetch error for {ticker}: {e}")
            raise

    def _parse_yfinance_data(self, ticker: str, data: dict) -> FundamentalData:
        """Parse yfinance data into standardized format."""
        warnings = []

        # Extract ROE
        roe = self._extract_float(data, "returnOnEquity", warnings, "ROE")

        # Extract Debt to Equity
        debt_to_equity = self._extract_float(data, "debtToEquity", warnings, "Debt-to-equity")
        # yfinance returns debtToEquity as percentage (e.g. 102.63 for 102.63%).
        # Normalize to ratio (1.0263) for consistency with the rest of the codebase.
        if debt_to_equity is not None:
            debt_to_equity = debt_to_equity / 100.0

        # Extract Revenue Growth
        revenue_growth = self._extract_float(data, "revenueGrowth", warnings, "Revenue growth")

        # Extract Profit Margin
        profit_margin = self._extract_float(data, "profitMargins", warnings, "Profit margin")

        # Create FundamentalData object
        fundamental_data = FundamentalData(
            ticker=ticker,
            source="YFinance",
            timestamp=datetime.now(),
            confidence=1.0,  # YFinance is primary source
            return_on_equity=roe,
            debt_to_equity=debt_to_equity,
            revenue_growth=revenue_growth,
            profit_margin=profit_margin,
            raw_data=data,
            warnings=warnings,
        )

        if warnings:
            self.logger.debug(f"YFinance warnings for {ticker}: {warnings}")

        return fundamental_data

    def _extract_float(self, data: dict, key: str, warnings: list, field_name: str) -> float | None:
        """Extract float value from yfinance data."""
        try:
            value = data.get(key)
            if value is None:
                warnings.append(f"{field_name} not available")
                return None
            return float(value)
        except (ValueError, TypeError):
            warnings.append(f"{field_name} invalid format")
            return None


# Annual accounts come out a few months after year end, so a healthy company's latest can be over a year old.
_MAX_ACCOUNTS_AGE = timedelta(days=550)


class YFinanceStatementsAdapter(YFinanceAdapter):
    """Ratios computed from the annual accounts, for companies Yahoo gives no ready-made ratio for.

    Some large European companies have five years of accounts there and not one ratio.
    Asked last, because a trailing twelve-month ratio from any source is more recent.
    """

    @property
    def source_name(self) -> str:
        """Return the name of this data source."""
        return "yfinance_statements"

    def _fetch_yfinance_data(self, ticker: str) -> dict:
        """Fetch the latest annual figures, and the previous year's revenue (blocking call)."""
        stock = yf.Ticker(ticker)
        income, balance = stock.income_stmt, stock.balance_sheet
        for statement in (income, balance):
            if statement.empty or datetime.now() - statement.columns[0] > _MAX_ACCOUNTS_AGE:
                raise DataAcquisitionError(f"No recent annual accounts for {ticker}")

        def figure(statement: Any, line: str, year: int = 0) -> float | None:
            if line not in statement.index or year >= statement.shape[1]:
                return None
            value = float(statement.loc[line].iloc[year])
            return None if value != value else value  # NaN is the only value unequal to itself

        return {
            "net_income": figure(income, "Net Income"),
            "revenue": figure(income, "Total Revenue"),
            "previous_revenue": figure(income, "Total Revenue", 1),
            "equity": figure(balance, "Stockholders Equity"),
            "debt": figure(balance, "Total Debt"),
        }

    def _parse_yfinance_data(self, ticker: str, data: dict) -> FundamentalData:
        """Compute the four ratios; one whose figures are missing stays None."""

        def ratio(numerator: str, denominator: str) -> float | None:
            # A negative base flips the sign: a loss over negative equity would read as a good return.
            top, bottom = data[numerator], data[denominator]
            return top / bottom if top is not None and bottom is not None and bottom > 0 else None

        growth = ratio("revenue", "previous_revenue")
        return FundamentalData(
            ticker=ticker,
            source="YFinance annual accounts",
            timestamp=datetime.now(),
            confidence=1.0,
            return_on_equity=ratio("net_income", "equity"),
            debt_to_equity=ratio("debt", "equity"),
            revenue_growth=growth - 1 if growth is not None else None,
            profit_margin=ratio("net_income", "revenue"),
            raw_data=data,
        )
