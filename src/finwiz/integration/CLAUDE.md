# Integration Module

Data integration layer: manages data flow between phases, caches and external sources. "Crew" in names is historical.

## Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `manager.py` | `CrewDataIntegrationManager` | Central coordinator for crew data flow |
| `accessor.py` | `CrewDataAccessor` | Read-only access to crew data |
| `batch_data_prefetcher.py` | `BatchDataPreFetcher` | Prefetch data in bulk before the analysis |

## Notes

- `CrewDataIntegrationManager` is built from paths, not a config object; there is no per-ticker accessor.
- `get_crew_data_with_freshness_check` (`orchestrators/registry/registry_data_retrieval.py`) returns the
  **newest** matching file (`discovery_output_*.json` for `discovery`, `*.json` otherwise). `crew_name` is not validated.
- `get_upstream_data` (same file) reads `{crew_name}_latest.json` instead. The two have different contracts.
