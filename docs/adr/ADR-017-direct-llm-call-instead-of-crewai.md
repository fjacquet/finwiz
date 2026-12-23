# ADR-017: One Direct LLM Call Instead of CrewAI

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** FinWiz Core Team
- **Supersedes:** the CrewAI parts of ADR-001, ADR-005, ADR-006, ADR-007 and ADR-013

## Context

Six of the seven crews had been deleted because nothing ran them. The last one
had one agent, one task and no tool: a single completion. The flow had one
`@start` method that called everything else itself. An agent framework earns its
place when agents iterate, choose tools or combine results; none of that is left.

What it cost:

- The schema was sent twice in the prompt until ADR-013 worked around it.
- Token counts accumulated on a shared LLM object and overstated usage 32 times.
- The flow copied its state argument, so the caller never saw the gate's verdict.
- `crewai flow kickoff` returned 0 whatever the run's exit code was.
- A timed-out crew kept running, and spending, in a thread nothing could stop.
- Cost was estimated from a price table; OpenRouter returns the exact figure.
- 61 installed packages (168 to 107), including a vector database, a gRPC stack
  and `litellm`'s own pins that conflicted with security fixes.

Research calls (ADR-012) already went straight to OpenRouter.

## Decision

- `analysis/qualitative_request.py` makes the one call per holding through
  `infrastructure/research/openrouter_structured.py`, with search off.
- Up to three attempts with backoff inside one budget (`FINWIZ_CREW_TIMEOUT`, name
  kept for existing `.env` files). The timeout cancels the request.
- No reply at all is an outage: the stage FAILS and the holding stays pending. A
  reply that cannot be used DEGRADES it to the labelled Python text (ADR-009).
- The model is `LLM_MODEL_DEEP_ANALYSIS`, else `LLM_MODEL_MINI` or
  `LLM_MODEL_STANDARD` as before. Every id goes through OpenRouter.
- The prompt is `analysis/prompts/qualitative.yaml`, static rules first (ADR-013).
- `FinwizFlow` is a plain class with `kickoff()`. It works on the state it is given.
- `crewai-custom-tools` keeps its tools and makes CrewAI an optional extra.

## Consequences

- One HTTP path to maintain, with exact costs for every call.
- `OPENROUTER_API_KEY` is the one required LLM key. A direct OpenAI or Anthropic
  key is no longer used.
- A real multi-step agent would need new plumbing. If one is ever wanted, start
  from what it must iterate on, not from a framework.
- `uv run kickoff` is the only entry point.

## References

- ADR-003 (what the AI may do), ADR-009 (failed versus degraded), ADR-012, ADR-013
