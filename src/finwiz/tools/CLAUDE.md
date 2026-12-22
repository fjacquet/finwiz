# Tools Module

Custom CrewAI tools for financial data retrieval, analysis, and processing. Tools are how agents interact with external data and perform calculations.

## Notes

Yahoo Finance, Perplexity search, ticker validation, Kraken, news sentiment, ChartImg, DeFi,
valuation, ETF analysis and A+ scoring/screening tools come from `crewai-custom-tools` (see below).

Always use the factories in `tool_factories.py`; never instantiate tools directly.
Rate limiting and API key validation come from `crewai_custom_tools.core`.

## Entry Points

| File | Function/Class | Purpose |
|------|---------------|---------|
| `tool_factories.py` | `get_stock_crew_tools()` | Stock crew tool set |
| `tool_factories.py` | `get_etf_crew_tools()` | ETF crew tool set |
| `tool_factories.py` | `get_crypto_crew_tools()` | Crypto crew tool set |
| `tool_factories.py` | `get_valuation_tool()` | Single valuation tool |
| `tool_factories.py` | `get_etf_analysis_tool()` | Single ETF analysis tool |
| `logger.py` | `get_logger()` | Project-wide logger |

There is no discovery or deep-analysis factory here. Deep-analysis tool
selection lives in `crews/deep_analysis/tool_routing.py`.

### `enhanced_crypto_tool.py`

`EnhancedCryptoAnalysisTool` does NOT raise on an unknown symbol: it returns
invented numbers tagged `sources == ["Fallback Data"]`. Any programmatic caller
must check that marker and treat it as a failure. `data/adapters/crypto/
coingecko_adapter.py` is the reference consumer. It also keys on the bare
symbol, so `BTC-USD` must be normalized to `BTC` first.

## Centralized tools (crewai-custom-tools)

Generic tools come from the `crewai-custom-tools` package, pinned to a git tag
in `pyproject.toml`. To co-develop against the local checkout, add (do NOT
commit this):

```toml
[tool.uv.sources]
crewai-custom-tools = { path = "../crewai_custom_tools", editable = true }
```

then `uv sync`. Remove the override and re-run `uv lock && uv sync` before
committing. Programmatic callers parse tool output with
`crewai_custom_tools.core.results.parse_tool_result()` — central tools return
the `{"success", "data", "error"}` JSON envelope, never bare dicts.

`ValuationTool` and `ETFAnalysisTool` also come from `crewai_custom_tools`
(both agent-facing only — no finwiz code parses their output). `tool_factories.py`
keeps thin `get_valuation_tool()`/`get_etf_analysis_tool()` shims that just
construct the central classes, preserving the factory seam that
`crews/deep_analysis/tool_routing.py` and the unit tests patch against.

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
`tools/screening_ranking.py`, `tools/screening_utils.py`). Unlike
`ValuationTool`/`ETFAnalysisTool`, `APlusScoringTool._run` output IS parsed
programmatically (by `ScreeningRanking.score_candidates`'s
detailed-analysis path, internal to the central package) — always go
through `parse_tool_result()`, never index the raw JSON string.
