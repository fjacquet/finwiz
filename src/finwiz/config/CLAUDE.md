# Config Module

Configuration management — environment settings, feature flags, LLM config, and performance tuning.

## Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `settings.py` | `FinWizSettings` | Main Pydantic settings (env loading) |
| `settings.py` | `get_settings()` | Cached settings singleton |
| `features/flags.py` | `is_feature_enabled()` | Check feature flag status |
| `features/definitions.py` | `create_default_flags()` | All flag definitions |
| `llm/llm_config.py` | `get_configured_llm()` | Get LLM for general use |
| `llm/llm_config.py` | `get_llm_for_crew()` | Get LLM configured for crew execution |
| `performance/performance_config.py` | `get_performance_config_manager()` | Manager holding the active `OptimizationMode` |
| `performance/performance_config.py` | `is_maximum_speed_mode()` / `is_balanced_mode()` / `is_baseline_mode()` | Mode predicates |
| `performance/performance_config.py` | `get_batch_size()` | Batch size for the active mode |

## Environment Variables

```bash
OPENAI_API_KEY=...           # Required
SERPER_API_KEY=...           # Required
ANTHROPIC_API_KEY=...        # Optional
BATCH_PREFETCH_ENABLED=true
DEEP_ANALYSIS_BATCH_SIZE=5
MAX_RETRIES=3
FF_PORTFOLIO_AWARE_DISCOVERY=false  # Feature flags use FF_ prefix
```

## Notes

`max_batch_processing_time_seconds` is on the nested `settings.hybrid_analysis`, not on `FinWizSettings`.
