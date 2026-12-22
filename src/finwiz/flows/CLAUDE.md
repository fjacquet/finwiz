# Flows Module

CrewAI Flow orchestration — coordinates the multi-crew financial analysis pipeline.

## Notes

No `__init__.py` exists here. Import directly from the files.

## Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `orchestrator.py` | `FinwizFlow` | Main flow — 6-phase pipeline via orchestrator delegation |
| `orchestrator.py` | `OrchestratorDependencies` | Dependency injection container |
| `orchestrator.py` | `plot()` | Visualize flow structure |

## Flow Phases

`FinwizFlow` coordinates 6 phases via orchestrator delegation:

1. **Data Validation** → `ValidationOrchestrator`
2. **Portfolio Review** → `portfolio_review_orchestrator.run()` (via `ValidationOrchestrator`)
3. **Deep Analysis** → `DeepAnalysisOrchestrator`
4. **Discovery** → `DiscoveryOrchestrator` — runs unconditionally.
   `run_sequential_workflow` calls `check_crypto`, `check_stock` and
   `check_etf` in sequence, with no router and no feature gate; the
   `INVESTMENT_DISCOVERY_ENABLED` kill switch was removed.
5. **Alternative Matching** → `AlternativesMatchingOrchestrator`
6. **Reporting** → `ReportingOrchestrator`

## Critical Rules

- **State Access**: Always `self.state.field`, NEVER `self.inputs` (deprecated)
- **Return Types**: All flow methods must return `dict[str, Any]`
- **Orchestrator Delegation**: Flow methods delegate to orchestrators, don't contain business logic
- **Lazy Loading**: Orchestrators are lazy-loaded via `@property`
