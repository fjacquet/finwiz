"""
Portfolio holdings processor for complete data processing.

This module ensures ALL holdings from CSV files are processed and included in reports,
even if validation fails. It provides transparency about what was processed and why.

Performance: Uses parallel processing with asyncio.gather() to process multiple holdings
concurrently, reducing processing time from ~1 second per holding to ~2-5 seconds total
for 66 holdings (13-33x speedup).
"""

from __future__ import annotations

import asyncio
import csv
import logging
import math
import os
import time
from collections import Counter
from collections.abc import Iterable
from operator import itemgetter
from pathlib import Path
from typing import Any, cast

from crewai_custom_tools import TickerExistenceValidationTool
from crewai_custom_tools.core.results import ToolResultError, parse_tool_result

from finwiz.orchestrators.portfolio_review.decisions import (
    assess_risk,
    build_citations,
    build_rationale,
    calculate_score,
    create_error_decision,
)
from finwiz.schemas.portfolio_processing import (
    AssetClass,
    ProcessingResult,
    ProcessingSummary,
    RawHolding,
)
from finwiz.schemas.portfolio_review import HoldingDecision
from finwiz.scoring.grading_system import score_to_grade

logger = logging.getLogger(__name__)


class PortfolioInputError(ValueError):
    """A holdings file that cannot be read completely."""


def _parse_quantity(raw: str | None, extra: Iterable[str] | None = None) -> float | None:
    """Parse a CSV Quantity cell. Blank means a watched value; anything else must be a finite number.

    ``extra`` holds cells beyond the header: an unquoted ``1,5`` arrives as ``1`` plus ``5``.
    """
    s = ",".join([raw or "", *(extra or [])]).strip().rstrip(",")
    if not s:
        return None
    try:
        value = float(s)
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise ValueError(repr(s))
    return value


class PortfolioHoldingsProcessor:
    """Process ALL portfolio holdings from CSV files with complete transparency."""

    def __init__(self) -> None:
        """Initialize the portfolio holdings processor."""
        self.validator = TickerExistenceValidationTool()
        self.processing_results: list[ProcessingResult] = []

    def normalize_ticker(self, raw: str, asset_class: AssetClass | None = None) -> str:
        """
        Normalize ticker symbol by removing prefixes and adding suffixes.

        Args:
            raw: Raw ticker string from CSV
            asset_class: Asset class (used for crypto normalization)

        Returns:
            Normalized ticker symbol

        Requirements: 19.3 (Crypto Ticker Normalization)

        """
        s = (raw or "").strip()

        # Remove YAHOO: prefix if present
        if s.upper().startswith("YAHOO:"):
            s = s.split(":", 1)[1]

        # Requirement 19.3: Add -USD suffix for crypto tickers if not already present
        if asset_class == "crypto" and s and not s.endswith("-USD"):
            # Only add suffix if it's a simple ticker (no existing suffix)
            if "-" not in s:
                logger.debug(f"Normalizing crypto ticker: {s} → {s}-USD")
                return f"{s}-USD"

        return s

    def load_all_holdings(
        self,
        stock_csv: Path | None = None,
        etf_csv: Path | None = None,
        crypto_csv: Path | None = None,
    ) -> list[RawHolding]:
        """
        Load ALL holdings from CSV files.

        Args:
            stock_csv: Path to stock holdings CSV
            etf_csv: Path to ETF holdings CSV
            crypto_csv: Path to crypto holdings CSV

        Returns:
            List of all raw holdings from all CSV files

        Raises:
            PortfolioInputError: If a given file is missing or cannot be read completely

        """
        all_holdings: list[RawHolding] = []

        # Load stocks
        if stock_csv:
            logger.info(f"Loading stock holdings from {stock_csv}")
            stocks = self._read_csv_holdings(stock_csv, "stock")
            all_holdings.extend(stocks)
            logger.info(f"Loaded {len(stocks)} stock holdings")

        # Load ETFs
        if etf_csv:
            logger.info(f"Loading ETF holdings from {etf_csv}")
            etfs = self._read_csv_holdings(etf_csv, "etf")
            all_holdings.extend(etfs)
            logger.info(f"Loaded {len(etfs)} ETF holdings")

        # Load crypto
        if crypto_csv:
            logger.info(f"Loading crypto holdings from {crypto_csv}")
            cryptos = self._read_csv_holdings(crypto_csv, "crypto")
            all_holdings.extend(cryptos)
            logger.info(f"Loaded {len(cryptos)} crypto holdings")

        logger.info(f"Total holdings loaded: {len(all_holdings)}")
        return all_holdings

    def _read_csv_holdings(self, path: Path, asset_class: AssetClass) -> list[RawHolding]:
        """
        Read holdings from a single CSV file.

        Honors the optional `Active` column: rows with `Active=false` are skipped
        and a single INFO summary log is emitted per asset class.

        Args:
            path: Path to CSV file
            asset_class: Type of asset (stock, etf, crypto)

        Returns:
            List of raw holdings from the CSV

        Raises:
            PortfolioInputError: Naming the file and every line that cannot be read

        """
        holdings: list[RawHolding] = []
        skipped: list[str] = []
        bad_lines: list[str] = []

        try:
            with path.open(newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f, restkey="_extra")
                if "Ticker" not in (reader.fieldnames or []):
                    raise PortfolioInputError(f"{path}: no 'Ticker' column; expected a comma-separated file with a header")
                for line_num, row in enumerate(reader, start=2):  # Start at 2 (header is line 1)
                    name = (row.get("Name") or "").strip()
                    ticker = self.normalize_ticker(row.get("Ticker") or "", asset_class=asset_class)
                    currency = (row.get("Currency") or "").strip()
                    active_raw = (row.get("Active") or "true").strip().lower()
                    quantity_raw = row.get("Quantity")
                    # Some broker exports repeat the symbol before currency.
                    extra = row.get("_extra")
                    if extra and len(extra) == 1 and currency.upper() == f"YAHOO:{ticker.upper()}" and active_raw.isalpha() and len(active_raw) == 3:
                        currency, active_raw, quantity_raw = active_raw.upper(), (quantity_raw or "").strip().lower(), extra[0]
                        logger.warning("CSV line %s: recovered repeated ticker for %s", line_num, ticker)
                        extra = None

                    # Log every row we encounter
                    logger.debug(f"CSV line {line_num}: name='{name}', ticker='{ticker}', currency='{currency}', active='{active_raw}', asset_class='{asset_class}'")

                    # Skip completely empty rows
                    if not name and not ticker:
                        logger.debug(f"Skipping empty row at line {line_num}")
                        continue

                    # Skip inactive rows (delisted, insufficient history, etc.)
                    if active_raw == "false":
                        skipped.append(ticker or name)
                        continue

                    try:
                        quantity = _parse_quantity(quantity_raw, extra)
                    except ValueError as e:
                        bad_lines.append(f"line {line_num} ({ticker or name}): {e}")
                        continue

                    # Create holding even if data is incomplete
                    holdings.append(
                        RawHolding(
                            asset_class=asset_class,
                            name=name or "Unknown",
                            ticker=ticker or "UNKNOWN",
                            currency=currency or "USD",
                            source_file=str(path),
                            line_number=line_num,
                            quantity=quantity,
                        )
                    )

        except (OSError, UnicodeDecodeError, csv.Error) as e:
            raise PortfolioInputError(f"{path}: cannot be read: {e}") from e

        if bad_lines:
            raise PortfolioInputError(f"{path}: unreadable quantity or extra column, write 1000 or 1.5 without separators: {'; '.join(bad_lines)}")

        if skipped:
            logger.info(
                "Skipped %d inactive %s holdings: %s",
                len(skipped),
                asset_class,
                ", ".join(skipped),
            )

        return holdings

    async def process_holdings(
        self,
        holdings: list[RawHolding],
        base_currency: str = "CHF",
        keep_threshold: float = 0.65,  # Aligned with sell_threshold (C grade)
    ) -> list[HoldingDecision]:
        """
        Process ALL holdings in parallel for massive performance gains.

        This method uses asyncio.gather() to process multiple holdings concurrently,
        reducing total processing time from ~1 second per holding (sequential) to
        ~2-5 seconds total for 66 holdings (13-33x speedup).

        Args:
            holdings: List of raw holdings to process
            base_currency: Base currency for the portfolio
            keep_threshold: Threshold for KEEP vs SELL decision

        Returns:
            List of holding decisions for ALL holdings

        Performance:
            - Sequential: 66 holdings × 1s = 66 seconds
            - Parallel (limit=10): 66 holdings in ~2-5 seconds (13-33x speedup)

        """
        start_time = time.time()
        logger.info(f"Processing {len(holdings)} holdings in parallel")
        self.processing_results = []

        # Get concurrency limit from environment
        parallel_limit = int(os.getenv("FINWIZ_PARALLEL_LIMIT", "4"))
        logger.info(f"Using parallel processing with limit of {parallel_limit} concurrent holdings")

        # Create semaphore to limit concurrency
        semaphore = asyncio.Semaphore(parallel_limit)

        # Process all holdings in parallel with concurrency limit
        async def process_with_semaphore(idx: int, holding: RawHolding) -> tuple[int, HoldingDecision, ProcessingResult]:
            async with semaphore:
                logger.debug(f"Processing holding {idx}/{len(holdings)}: {holding.ticker} ({holding.name}) - {holding.asset_class}")

                try:
                    decision = await self._process_single_holding(holding, base_currency, keep_threshold)

                    # Record successful processing
                    result = ProcessingResult(
                        holding=holding,
                        decision=decision,
                        success=True,
                        validation_status=decision.data_freshness,
                    )

                    logger.debug(f"Successfully processed {holding.ticker}: decision={decision.decision}, grade={decision.grade}, score={decision.composite_score:.2f}")

                    return (idx, decision, result)

                except Exception as e:
                    logger.error(
                        f"Error processing holding {holding.ticker}: {e}",
                        exc_info=True,
                    )

                    # Create a minimal decision for failed processing
                    decision = create_error_decision(
                        ticker=holding.ticker,
                        name=holding.name,
                        asset_class=holding.asset_class,
                        error_message=str(e),
                    )

                    # Record failed processing
                    result = ProcessingResult(
                        holding=holding,
                        decision=decision,
                        success=False,
                        validation_status="error",
                        error_message=str(e),
                    )

                    return (idx, decision, result)

        # Execute all holdings in parallel
        tasks = [process_with_semaphore(idx, holding) for idx, holding in enumerate(holdings, start=1)]
        results = await asyncio.gather(*tasks)

        # Sort by original index to maintain order (FP pattern: itemgetter)
        results_sorted = sorted(results, key=itemgetter(0))

        # Extract decisions and processing results
        decisions = [decision for _, decision, _ in results_sorted]
        self.processing_results = [result for _, _, result in results_sorted]

        # Calculate performance metrics
        elapsed = time.time() - start_time
        speedup = (len(holdings) * 1.0) / elapsed if elapsed > 0 else 0  # Assume 1s per holding sequential

        logger.info(f"Completed processing {len(decisions)} holdings in {elapsed:.2f}s (~{speedup:.1f}x speedup vs sequential)")
        logger.info(f"Processed in ~{len(holdings) / parallel_limit:.1f} batches of {parallel_limit} concurrent holdings")

        return decisions

    async def _process_single_holding(
        self,
        holding: RawHolding,
        base_currency: str,
        keep_threshold: float,
    ) -> HoldingDecision:
        """
        Process a single holding with validation.

        Args:
            holding: Raw holding to process
            base_currency: Base currency
            keep_threshold: Threshold for KEEP decision

        Returns:
            HoldingDecision for this holding

        """
        # Validate the ticker
        validation_result = self._validate_holding(holding)
        is_valid = validation_result.get("valid", False)

        # Calculate composite score
        score = calculate_score(is_valid, holding.asset_class)

        # Determine decision
        decision = "KEEP" if score >= keep_threshold else "SELL"

        # Generate risk assessment
        risk = assess_risk(is_valid, validation_result)

        # Build rationale
        rationale = build_rationale(is_valid, validation_result, holding.asset_class)

        # Build citations
        citations = build_citations(validation_result)

        # Get grade information
        grade_info = score_to_grade(score)

        # Determine data freshness
        data_freshness = "fresh" if is_valid else "stale"

        return HoldingDecision(
            asset_class=holding.asset_class,
            name=holding.name,
            ticker=holding.ticker,
            currency=holding.currency or base_currency,
            decision=decision,  # type: ignore[arg-type]
            composite_score=score,
            grade=grade_info.grade,
            grade_description=grade_info.description,
            recommended_action=grade_info.action,
            risk=risk,
            rationale_bullets=[rationale],
            citations=citations,
            alternatives=[],
            data_freshness=data_freshness,  # type: ignore[arg-type]
        )

    def _calculate_score(self, is_valid: bool, asset_class: AssetClass) -> float:
        """
        Calculate composite score for a holding.

        This is a wrapper around the calculate_score function for testing purposes.

        Args:
            is_valid: Whether the holding passed validation
            asset_class: Type of asset (stock, etf, crypto)

        Returns:
            Composite score between 0.0 and 1.0

        """
        return calculate_score(is_valid, asset_class)

    def _validate_holding(self, holding: RawHolding) -> dict[str, Any]:
        """
        Validate a holding using the ticker validation tool.

        The central tool returns a canonical `{"success", "data", "error"}`
        envelope; on a reported failure we degrade to a minimal invalid result
        rather than propagating the exception.

        Args:
            holding: Raw holding to validate

        Returns:
            Validation result dictionary

        """
        logger.debug(f"Validating {holding.ticker} as {holding.asset_class}")
        try:
            result = parse_tool_result(self.validator._run(symbol=holding.ticker, asset_class=holding.asset_class))
            logger.debug(f"Validation result for {holding.ticker}: {result}")
            return result
        except ToolResultError as exc:
            logger.warning(f"Validation failed for {holding.ticker}: {exc}")
            return {
                "valid": False,
                "reason": str(exc),
            }

    def get_processing_summary(self) -> ProcessingSummary:
        """
        Get summary of what was processed.

        Returns:
            ProcessingSummary with statistics and details

        """
        total = len(self.processing_results)
        successful = sum(1 for r in self.processing_results if r.success and r.validation_status == "fresh")
        warnings = sum(1 for r in self.processing_results if r.success and r.validation_status != "fresh")
        failed = sum(1 for r in self.processing_results if not r.success)

        # Track excluded holdings (those that failed validation but were still processed)
        excluded: list[tuple[str, str]] = []
        validation_failures: list[tuple[str, str]] = []

        for result in self.processing_results:
            if result.validation_status == "stale" or result.validation_status == "error":
                ticker = result.holding.ticker
                reason = result.error_message or "Validation failed"
                validation_failures.append((ticker, reason))

                # Only truly excluded if processing completely failed
                if not result.success:
                    excluded.append((ticker, reason))

        # Count by asset class using Counter (FP pattern)
        # Cast Literal keys to str for ProcessingSummary compatibility
        by_asset_class = cast(dict[str, int], dict(Counter(r.holding.asset_class for r in self.processing_results)))

        logger.info(f"Processing summary: total={total}, successful={successful}, warnings={warnings}, failed={failed}")

        return ProcessingSummary(
            total_holdings=total,
            processed_successfully=successful,
            processed_with_warnings=warnings,
            failed_to_process=failed,
            excluded_holdings=excluded,
            by_asset_class=by_asset_class,
            validation_failures=validation_failures,
        )
