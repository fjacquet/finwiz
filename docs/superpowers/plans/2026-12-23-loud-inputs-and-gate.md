# Loud Inputs and an Honest Gate: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A run can no longer look healthy on an incomplete portfolio, a mislabelled price or a missing report.

**Architecture:** The CSV reader raises instead of skipping, and the flow stops when phase 2 failed. The price fallbacks read the quote's own currency. The gate gets one more measured input and one more check.

**Tech Stack:** Python 3.13, Pydantic, pytest, pytest-mock, `uv`.

**Spec:** `docs/superpowers/specs/2026-12-23-loud-inputs-and-gate-design.md`

## Global Constraints

- `uv run` for every Python command. No network in tests. `unittest.mock` is banned; use `mocker`.
- Models live in `schemas/`. Line length 180. No new setting or switch.
- Blank quantity stays a watched value. Inactive rows are not checked.
- Exit codes: phase 2 failure 2, report failure 1.
- Personal holdings never appear in tests, docs or commits.

## Review Focus

- Unquoted decimal comma: `...,true,1,5` splits into an extra cell and reads as `1`. Expect an error naming the line. (Task 1)
- Semicolon CSV or empty file: no `Ticker` column, every row skipped. Expect an error naming the file. (Task 1)
- Header-only file: an owner without crypto. Expect zero holdings, no error. (Task 1)
- Trailing comma: one blank extra cell. Expect the row to load. (Task 1)
- `run_summary.json` written before this change. Expect `report: not measured`, exit 1. (Task 3)

### Task 1: The CSV reader raises and the flow stops

**Files:** Modify `src/finwiz/orchestrators/portfolio_holdings_processor.py`, `src/finwiz/flows/orchestrator.py`. Test `tests/unit/orchestrators/test_portfolio_holdings_processor.py`, `tests/unit/flows/test_run_sequential_workflow.py`.

**Interfaces:** Produces `class PortfolioInputError(ValueError)`; `_parse_quantity(raw: str | None) -> float | None`, blank gives `None`, a non-finite or unreadable value raises `ValueError`.

- [ ] Write failing tests: missing file; bad UTF-8 byte after a good row; no `Ticker` column; two bad quantities (`1'000`, `abc`) both named with their line numbers; `inf`, `-inf`, `nan`; extra cell `1,5`; header-only file gives `[]`; trailing comma loads; bad quantity on an inactive row is ignored. All errors match the file name.
- [ ] Write the failing flow test: `portfolio_review_success = False` raises `RuntimeError` with the stored error; deep analysis, discovery and report are not called.
- [ ] Run both files, expect the new tests to fail.
- [ ] Implement. Rows are collected first; bad lines are raised together at the end of the file.
- [ ] Replace the four tests that pinned silence. Run both files, expect PASS. Commit.

### Task 2: Prices carry their own currency

**Files:** Modify `src/finwiz/tools/portfolio_price_service.py`. Test `tests/unit/tools/test_portfolio_price_service.py`.

- [ ] Write failing tests: direct fallback `NESN.SW` gives CHF; history fallback `ULVR.L` gives `GBp` with its case kept; primary route with currency absent or `N/A` moves to the fallback; no currency anywhere gives `None`.
- [ ] Run, expect FAIL. Implement: `info["currency"]` for the direct route, `ticker.history_metadata["currency"]` for history.
- [ ] Give the two existing fallback tests a currency. Run the file, expect PASS. Commit.

### Task 3: The gate checks the report

**Files:** Modify `src/finwiz/schemas/run_summary.py`, `src/finwiz/analysis/run_gate.py`, `src/finwiz/orchestrators/run_gate_orchestrator.py`, `scripts/run_gate.py`. Test the four matching test files.

**Interfaces:** Produces `ReportInput(available: bool = False, written: bool = False)`, `RunSummary.report`, `report_from(state) -> ReportInput`, and `evaluate(coverage, valuation, fact_pack, phases, cost, report, thresholds)`. The `report` check comes last, severity FAIL.

- [ ] Write failing tests: written passes; not written fails with verdict FAIL; unavailable is `not measured`; through the real `ReportingOrchestrator` a crash gives exit 1; the script on an old summary exits 1.
- [ ] Run, expect FAIL. Implement. Update the check-count and order tests from eight to nine.
- [ ] Run the four files, expect PASS. Commit.

### Task 4: Documentation and full verification

- [ ] Update `CHANGELOG.md`, a dated note in ADR-009, `docs/tutorials/portfolio_analysis.md`, `docs/explanations/REPORT_FILE_STRUCTURE.md`, `CLAUDE.md` (dead link). Commit with the owner's two file deletions.
- [ ] Run `make test`, `make lint`, and the remaining `make check` targets.
- [ ] Break each new rule by hand once (missing file, report crash) through `uv run kickoff`-level code and read the exit code.
