"""Show what Yahoo really has for a symbol, and which other listings exist.

Usage: uv run python .claude/skills/check-run/probe_symbol.py SYMBOL_OR_ISIN [...]
"""

import logging
import sys
from collections.abc import Callable
from typing import Any

import yfinance as yf

RATIOS = ("returnOnEquity", "debtToEquity", "revenueGrowth", "profitMargins", "beta")


def attempt(call: Callable[[], Any], default: Any = None) -> Any:
    """Return the call's result, or the default: one empty section must not hide the others."""
    try:
        return call()
    except Exception:
        return default


def history(ticker: yf.Ticker) -> str:
    """Summarise one year of prices; days with trades tell a quiet exchange from a busy one."""
    prices = attempt(lambda: ticker.history(period="1y"))
    if prices is None or prices.empty:
        return "NO price history"
    return f"{len(prices)} days, {int((prices.Volume > 0).sum())} with trades, last {prices.Close.iloc[-1]:.2f} on {prices.index[-1]:%Y-%m-%d}"


def probe(symbol: str) -> None:
    """Print each kind of data separately, then the other listings a text search finds."""
    ticker = yf.Ticker(symbol)
    info = attempt(lambda: ticker.info, {}) or {}
    name = info.get("longName") or info.get("shortName")
    print(f"\n=== {symbol}: {name} | {info.get('quoteType')} | {info.get('exchange')} | {info.get('currency')} | quote {info.get('regularMarketPrice')}")
    print(f"history   {history(ticker)}")
    print(f"ratios    { {key: info.get(key) for key in RATIOS} }")
    if info.get("quoteType") == "EQUITY":
        accounts = attempt(lambda: ticker.income_stmt)
        print(f"accounts  {[str(year.date()) for year in accounts.columns] if accounts is not None and not accounts.empty else 'NONE'}")
    else:
        print(f"fees      {info.get('netExpenseRatio')} % (None = missing)")
    seen = {symbol}
    for query in filter(None, (symbol.split(".")[0], name)):
        for hit in attempt(lambda query=query: yf.Search(query, max_results=10).quotes, []):
            other = hit.get("symbol")
            if other and other not in seen:
                seen.add(other)
                print(f"listing   {other:18} {hit.get('exchDisp')}: {hit.get('longname') or hit.get('shortname')} | {history(yf.Ticker(other))}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    logging.disable(logging.CRITICAL)
    for argument in sys.argv[1:]:
        probe(argument)
