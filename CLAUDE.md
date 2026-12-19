# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Decision report and delivery rules

Follow [PLAN-ACTION-FINWIZ.md](PLAN-ACTION-FINWIZ.md). The first page should let
the reader decide where to direct the next contribution, what to review and
when to wait. A reasoned decision to wait is valid. Work in this order:

1. Reconcile holdings, scores, coverage and thresholds before redesigning the page.
2. Establish the investor mandate before suggesting amounts or comparing indices.
3. Validate entry and exit rules against a benchmark using dated, comparable data.
4. Measure usage throughout. Verify consumers before removing duplicate code.

### Rules for changes

- Think before coding. Trace one concrete failure from source to rendered output,
  state the expected result and reproduce it in a focused test.
  State assumptions. If several interpretations exist, present them; if a simpler
  approach exists, say so. If something is unclear, stop and ask.
- Keep changes surgical. Prefer pure functions for calculations, keep file and
  network access at the edges, and reuse one rule across all consumers.
  Avoid speculative features, new configuration and single-use wrappers.
  No error handling for impossible cases. Match existing style; don't touch adjacent
  code. Remove only orphans your change created; mention other dead code.
  Every changed line traces to the request.
- Turn the task into a check before starting ("fix X" becomes "a test reproduces X,
  then passes"). For multi-step work, give a brief plan with one check per step.
- Use `uv run` for Python, pytest, tooling and hooks. Prefer offline replay with
  synthetic fixtures during development. Keep personal holdings, logs and exports local.
- Include documentation and regression tests with every behavior change. Run
  targeted tests, then the unit suite and project checks. Investigate failures
  without weakening assertions or bypassing hooks. Report any remaining gaps.

### Report invariants and known limitations

- Compare the summary, asset groups and individual rows from the same run.
  The legacy loader searches multiple directories. An old stock placeholder
  once masked a newer ETF result. File timestamps alone cannot prove run identity.
- Pending holdings remain in total coverage and grade distribution. Exclude them
  from recommendations and the score mean. A genuine zero remains an observation.
  Label equal-weight and value-weighted statistics separately.
- A fallback equal to an observed value is indistinguishable by value alone.
  Track provenance at ingestion. Test empty risk inputs before trusting a score.
- Preserve validated price targets through the merge. An upside scenario and a
  protective threshold do not establish a buy limit or a profit-taking price.
  A low grade alone does not demonstrate historical underperformance.
- Treat grade-based badges as legacy output. The planned decision page requires
  evidence, an alternative and a review condition before recommending an action.
- A holdings CSV row without `Quantity` is a watched value: graded, but outside allocation
  and the run gate's valuation check. Never enter a placeholder quantity (`.001`) to make it count.

## Quick Reference

```bash
# Run full portfolio analysis
uv run kickoff

# Install dependencies
uv sync

# Unit tests (default, excludes integration)
make test

# All quality checks (lint + test + unittest.mock check + docs validation + complexity + dead-code)
make check

# Run a single test
uv run pytest tests/unit/data/adapters/test_base_adapter.py::test_name -v -s

# Code quality
make lint                              # ruff check --fix + ruff format
make format                            # same as lint
make mypy                              # uv run mypy src/finwiz

# Coverage (65% minimum threshold)
make coverage
```

`make check` stops at the first failing target. After a failure, run the remaining targets
by name (`make check-unittest-mock check-file-size docs-validate ...`) for the full picture.
Docs checks also scan untracked Markdown (for example `docs/superpowers/plans/`). A failure
there can come from a local draft, not from the diff.

`ruff format` (via `make lint`) formats fenced `python` blocks **inside Markdown**.
A code *fragment* in a python fence gets rewritten on every lint, dirtying the working
tree of whatever branch is checked out. Fence fragments as `text` instead.

## Project Overview

FinWiz is an AI-powered financial analysis platform built with CrewAI. It analyzes portfolios of stocks, ETFs, and crypto using a hybrid approach: deterministic Python scoring ($0, <100ms) for quantitative analysis, and AI crews for qualitative insights only.

## Architecture

### Execution Flow

```
main.py → core/app_initializer.py → flows/orchestrator.py (FinwizFlow)
                                          │
                                          ├── Phase 1: Data Validation (ValidationOrchestrator)
                                          ├── Phase 2: Portfolio Review (ValidationOrchestrator)
                                          ├── Phase 3: Deep Analysis per holding
                                          │     └── analysis/stages/ (run_pipeline; see analysis/CLAUDE.md)
                                          │           collect, quantify, fact_pack [Python, $0]
                                          │           strategic (web research), qualify [AI crew, ~$0.05]
                                          │           synthesize, emit [Python, $0]
                                          ├── Phase 4: Discovery (Python scoring, $0 — NOT the crews)
                                          ├── Phase 5: Alternative Matching
                                          └── Phase 6: Reporting (ReportingOrchestrator)
```

### Key Components

| Component | Location | Role |
|-----------|----------|------|
| Main flow | `flows/orchestrator.py` → `FinwizFlow(Flow[FinwizState])` | Coordinates all phases via orchestrator delegation |
| Flow state | `flow_state.py` → `FinwizState` (Pydantic) | Type-safe state shared across flow phases |
| Analysis pipeline | `analysis/stages/` (`run_pipeline`) | Python scoring + AI insights; `deep_analysis_pipeline.py` is a facade |
| Scoring engine | `scoring/deep_analysis_scorer.py` → `DeepAnalysisScorer` | Composite: 40% fundamental, 30% technical, 30% risk |
| Tool factories | `tools/tool_factories.py` | `get_stock_crew_tools()`, `get_etf_crew_tools()`, etc. |
| Feature flags | `config/features/flags.py` → `is_feature_enabled()` | Environment-based feature toggles with circuit breakers |
| Schemas | `schemas/` | All Pydantic models (hybrid_analysis, etc.) |

### Crew Pattern

Each crew lives in `crews/<name>/` with `config/agents.yaml`, `config/tasks.yaml`, and a crew class using `@CrewBase`.

**`deep_analysis` is the only crew.** It is reached from `analysis/_helpers.py`. The six crews that used to exist — `stock_crew`, `etf_crew`, `crypto_crew`, `investment_discovery_crew`, `portfolio_rebalancing_crew`, `report_crew` — were deleted along with `CrewFactory` (the dependency-injected factory that constructed them at flow startup but never called any of them; see #187) because nothing invoked their execution methods. No `*_export.json` was ever produced by any of them.

## Critical Rules

- **unittest.mock is BANNED** - Use pytest-mock only (`mocker.patch()`). Enforced by ruff and `make check-unittest-mock`.
- **json.dumps** - Always use `default=str` to handle datetime and other non-serializable types.
- **Pydantic models** - All models go in `schemas/`, not in domain folders.
- **Flow methods** - Must return `dict[str, Any]`.
- **self.inputs** - NEVER use in flows (deprecated). Use `self.state` for all state access.
- **Tool instantiation** - Use factory functions from `tools/tool_factories.py`, never instantiate tools directly.
- **AI Minimalism** - Use Python for deterministic tasks (scoring, data collection, synthesis). AI only for qualitative reasoning. When Python and AI disagree, Python wins.
- **Line length** - 180 characters (configured in ruff).

## Testing

Testing conventions and gotchas live in `tests/CLAUDE.md`.

## Deleting code

- **Prove it dead first.** Module-level unreachability is necessary, not sufficient.
  Run `git log -S'<symbol>' --oneline --all`, find the commit that removed the last
  reader, and *read it*. A present-tense grep returning nothing is not proof.
- **Sweep all call surfaces**, not just `src/`: `tests`, `scripts`, `bin`, Makefile
  recipe bodies, `pyproject.toml`, `.pre-commit-config.yaml`, `.github/workflows/`,
  `mkdocs.yml`.
- **Grep both forms** — `scripts/foo.py` *and* dotted `scripts.foo`. `Makefile:165`
  wires a gate as `python -m scripts.check_stage_contract`, invisible to a path grep.
- **Run `uvx vulture src/finwiz --min-confidence 80` before pushing a deletion.**
  Vulture matches names *globally*, so deleting a module can unmask an unused-variable
  warning in a file your diff never touched, failing the CI `extra` job.
- **`ls` lies after a deletion** — stale `__pycache__` leaves the directory listed.
  Check `git ls-files`.
- `pyproject.toml`'s `[tool.ruff.lint.per-file-ignores]` collects deletion residue:
  ruff drops unmatched rows **silently**, so lint stays green while they rot.

## Environment Variables

```bash
OPENAI_API_KEY=...              # Required
SERPER_API_KEY=...              # Required
# Optional: ANTHROPIC_API_KEY, PERPLEXITY_API_KEY, ALPHA_VANTAGE_API_KEY, etc.
# Research providers, research cache and FF_PERPLEXITY_RESEARCH: see src/finwiz/analysis/CLAUDE.md
# Feature flags are all FF_-prefixed, e.g. FF_PERPLEXITY_RESEARCH
#   (full registry: config/features/definitions.py)
# Investment Discovery (Phase 4) runs unconditionally; the
# INVESTMENT_DISCOVERY_ENABLED kill switch was removed.
# DEEP_PORTFOLIO_ANALYSIS is NOT a feature flag and gates nothing — deep
#   analysis always runs. The var is still parsed for API stability only.
# Validation: VALIDATION_STRICTNESS=off|warn|error
# Scenario probabilities: RISK_FREE_RATE=0.045  (Black-Scholes risk-free rate for options-implied probabilities)
```

### Parameterizing a flow run

`crewai flow kickoff` is the sole production entry point. Flow parameters are
passed via CrewAI-native mechanisms — not via argparse.

**Reading the exit code:** use `uv run kickoff`, not `crewai flow kickoff`. The
run gate sets the process exit code (0 pass/warn, 1 fail, 2 could-not-evaluate),
but the vendored CLI catches the child's `CalledProcessError` and returns 0
regardless, so `crewai flow kickoff` reports success for every run. Anything
that inspects `$?` — cron, CI, a shell `&&` — must call `uv run kickoff`.
`make gate` re-judges a saved `output/run_summary.json`, but read its verdict
from the printed block, not from `$?`: GNU make exits 2 whenever a recipe
fails, so it reports 2 for FAIL and 2 for ERROR alike — collapsing the one
distinction the exit codes exist to draw. Anything inspecting `$?` must call
`uv run python scripts/run_gate.py output/run_summary.json` directly; that
does return 0/1/2 truthfully.

- **Programmatic:** call `FinwizFlow(state=FinwizState()).kickoff(inputs={...})`.
  Inputs populate the structured `FinwizState` Pydantic fields before any
  `@start()` method runs. The `discovery_enabled` field is preserved for API
  stability but Phase 4 runs unconditionally regardless of its value.


## grepai - Semantic Code Search

`grepai` is installed for intent-based search ("where is the logic that does X"). Run `grepai --help`; pass `--json --compact`. Fall back to Grep/Glob if it errors.
