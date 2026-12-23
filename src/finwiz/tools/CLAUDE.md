# Tools Module

Data retrieval and analysis helpers, called directly by the pipeline with `tool._run(...)`. No agent uses them (ADR-017).

## Notes

Yahoo Finance, Perplexity search, ticker validation, Kraken, news sentiment, ChartImg, DeFi,
valuation, ETF analysis and A+ scoring/screening tools come from `crewai-custom-tools` (see below).

`BaseTool` comes from `crewai_custom_tools.core.base_tool`, never from `crewai`.
Rate limiting and API key validation come from `crewai_custom_tools.core`.

## Entry Points

| File | Function/Class | Purpose |
|------|---------------|---------|
| `quantitative_analysis_tool.py` | `QuantitativeAnalysisTool` | Indicators, risk and performance for one ticker |
| `standardized_sentiment_tool.py` | `get_standardized_sentiment_tool()` | News sentiment |
| `enhanced_sec_tool.py` | `EnhancedSECAnalysisTool` | 10-K sections |
| `portfolio_price_service.py` | `PortfolioPriceService` | Current prices with their own currency |
| `logger.py` | `get_logger()` | Project-wide logger |

### `enhanced_crypto_tool.py`

`EnhancedCryptoAnalysisTool` does NOT raise on an unknown symbol: it returns
invented numbers tagged `sources == ["Fallback Data"]`. Any programmatic caller
must check that marker and treat it as a failure. `data/adapters/crypto/
coingecko_adapter.py` is the reference consumer. It also keys on the bare
symbol, so `BTC-USD` must be normalized to `BTC` first.

## Centralized tools (crewai-custom-tools)

Generic tools come from the `crewai-custom-tools` package, pinned in
`pyproject.toml` and installed without its `[crewai]` extra. To co-develop against the local checkout, add (do NOT
commit this):

```toml
[tool.uv.sources]
crewai-custom-tools = { path = "../crewai_custom_tools", editable = true }
```

then `uv sync`. Remove the override and re-run `uv lock && uv sync` before
committing. Programmatic callers parse tool output with
`crewai_custom_tools.core.results.parse_tool_result()` — central tools return
the `{"success", "data", "error"}` JSON envelope, never bare dicts.

The A+ grading cluster also comes from `crewai_custom_tools`:
`APlusScoringTool` (`crewai_custom_tools.tools.analytics.a_plus_scoring`,
`.name = "A+ Investment Scoring Tool"`) and `APlusScreeningTool`
(`crewai_custom_tools.tools.analytics.aplus_screening`, `.name =
"aplus_screening"` — renamed from finwiz's `MarketScreeningTool` to avoid
colliding with the package's own live-data `market_screening` tool).
`finwiz.discovery.candidate_scorer` and `finwiz.discovery.universe_provider`
import the supporting `ScreeningCriteria`/`ScreeningRanking`/`ScreeningUtils`
classes directly from `crewai_custom_tools.tools.analytics.*` (verbatim
ports of finwiz's former `tools/screening_criteria.py`,
`tools/screening_ranking.py`, `tools/screening_utils.py`). `APlusScoringTool._run` output IS parsed
programmatically (by `ScreeningRanking.score_candidates`'s
detailed-analysis path, internal to the central package) — always go
through `parse_tool_result()`, never index the raw JSON string.
