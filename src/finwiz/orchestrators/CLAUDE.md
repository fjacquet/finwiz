# Orchestrators Module

Business logic orchestration (Application/Service Layer) for coordinating complex multi-step operations. HTML presentation is delegated to `reporting/`.

## Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `deep_analysis_orchestrator.py` | `DeepAnalysisOrchestrator` | Per-holding deep analysis + HTML |
| `discovery_orchestrator.py` | `DiscoveryOrchestrator` | A+ investment discovery + opportunity shortlist |
| `gap_profile_orchestrator.py` | `GapProfileOrchestrator` | Phase 3.6 portfolio gap profile for the opportunity cascade |
| `portfolio_review_orchestrator.py` | `run()` | Run portfolio review |
| `reporting_orchestrator.py` | `ReportingOrchestrator` | Report generation and consolidation |
| `error_handling_orchestrator.py` | `ErrorHandlingOrchestrator` | Error handling & recovery |
| `registry/registry_manager.py` | `RegistryManager` | Orchestration registry |

### `deep_analysis_data_collector.py`

Crypto market data does not come from the collector directly: it is resolved by
`data/crypto_source_orchestrator.py` (CoinGecko primary, yfinance then Kraken as
price fallback, Kraken always consulted as a cross-check). Unresolved fields are
`None` and never a constant — the collector previously wrote `market_cap 10e9`
and `volume_24h 1e9` on every failed lookup, which silently fed 80% of the
crypto fundamental score. See ADR-014.

## Notes

Every orchestrator takes `state: FinwizState` as first positional argument and reads inputs from it.
