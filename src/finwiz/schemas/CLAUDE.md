# Schemas Module

This directory contains all Pydantic data models for the FinWiz platform. Every data structure used for validation, serialization, and API contracts is defined here.

## Notes

`DataLineage` is a dataclass in `data/data_source_orchestrator.py`; `DataSource` is a
Pydantic model in `integration_models.py`.

## Major Entry Points

### Asset-Specific Schemas

| File | Class | Purpose |
|------|-------|---------|
| `stock.py` | `TenKInsight` | 10-K analysis insights |
| `stock.py` | `MarketSentiment` | Market sentiment data |
| `etf.py` | `ETFFactsheet` | ETF factsheet data |
| `etf.py` | `ETFTopHolding` | ETF holdings |
| `crypto.py` | `CryptoThesis` | Crypto investment thesis |
| `crypto.py` | `OnChainMetrics` | Blockchain metrics |

### Common Schemas

| File | Class | Purpose |
|------|-------|---------|
| `common.py` | `RiskAssessmentStandardized` | Risk assessment (all assets) |
| `common.py` | `PriceTarget` | Price targets |
| `common.py` | `TechnicalIndicators` | Technical analysis data |
| `portfolio_review.py` | `Grade` | Letter grade (A+ to F) |
| `portfolio_review.py` | `PortfolioHolding` | Single holding data |
| `portfolio_review.py` | `PortfolioReview` | Complete portfolio review |

### Quantitative Schemas

| File | Class | Purpose |
|------|-------|---------|
| `quantitative/config_models.py` | `BacktestConfig` | Backtest configuration |
| `quantitative/config_models.py` | `OptimizationConfig` | Optimization settings |
| `quantitative/models.py` | `PerformanceMetrics` | Performance calculations |
| `quantitative/models.py` | `RiskMetrics` | Risk calculations |

### Rebalancing Schemas

| File | Class | Purpose |
|------|-------|---------|
| `rebalancing/core.py` | `AllocationTarget` | Target allocations |
| `rebalancing/trades.py` | `TradeRecommendation` | Trade recommendations |
| `rebalancing/results.py` | `RebalancingResult` | Complete rebalancing output |

### Run & Data Management

| File | Class | Purpose |
|------|-------|---------|
| `run_ledger.py` | run-ledger records | Per-stage JSONL run record |
| `integration_models.py` | `DataSource` | Data source metadata |

Data provenance for a fetch is carried by `DataLineage`, a dataclass in
`data/data_source_orchestrator.py` — not a schema in this package.

### Integration & API Schemas

| File | Class | Purpose |
|------|-------|---------|
| `perplexity.py` | `PerplexitySearchRequest` | Perplexity API request |
| `perplexity.py` | `PerplexitySearchResponse` | Perplexity API response |
| `integration_models.py` | Data integration models | Integration data structures |

## Schema Design Rules

1. **Strict Validation**: All schemas use `extra='forbid'`
2. **Location**: ALL Pydantic models go in `schemas/`, not domain folders
3. **Field Constraints**: Use `Field()` with validation
4. **JSON Serialization**: Support `model_dump_json()` with `default=str`

## Using Schemas

### For Task Output

```yaml
# In tasks.yaml
analysis_task:
  output_pydantic: "TenKInsight"
  output_json: true
```

### For Validation

```python
from pydantic import ValidationError
from finwiz.schemas.stock import TenKInsight

try:
    insight = TenKInsight(**data)
except ValidationError as e:
    logger.error(f"Validation failed: {e}")
```

## JSON Serialization

Always use `default=str` for complex types:

```python
# Pydantic (preferred)
json_str = model.model_dump_json(indent=2)

# Manual (fallback)
import json

json_str = json.dumps(data, default=str, indent=2)
```

## Testing

```bash
# Test all schemas
uv run pytest tests/unit/schemas/ -v

# Test specific schema
uv run pytest tests/unit/schemas/test_deep_analysis_result_schema.py -v

# Type checking
uv run mypy src/finwiz/schemas/
```
