# Alternatives Matching and Risk-Scale Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish correct final grades, and make the alternatives phase actually match stocks, so the run gate's `alternatives` WARN reflects data rather than a code bug.

**Architecture:** Four surgical fixes in existing modules, no new modules. (1) The strategic recompute reads `risk_score` on its real 0–1, higher-is-better scale. (2) The equity fact pack carries `sector`, which `_extract_sector` already reads. (3) The premature Phase 3 alternatives pass is deleted; Phase 4.5 is the only matcher. (4) One underperformer rule lives in `AlternativeFinder`; the orchestrator stops duplicating it.

**Tech Stack:** Python 3, Pydantic v2, pytest + pytest-mock (unittest.mock is banned), hypothesis, uv, make.

**Spec:** No separate spec. The source is the ponytail audit of 2026-11-21 (this session), findings 1–7, summarised below. Evidence comes from the 2026-11-21 09:21–09:45 run: `output/run_summary.json` (verdict WARN), `output/discovery/consolidated_discovery.json`, and `output/*/*_enriched.json`.

### Source findings

| # | Finding | Evidence |
|---|---|---|
| 1 | `analysis/stages/synthesize.py:96-99` converts `risk_score` with `1 - raw/5` as if it ran 0–5, lower is better. The scorer emits 0–1, higher is better (`scoring/risk_scorer.py:124`). Observed range across 71 holdings: 0.36–1.0. | HPE: F 0.66, T 0.56, R 0.42, strategic ≈0.64 published as C 0.696. The correct composite is ≈0.572 (D). |
| 2 | `EquityFacts` has no `sector`, so `_extract_sector` returns None for every stock and sector matching is always skipped. | Log: "No sector known for MRK". Discovery had PSX B/Energy and TMO C+/Healthcare. SLB (D, Energy), MRK and UNH (D, Healthcare) got nothing. |
| 3 | `DeepAnalysisOrchestrator._match_alternatives` (Phase 3) runs before discovery writes this run's file, reads the previous run's `consolidated_discovery.json`, and writes the result into `portfolio_review`. | First pass at 09:43:30; discovery file written at 09:45:35. Every warning appears twice. |
| 4 | The orchestrator accepts only grades C, D, F (`alternatives_matching_orchestrator.py:123,169`). The finder accepts anything below B (`alternative_finder_tool.py:127`). | C+ holdings never reach the finder. |
| 5 | The recompute tests use `risk_score=0.50` and never assert the resulting number. | `tests/unit/analysis/stages/test_synthesize.py:145,175` |
| 6 | Log lines say "(feature not yet implemented)" for steps that are implemented. | `alternative_finder_tool.py:155,165` |
| 7 | `PORTFOLIO_ENABLE_ALTERNATIVES` is parsed in both entry points. | `alternatives_matching_orchestrator.py:110,276` |

## Global Constraints

- unittest.mock is banned. Use `mocker` (pytest-mock) only; `make check-unittest-mock` enforces it.
- Line length is 180 (ruff). Run `make lint` before each commit.
- All Pydantic models stay in `schemas/`.
- Docs ship in the same branch as the change: CHANGELOG, `analysis/CLAUDE.md`, and any `CLAUDE.md` the change invalidates.
- Start from `main` on a new branch `fix/alternatives-and-risk-scale`. The prompt-audit doc edits on `docs/prompt-audit-config-cleanup` are a separate PR: merge it first. No stacked unmerged PRs.
- Merge PRs with `gh pr merge --merge`. Never squash.
- Before pushing, run `uvx vulture src/finwiz --min-confidence 80`. Task 3 deletes a method, which can unmask a warning elsewhere.
- No new feature flags, env vars or config.

## Review Focus

1. **Grades move for every holding with a strategy score once Task 1 lands.** Expected behaviour: holdings with low risk scores fall and holdings with very safe scores (1.0) rise. Task 1 pins the HPE numbers. The CHANGELOG entry must say grades shift, so a reader comparing two reports does not take it for a regression.
2. **A cached fact pack written before Task 2 has no `sector`.** If the cache version is not bumped, stocks keep `sector=None` for up to the cache TTL and matching stays empty. Task 2 bumps `_SCHEMA_VERSION` and pins the version in a test.
3. **The caller passes `sector=None` but yfinance `info` has one.** The pack must still carry the sector. When both are present, the caller's value wins. Task 2 tests both.
4. **A C+ holding with a same-sector B candidate.** It must get that candidate. Task 4 tests this end to end through `match_alternatives_for_holdings`, using a real `AlternativeFinder` and a temp discovery file.
5. **Sector strings in different case or with whitespace** (`"Healthcare"` vs `" healthcare "`). `_find_sector_alternatives` already casefolds and strips. Task 4's end-to-end test uses mismatched case so a regression there fails.

---

### Task 1: Strategic recompute reads risk on its real scale

**Files:**

- Modify: `src/finwiz/analysis/stages/synthesize.py:93-99`
- Modify: `src/finwiz/flow_state_models.py:35` (the `risk_score` Field)
- Modify: `src/finwiz/analysis/CLAUDE.md:181`
- Test: `tests/unit/analysis/stages/test_synthesize.py` (in the class that holds `test_recompute_still_runs_when_fundamental_is_present`)

**Interfaces:**

- Consumes: `DeepAnalysisScorer.recompute_with_strategic(*, fundamental_score, technical_score, risk_score, strategic_score) -> tuple[float, str, str]` (unchanged; its docstring already says `risk_score` is 0–1).
- Produces: `_apply_strategic_recompute(result, enriched) -> DeepAnalysisResult`, with the same signature. The `risk_score` passed to the scorer is now `result.risk_score` as is.

- [ ] **Step 1: Write the failing test** `test_recompute_uses_risk_score_on_its_zero_to_one_scale`

Build `result = DeepAnalysisResult.model_construct(ticker="HPE", composite_score=0.558, grade="D", recommendation="SELL", fundamental_score=0.66, technical_score=0.56, risk_score=0.42)`. Build `enriched` with the class helper `_enriched_with_strategic_score(quant_fundamental=0.66)`, after making the helper's strategic score `0.64`. If the helper hard-codes `SwotAnalysis(strategic_score=0.9)`, add a `strategic_score` parameter that defaults to `0.9` so the existing tests are unchanged. Assert:

```text
expected = 0.35*0.66 + 0.25*0.56 + 0.25*0.42 + 0.15*<composite_strategic_score the helper yields>
assert updated.composite_score == pytest.approx(expected, abs=1e-6)
assert updated.grade == "D"
```

Read the helper's `composite_strategic_score` (a property of `StrategicAnalysis`) in the test rather than hard-coding it. The point of the test is that the risk term is `0.25*0.42`, not `0.25*0.916`.

- [ ] **Step 2: Run it and confirm it fails**

Run: `uv run pytest tests/unit/analysis/stages/test_synthesize.py -k zero_to_one -v`
Expected: FAIL. The composite comes out about 0.20 higher than expected.

- [ ] **Step 3: Fix `_apply_strategic_recompute`**

Pass `result.risk_score` straight through, falling back to `quant.risk_score`, then `0.5` (neutral on the 0–1 scale; replaces `2.5`). Delete the `risk_favorability` conversion and its "0-5 scale" comment. Replace the comment with one line: the scorer emits 0–1, higher is safer (`scoring/risk_scorer.py`).

- [ ] **Step 4: Correct the schema and the doc**

In `flow_state_models.py:35`, set `le=1.0` and `description="Risk favourability (0-1, higher = safer)"`. In `analysis/CLAUDE.md:181`, change the comment to `# 0.0-1.0, higher = safer`.

- [ ] **Step 5: Run the synthesize tests and the full unit suite**

Run: `uv run pytest tests/unit/analysis/stages/test_synthesize.py -v`, then `make test`
Expected: all pass. If `le=1.0` breaks a test that builds `risk_score` above 1, the test is using the old fiction. Change its value to one in 0–1; never loosen the bound. One known case is the hypothesis property test in `tests/unit/orchestrators/test_alternatives_matching_orchestrator.py:324`, which uses `max_value=10.0`. It feeds a dict, not the model, so it may not break; set it to `1.0` anyway, for honesty.

- [ ] **Step 6: Commit**

```bash
git add src/finwiz/analysis/stages/synthesize.py src/finwiz/flow_state_models.py src/finwiz/analysis/CLAUDE.md tests/unit/analysis/stages/test_synthesize.py tests/unit/orchestrators/test_alternatives_matching_orchestrator.py
git commit -m "fix(synthesize): read risk_score on its 0-1 scale in strategic recompute"
```

---

### Task 2: Equity fact pack carries the sector

**Files:**

- Modify: `src/finwiz/schemas/hybrid_analysis/fact_pack.py:40-47` (`EquityFacts`)
- Modify: `src/finwiz/analysis/fact_pack/composer.py:101-106` (`_equity_details`)
- Modify: `src/finwiz/cache/fact_pack_cache.py:1-11, 29` (docstring and `_SCHEMA_VERSION`)
- Test: `tests/unit/analysis/fact_pack/test_composer.py` (class `TestPackConstruction`); `tests/unit/orchestrators/test_alternatives_matching_orchestrator.py` (the `_extract_sector` test class near line 460); `tests/unit/cache/test_fact_pack_cache.py`

**Interfaces:**

- Consumes: `compose_fact_pack(ticker, company_name, sector, industry, asset_class)` (unchanged signature).
- Produces: `EquityFacts.sector: str | None = Field(default=None, max_length=100)`. `_extract_sector` in the orchestrator already reads `details["sector"]`; no change there.

- [ ] **Step 1: Write the failing tests**

In `TestPackConstruction`:

- `test_equity_sector_comes_from_info_when_caller_has_none`: mock `resolve` to return `{"quoteType": "EQUITY", "longBusinessSummary": "Pharma.", "sector": "Healthcare"}` and mock `filing_events`/`news_events` to return empty `FactPackFragment()`s, following the existing test. Call `compose_fact_pack("MRK", "Merck", None, None, "stock")`. Assert `pack.details.sector == "Healthcare"`.
- `test_equity_sector_from_caller_wins_over_info`: the same, but pass `sector="Health Care"`. Assert `pack.details.sector == "Health Care"`.

In the `_extract_sector` class:

- `test_should_read_sector_from_a_real_equity_fact_pack`: build `EquityFacts(business_summary="x", leadership="y", sector="Energy")` and wrap it as `SimpleNamespace(fact_pack={"details": facts.model_dump()})`. Assert `_extract_sector(...) == "Energy"`. The existing `test_should_read_equity_sector_directly` feeds a hand-built dict with a key the real schema never had; this test pins the real shape.

In `test_fact_pack_cache.py`:

- `test_schema_version_is_5_4`: assert `fact_pack_cache._SCHEMA_VERSION == "5.4"`.

- [ ] **Step 2: Run them and confirm they fail**

Run: `uv run pytest tests/unit/analysis/fact_pack/test_composer.py tests/unit/orchestrators/test_alternatives_matching_orchestrator.py tests/unit/cache/test_fact_pack_cache.py -k "sector or schema_version" -v`
Expected: FAIL. `EquityFacts` has no `sector` (a ValidationError or AttributeError), and the version is still `"5.3"`.

- [ ] **Step 3: Add the field and fill it**

Add `sector: str | None = Field(default=None, max_length=100)` to `EquityFacts`. In `_equity_details`, pass `sector=(sector or info.get("sector") or None)` to `EquityFacts(...)`, stripped and cut to 100 characters with the same `_clamp_text` style the other fields use. Bump `_SCHEMA_VERSION` to `"5.4"`, and add one sentence to the module docstring: v5.4 adds `EquityFacts.sector`, and the bump forces stock packs to be fetched again so the sector appears.

- [ ] **Step 4: Run the tests and the fact-pack suites**

Run: `uv run pytest tests/unit/analysis/fact_pack tests/unit/cache tests/unit/reporting/test_fact_pack_rendering.py tests/unit/orchestrators/test_alternatives_matching_orchestrator.py -v`
Expected: all pass. `render.py` does not need to show the sector; leave rendering unchanged.

- [ ] **Step 5: Commit**

```bash
git add src/finwiz/schemas/hybrid_analysis/fact_pack.py src/finwiz/analysis/fact_pack/composer.py src/finwiz/cache/fact_pack_cache.py tests/unit/analysis/fact_pack/test_composer.py tests/unit/orchestrators/test_alternatives_matching_orchestrator.py tests/unit/cache/test_fact_pack_cache.py
git commit -m "fix(fact_pack): carry equity sector so alternatives can sector-match stocks"
```

---

### Task 3: Delete the premature Phase 3 alternatives pass

**Files:**

- Modify: `src/finwiz/orchestrators/deep_analysis_orchestrator.py:302-306, 606-641, 643-670` (`_update_portfolio_review_with_enriched_data`)
- Test: `tests/unit/orchestrators/test_orchestrator_state_integration.py:154-155`

**Interfaces:**

- Consumes: nothing new.
- Produces: `_update_portfolio_review_with_enriched_data(self, deep_results: dict[str, DeepAnalysisResult]) -> None`, with the `alternatives_data` parameter removed. `analyze_and_update_portfolio()` no longer writes `state.portfolio_alternatives`, `state.alternatives_success` or `state.alternatives_count`; only `AlternativesMatchingOrchestrator.match_alternatives_after_discovery` writes them.

- [ ] **Step 1: Write the failing test** `test_deep_analysis_does_not_match_alternatives`

In `test_orchestrator_state_integration.py`, next to the test at line 154: set up the same `orch` and mocked `run_deep_analysis_concurrent`, and leave `_update_portfolio_review_with_enriched_data` unmocked or mocked as now. Spy on `AlternativesMatchingOrchestrator.match_alternatives_for_holdings` with `mocker.patch("finwiz.orchestrators.alternatives_matching_orchestrator.AlternativesMatchingOrchestrator.match_alternatives_for_holdings")`. Run `await orch.analyze_and_update_portfolio()`. Assert the spy was not called and `state.portfolio_alternatives` is unchanged from its default.

- [ ] **Step 2: Run it and confirm it fails**

Run: `uv run pytest tests/unit/orchestrators/test_orchestrator_state_integration.py -k does_not_match_alternatives -v`
Expected: FAIL. The spy was called once.

- [ ] **Step 3: Delete `_match_alternatives` and its call, and drop the parameter**

Remove the "Step 2: Match alternatives" block, the `_match_alternatives` method, and the `alternatives_data` parameter along with the lines that write `holding["alternatives"]` in `_update_portfolio_review_with_enriched_data`. Renumber the remaining "Step" comment. Remove the existing test's `mocker.patch.object(orch, "_match_alternatives", ...)` line. `portfolio_review/merge.py:57` already reads alternatives from `state.portfolio_alternatives` after Phase 4.5, so the report keeps showing them.

- [ ] **Step 4: Sweep for leftovers and run the suites**

Run: `git grep -n "_match_alternatives\b" -- src tests scripts` (expect no hits), then `uv run pytest tests/unit/orchestrators -v`, then `uvx vulture src/finwiz --min-confidence 80`.
Expected: no hits, tests pass, and vulture reports nothing new.

- [ ] **Step 5: Commit**

```bash
git add src/finwiz/orchestrators/deep_analysis_orchestrator.py tests/unit/orchestrators/test_orchestrator_state_integration.py
git commit -m "fix(deep_analysis): drop Phase 3 alternatives pass that read last run's discovery"
```

---

### Task 4: One underperformer rule, one switch check, honest log lines

**Files:**

- Modify: `src/finwiz/orchestrators/alternatives_matching_orchestrator.py:110-127, 168-171`
- Modify: `src/finwiz/tools/alternative_finder_tool.py:155, 165`
- Test: `tests/unit/orchestrators/test_alternatives_matching_orchestrator.py`

**Interfaces:**

- Consumes: `AlternativeFinder(output_dir: Path = Path("output"))`, `AlternativeFinder.find_alternatives(holding, max_alternatives) -> list[Alternative]`, which returns `[]` for grade B and above. That is the single rule.
- Produces: `match_alternatives_for_holdings(holdings, discovery_data) -> dict[str, list[dict]]`, with the same signature. It sends every holding that has a ticker to the finder and no longer reads `PORTFOLIO_ENABLE_ALTERNATIVES`; `match_alternatives_after_discovery` keeps that check.

- [ ] **Step 1: Write the failing test** `test_c_plus_holding_gets_same_sector_alternative`

Write `tmp_path / "discovery" / "consolidated_discovery.json"` containing `{"opportunities": [{"ticker": "PSX", "asset_class": "stock", "grade": "B", "composite_score": 0.75, "sector": "energy ", "name": "Phillips 66"}]}`. Note the case and the trailing space; they cover Review Focus item 5. Patch `AlternativeFinder` so the orchestrator builds it with `output_dir=tmp_path`: `mocker.patch("finwiz.tools.alternative_finder_tool.AlternativeFinder.__init__.__defaults__", (tmp_path,))`, or wrap the class with a `functools.partial` patch, whichever the repo's tests already use. Call `orchestrator.match_alternatives_for_holdings([{"ticker": "SLB", "grade": "C+", "composite_score": 0.71, "risk_score": 0.5, "asset_class": "stock", "sector": "Energy", "name": "SLB"}], {})`. Assert `[a["ticker"] for a in result["SLB"]] == ["PSX"]`.

Also add `"C+"` and `"B+"` to the hypothesis `sampled_from` list in `test_property_alternative_matching_conditional`, and add `"B+"` to its "no alternatives" grade list.

- [ ] **Step 2: Run it and confirm it fails**

Run: `uv run pytest tests/unit/orchestrators/test_alternatives_matching_orchestrator.py -k "c_plus or property_alternative_matching" -v`
Expected: the new test FAILs with `KeyError: 'SLB'`, because the C+ holding is skipped before it reaches the finder.

- [ ] **Step 3: Remove the duplicate rule and the duplicate switch**

In `match_alternatives_for_holdings`, delete the env-var block (lines 110-113), the `needs_alternatives` pre-check (lines 122-127), and the per-holding `if grade not in ["C", "D", "F"]` skip (lines 168-171). The finder logs and returns `[]` for B and above. Keep the empty-holdings guard and the `risk_score`/`composite_score` checks. In `alternative_finder_tool.py:155` and `:165`, change the messages to `No sector alternatives found for {ticker}` and `No lower-cost alternatives found for {ticker}`.

- [ ] **Step 4: Fix tests that relied on the removed checks and run the suite**

`test_should_return_empty_dict_when_disabled` (line 70) calls `match_alternatives_for_holdings` with the switch off. Point it at `match_alternatives_after_discovery` instead, which still owns the switch, and keep its assertion. `test_should_skip_high_grade_holdings` (line 141) must still pass through the finder's own B-and-above rule; adjust only its mocks if it mocked the finder out.
Run: `uv run pytest tests/unit/orchestrators/test_alternatives_matching_orchestrator.py tests/unit/tools/test_alternative_finder_tool.py tests/unit/integration/test_discovery_writer_reader_contract.py -v`
Expected: all pass.

- [ ] **Step 5: Commit**

```bash
git add src/finwiz/orchestrators/alternatives_matching_orchestrator.py src/finwiz/tools/alternative_finder_tool.py tests/unit/orchestrators/test_alternatives_matching_orchestrator.py
git commit -m "fix(alternatives): single underperformer rule in AlternativeFinder; drop duplicate switch"
```

---

### Task 5: Docs, full checks, live verification

**Files:**

- Modify: `CHANGELOG.md` (top, under the unreleased section)
- Modify: `src/finwiz/orchestrators/CLAUDE.md`, only if it describes the Phase 3 alternatives pass. Check with `git grep -n "alternativ" -- "*.md"`.

- [ ] **Step 1: Write the CHANGELOG entry**

Under "Fixed", add one bullet per task, Tasks 1–4. The Task 1 bullet says that final grades shift for every holding with a strategy score: risky holdings were inflated (HPE D→C) and very safe ones deflated, and the shift is the correction, not a regression. The Task 2 bullet says the fact-pack cache bumped to 5.4, so the first run after the upgrade re-fetches stock fact packs.

- [ ] **Step 2: Run all quality gates**

Run: `make check`, then `uvx vulture src/finwiz --min-confidence 80`
Expected: both clean.

- [ ] **Step 3: Live check with the cheap pipeline (about $0.04)**

Run `uv run kickoff` with three one-line CSVs through `PORTFOLIO_*_CSV`: a stock CSV holding `SLB`, plus the usual ETF and crypto lines. Then read the gate with `uv run python scripts/run_gate.py output/run_summary.json`.
Expected: the log shows `Finding alternatives` for SLB once, not twice, and no `No sector known for SLB` line. Whether SLB gets an alternative depends on what this run's discovery universe produces. If `consolidated_discovery.json` holds an Energy stock graded above SLB's grade, `alternatives` must be greater than 0. If it holds none, record that and leave the gate's verdict alone; that is the data, not a bug.

- [ ] **Step 4: Ask before the full run**

A full `uv run kickoff` costs about $7.60 and 26 minutes. Ask the user before running it. If approved, expect `alternatives` greater than 0 for the 29 underperformers whenever discovery holds a same-sector, better-graded stock (the 2026-11-21 universe had PSX/MPC/VLO for Energy and TMO for Healthcare).

- [ ] **Step 5: Commit, push, open the PR**

```bash
git add CHANGELOG.md
git commit -m "docs(changelog): alternatives and risk-scale fixes"
git push -u origin fix/alternatives-and-risk-scale
gh pr create --title "fix: correct strategic risk scale; make alternatives match stocks" --body-file <scratchpad file>
```

The PR body lists the findings table above and the Step 3 log evidence, and ends with the attribution line from the session.
