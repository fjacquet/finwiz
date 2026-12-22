# Cache Module

Caching infrastructure for analysis results. Three distinct caches live here:
- `AnalysisCacheManager` — per-ticker crew analysis results (24h TTL, JSON on disk)
- `FactPackCache` — verified Perplexity fact packs (v5.2; freshness-banded, no
  hard TTL eviction). See ADR-010.
- `ResearchCache` — successful web-research answers (SWOT, Porter, news),
  used only by `research_with_retry` when a caller passes `cache_key`. TTL per
  kind lives in `research_retry._CACHE_TTL`, not here. See ADR-015.

## Notes

`analysis_cache_manager.py` is split across `_models.py` and `_helpers.py` only to
respect the 300-line cap; the manager's public API is unchanged.

`finwiz.infrastructure.caching.manager` is a different layer (in-memory `CacheManager`).

## Major Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `analysis_cache_manager.py` | `AnalysisCacheManager` | Central cache for crew analysis results |
| `analysis_cache_manager.py` | `get_analysis_cache_manager()` | Process-wide singleton accessor |
| `_models.py` | `CrewAnalysisResult` | Pydantic model for cached analysis payload |
| `_models.py` | `CachedAnalysis` | Cache envelope with TTL/age helpers |
| `fact_pack_cache.py` | `FactPackCache` | v5.2 fact pack cache (path-traversal hardened) |
| `research_cache.py` | `ResearchCache` | Web-research answers under `cache/research/<kind>/<sha256(key)>.json` |

## Cache Configuration

**Not environment-driven.** No code in this module reads `CACHE_BACKEND`,
`CACHE_TTL`, or `CACHE_MAX_SIZE` — setting them has no effect, even though
`.env.example` still lists the first two.

TTL is a constructor argument, defaulting to 24 hours:

```python
AnalysisCacheManager(cache_dir="cache/portfolio_analysis", ttl_hours=24)
```

The per-type TTL registry used elsewhere in the tree
(`CACHE_TTL_{TYPE}`) lives in `infrastructure/caching/ttl_config.py` and is a
separate layer from this one.
