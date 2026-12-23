# LLM Configuration

Every LLM call goes through [OpenRouter](https://openrouter.ai), so one key,
`OPENROUTER_API_KEY`, is enough. `PPLX_API_KEY` is optional: it answers a research
question when OpenRouter fails.

## The two kinds of call

| Call | Per holding | Model setting | Code |
|---|---|---|---|
| Qualitative analysis | 1 | `LLM_MODEL_DEEP_ANALYSIS`, else `LLM_MODEL_MINI`, else `MODEL` | `analysis/qualitative_request.py` |
| Web research (SWOT, Porter, news) | up to 4 | `RESEARCH_MODEL` | `infrastructure/resilience/research_retry.py` |

With `RISK_ASSESSMENT_USE_MINI=false`, the analysis uses `LLM_MODEL_STANDARD`
instead of `LLM_MODEL_MINI`. Without any of these, both use
`google/gemini-3.8-flash`. Model ids are OpenRouter's (`provider/model`); a leading
`openrouter/` is accepted and removed.

The analysis call is made only with `DEEP_ANALYSIS_AI_SUMMARY=true` (see
[Performance](performance.md)). Without it, pages carry short Python text.

## Settings

| Variable | Default | Effect |
|---|---|---|
| `LLM_REASONING_EFFORT` | `low` | `low`, `medium`, `high`, or `none` to send nothing |
| `LLM_MAX_TOKENS_DEEP_ANALYSIS` | `16384` | Reply cap, shared by reasoning and text |
| `OPENAI_TIMEOUT` | `300` | Seconds for one analysis request |
| `FINWIZ_CREW_TIMEOUT` | `600` | Seconds for all attempts on one holding (historical name) |
| `RESEARCH_CONCURRENCY` | `6` | LLM requests in flight, process-wide |
| `RESEARCH_WEB_MAX_RESULTS` | `8` | Web results injected per research call |

## Choosing a model

The analysis asks for one large JSON object under a strict schema. A model that
does not support OpenRouter's `structured_outputs` often returns text that cannot
be used: after three attempts the holding keeps its Python grade and its page says
the AI insight is unavailable. Try a new model on two or three holdings first.

The exact cost of every call is in `output/run_summary.json`, under
`deep_analysis_<class>` and `research_<kind>`.

## See also

- [ADR-017](../adr/ADR-017-direct-llm-call-instead-of-crewai.md): why there is no agent framework
- [ADR-013](../adr/ADR-013-schema-as-prompt-and-strategic-first-qualify.md): how the prompt is built
