# Data Module

This directory contains the data acquisition layer for fetching financial data from multiple external sources.

## Two source orchestrators

| Module | Asset classes | Shape |
|---|---|---|
| `data_source_orchestrator.py` | stocks | `FundamentalData` — ROE, debt/equity, revenue growth, profit margin. Async adapters. |
| `crypto_source_orchestrator.py` | crypto | `CryptoMarketData` — price, market cap, volume, supplies. Sync adapters. |

They share a contract — per-field lineage, confidence, `None` for anything
unresolved — and deliberately not a base class: `FundamentalData` is hardwired
to four equity metrics with equity validation bounds. Crypto adapters are
synchronous because both underlying tools are, and the calling collector runs
one thread per holding. See ADR-014.

## Major Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `data_source_orchestrator.py` | `DataSourceOrchestrator` | Coordinate multiple data sources |
| `data_source_orchestrator.py` | `async get_fundamental_data()` | Waterfall fetch with fallback |
| `adapters/yfinance_adapter.py` | `YFinanceAdapter` | Yahoo Finance data |
| `adapters/alpha_vantage_adapter.py` | `AlphaVantageAdapter` | Alpha Vantage data |
| `adapters/base_adapter.py` | `BaseDataAdapter` | Abstract adapter interface |
| `adapters/base_adapter.py` | `FundamentalData` | Standardized per-source result |

## Data Source Priority

```
1. Yahoo Finance (FREE, PRIMARY)
   └── Historical prices, fundamentals, info

2. Alpha Vantage (API KEY required)
   └── Intraday, earnings, news

3. Tiingo (API KEY required)
   └── End-of-day, IEX real-time

4. EOD Historical Data (API KEY required)
   └── Global exchanges, splits, dividends
```

## Notes

The equity orchestrator and its adapter APIs are **async** and return dataclasses, not dicts. Crypto adapters are sync (see above).

## Adapter Interface

All adapters implement `BaseDataAdapter` — three abstract members, one of them
async:

```python
class BaseDataAdapter(ABC):
    """Base interface for all data adapters."""

    @property
    @abstractmethod
    def source_name(self) -> str:
        """Name of this data source."""

    @abstractmethod
    async def get_fundamental_data(self, ticker: str) -> FundamentalData:
        """Get fundamental data for a ticker."""

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this data source is currently available."""
```

`FundamentalData` (a dataclass, `base_adapter.py:28`) carries `ticker`,
`source`, `timestamp`, `confidence`, the four core metrics
(`return_on_equity`, `debt_to_equity`, `revenue_growth`, `profit_margin`),
plus `raw_data` and `warnings`. Confidence outside `0.0-1.0` raises
`InvalidDataError` at construction.

## Fallback Strategy

Handled internally, not by a public method. `get_fundamental_data()` runs
`_orchestrate_data_acquisition()` under a total timeout; if that leaves fields
missing it calls `_apply_fallback()` (`data_source_orchestrator.py:239`), which
fills only the still-`None` fields from industry averages for the sector.

A fallback fill is never silent. It sets `used_fallback`, appends
`"IndustryAverages"` to `sources_attempted` / `sources_succeeded`, and adds the
warning `"Used industry averages for missing fields"`. Confidence is then
scaled by provenance (`_calculate_confidence`, :261):

| Source that succeeded | Confidence |
|---|---|
| YFinance | 0.95 × completeness |
| AlphaVantage | 0.85 × completeness |
| Tiingo / EOD | 0.75 × completeness |
| industry-average fallback | 0.50 × completeness |
| nothing | 0.30 × completeness |

## Environment Variables

```bash
# Optional API keys (Yahoo Finance works without)
ALPHA_VANTAGE_API_KEY=your_key
TIINGO_API_KEY=your_key
EOD_API_KEY=your_key

# Performance settings
ENABLE_ALPHA_VANTAGE=false  # Read by config/batch_prefetch_config.py:141
```

## Testing

```bash
# Test data adapters
uv run pytest tests/unit/data/ -v

# Per-adapter tests
uv run pytest tests/unit/data/adapters/ -v

# Integration tests (requires API keys)
uv run pytest tests/integration/test_data_source_orchestrator.py -v -m integration
```
