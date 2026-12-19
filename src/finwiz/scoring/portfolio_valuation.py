"""Pure deterministic portfolio valuation: quantities + price/FX -> EUR weights.

No AI, no network — `price_fn` and `fx_fn` are injected for testability and are
the only I/O boundaries. AI Minimalism: when Python can compute it, Python does.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import replace
from typing import Protocol

from finwiz.schemas.portfolio_processing import RawHolding
from finwiz.schemas.portfolio_valuation import HoldingValuation, ValuationResult

# price_fn(ticker) -> (price, native_currency) or None when unavailable.
PriceFn = Callable[[str], tuple[float, str] | None]
# fx_fn(native_currency) -> rate to multiply by for the base currency, or None.
FxFn = Callable[[str], float | None]


class _HasTickerQuantity(Protocol):
    ticker: str
    quantity: float | None


def consolidate_holdings(rows: Iterable[RawHolding]) -> list[RawHolding]:
    """Count a source line once. Only combine matching instruments from distinct sources."""
    lots: dict[str, RawHolding] = {}
    seen: dict[tuple[str, str], RawHolding] = {}
    for row in rows:
        key = (row.ticker, row.source_file)
        if seen.get(key) == row:
            continue
        previous = lots.get(row.ticker)
        if previous is None:
            lots[row.ticker] = row
        else:
            if key in seen or (previous.asset_class, previous.currency) != (row.asset_class, row.currency):
                raise ValueError(f"Ambiguous holding {row.ticker}: verify source, asset class and currency")
            quantity = None if previous.quantity is None or row.quantity is None else previous.quantity + row.quantity
            lots[row.ticker] = replace(previous, quantity=quantity)
        seen[key] = row
    return list(lots.values())


def value_holdings(
    holdings: Iterable[_HasTickerQuantity],
    *,
    base: str = "EUR",
    price_fn: PriceFn,
    fx_fn: FxFn,
) -> ValuationResult:
    """Value each holding and compute portfolio weights.

    For each holding WITH a quantity: resolve (price, native_ccy) via price_fn,
    compute native_value = quantity * price, convert to base via fx_fn(native_ccy).
    Holdings missing quantity/price/FX get weight=None and are excluded from the
    base total. Weights are eur_value / total over the holdings that fully resolved.

    `fx_fn` is expected to already convert a native amount into `base`; `base` is
    not threaded into `fx_fn`. Consolidate source rows before pricing.
    """
    per_ticker: dict[str, HoldingValuation] = {}

    for holding in holdings:
        ticker = holding.ticker
        quantity = holding.quantity
        hv = HoldingValuation(ticker=ticker, quantity=quantity)
        if ticker in per_ticker:
            raise ValueError(f"Unconsolidated ticker {ticker}")
        per_ticker[ticker] = hv

        if quantity is None:
            continue

        priced_pair = price_fn(ticker)
        if priced_pair is None:
            continue

        price, native_ccy = priced_pair
        hv.native_currency = native_ccy
        hv.native_value = quantity * price

        rate = fx_fn(native_ccy)
        if rate is None:
            continue

        hv.eur_value = hv.native_value * rate

    resolved = [hv for hv in per_ticker.values() if hv.eur_value is not None]
    total_eur = sum(hv.eur_value or 0.0 for hv in resolved) if resolved else None
    priced = len(resolved)
    total_count = len(per_ticker)

    if total_eur is not None and total_eur > 0.0:
        for hv in resolved:
            hv.weight = (hv.eur_value or 0.0) / total_eur

    pct = (priced / total_count * 100.0) if total_count else 0.0
    note = f"{priced} of {total_count} holdings priced ({pct:.0f}% by count)"

    return ValuationResult(
        per_ticker=per_ticker,
        total_value_eur=total_eur,
        priced_count=priced,
        total_count=total_count,
        coverage_note=note,
    )
