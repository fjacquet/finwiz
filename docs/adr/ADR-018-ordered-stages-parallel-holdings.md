# ADR-018: Ordered Stages, Parallel Holdings

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** FinWiz Core Team
- **Supersedes:** ADR-004 (Synchronous-First Analysis Pipeline)

## Context

ADR-004 asked for synchronous code to get a fixed order of steps. Those are two
different things: a step can wait for the previous one whether or not the code is
synchronous. It also forbade parallel holdings, which the code has had for months.

## Decision

- **Within a holding**, stages run strictly in order: collect, quantify, facts,
  research, qualify, synthesize, emit. A failed stage leaves that holding pending. Research
  is the exception: it is not a stage, and without it the prompt says so.
- **Across holdings**, analysis is parallel (`DEEP_ANALYSIS_BATCH_SIZE`), each holding
  in its own thread with its own budget. No global timeout discards finished work.
- **Scoring** has no I/O and no shared state, so its result cannot depend on order.
  Ranking runs once, after every holding is done.
- **Network calls** may be async. What crosses threads uses `threading` primitives,
  because each holding has its own event loop.

## Consequences

- Same data, same scores. The AI text and the research still vary between runs.
- Results must not depend on which holding ends first; anything shared needs a lock.
- A holding's thread cannot be stopped from outside. LLM requests cancel themselves
  on their own budget (ADR-017); a blocked data call can outlive the holding, which is
  why the process ends with `os._exit`.

## References

- `src/finwiz/orchestrators/deep_analysis_orchestrator.py`, `src/finwiz/analysis/stages/__init__.py`
