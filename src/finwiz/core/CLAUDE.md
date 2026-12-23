# Core Module

Application bootstrapping and entry point for the FinWiz platform.

## Entry Points

| File | Function | Purpose |
|------|----------|---------|
| `app_initializer.py` | `kickoff()` | Bootstraps and runs the full FinWiz flow |

## Startup Sequence

`kickoff()` performs these steps in order:

1. Initialize configuration (settings, env)
2. Initialize environment
3. Create `FinwizState` instance
4. Create `FinwizFlow` on that state
5. Execute the flow (`flow.kickoff()`)
6. `logging.shutdown()` then `os._exit(<gate exit code>)` — **`kickoff()` never returns.**
   The process is force-terminated so the thread of a holding that timed
   out cannot block `threading._shutdown()`. Nothing written after
   a `kickoff()` call site will ever execute.
