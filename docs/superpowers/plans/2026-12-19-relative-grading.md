# Relative Grading Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stop penalising low beta, grade holdings by rank within their asset class, and make SELL rare and reasoned, with one rule for every reader.

**Architecture:** A pure function in `scoring/relative_grading.py` turns the run's absolute composites into relative letters and decisions. `DeepAnalysisOrchestrator.analyze_and_update_portfolio` applies it once, after all holdings are analysed and before the portfolio review is updated, then rewrites each per-holding JSON/HTML. Readers switch to `REVIEW_GRADES` (D, F) and alternatives compare absolute `composite_score`.

**Tech Stack:** Python 3.13, Pydantic v2, pytest + pytest-mock, Jinja2.

**Spec:** `docs/superpowers/specs/2026-12-19-relative-grading-design.md`

## Global Constraints

- `uv run` for every Python, pytest and hook command; commit with `uv run git commit` (pre-commit lives in the venv).
- unittest.mock is banned; pytest-mock only. Unit tests never reach the network.
- Work on a new branch `feat/relative-grading` off `origin/main`.
- Every behaviour change ships with its regression test, docs and a CHANGELOG `[Unreleased]` line.
- Letter buckets by share from the top: A+ < 0.05, A < 0.15, B+ < 0.30, B < 0.50, C+ < 0.70, C < 0.85, D < 0.95, F otherwise.
- Minimum ranked group: 10 graded holdings per asset class; below that, `grade_basis = "absolute"`.
- SELL (ranked): share >= 0.90 and (composite < 0.50 or AI SELL). BUY (ranked): share < 0.15 and composite >= 0.75. Else HOLD.
- SELL (absolute group): composite < 0.50. BUY (absolute group): composite >= 0.85. Else HOLD.
- Reason copy, exact: `"score absolu < 0,50"`, `"analyse IA : vendre"`, joined by `" ; "` when both.
- `REVIEW_GRADES = frozenset({"D", "F"})`. `sell_threshold = 0.50`.
- Pending holdings (`grade == "N/A"`) are not ranked and keep their placeholder.
- Personal outputs (`output/`, `data/`) stay local; the replay step reads them but commits nothing from them.

## Review Focus

- Ties: equal composites must get the same letter (average rank). Test in Task 2.
- A class of exactly 10 holdings is ranked; 9 is absolute. Test in Task 2.
- A holding whose AI says SELL but sits mid-class stays HOLD. Test in Task 2.
- A pending holding mixed into a ranked class does not shift others' ranks. Test in Task 2.
- Per-holding JSON written after reranking carries the relative grade, not the absolute one. Test in Task 3.

---

### Task 1: Low beta is no longer penalised

**Files:**

- Modify: `src/finwiz/scoring/risk_scorer.py:104`
- Test: `tests/unit/scoring/test_risk_scorer.py`, `tests/unit/scoring/test_deep_analysis_scorer.py`
- Docs: `docs/explanations/deep_analysis.md` (beta paragraph near line 117), `CHANGELOG.md`

**Interfaces:** none new.

- [ ] **Step 1: Write the failing test** in `test_risk_scorer.py`

```python
def test_low_beta_scores_like_market_beta(scorer):
    _, low = scorer.calculate_risk_score({"volatility": 0.15, "max_drawdown": -0.10, "beta": 0.46})
    _, one = scorer.calculate_risk_score({"volatility": 0.15, "max_drawdown": -0.10, "beta": 1.0})
    assert low["beta_score"] == approx(one["beta_score"]) == approx(1.0)
    assert low["beta_deviation"] == approx(0.0)
```

- [ ] **Step 2:** `uv run pytest tests/unit/scoring/test_risk_scorer.py -k low_beta -v` — FAIL (beta_score 0.6).
- [ ] **Step 3:** `beta_deviation = max(beta - 1.0, 0.0)` with a one-line why comment (low beta is defensive, not risk).
- [ ] **Step 4:** run `tests/unit/scoring/` — fix any existing assertion that encoded the symmetric penalty (e.g. `test_beta_scoring_ranges` low-beta cases) to the new expectation; high-beta assertions must stay unchanged.
- [ ] **Step 5:** docs line "beta below 1 scores as beta 1"; CHANGELOG `### Changed`: "Stop penalising beta below 1 in the risk score: defensive stocks and bond ETFs score higher."
- [ ] **Step 6: Commit** `fix(scoring): stop penalising low beta in the risk score`

### Task 2: Pure relative grading function

**Files:**

- Create: `src/finwiz/scoring/relative_grading.py`
- Modify: `src/finwiz/scoring/grading_system.py` (`REVIEW_GRADES`, add `letter_to_grade_info`), `src/finwiz/scoring/thresholds.py:47` (`sell_threshold = 0.50`)
- Test: `tests/unit/scoring/test_relative_grading.py`, `tests/unit/scoring/test_scoring_thresholds.py`

**Interfaces — Produces:**

```python
@dataclass(frozen=True)
class GradeInput:
    ticker: str
    asset_class: str
    composite_score: float
    absolute_grade: str          # "N/A" means pending
    ai_recommendation: str | None

@dataclass(frozen=True)
class GradeOutcome:
    grade: str
    recommendation: Literal["BUY", "HOLD", "SELL"]
    basis: Literal["relative", "absolute"]
    reason: str | None           # set only for SELL

MIN_RANKED_GROUP = 10
def grade_portfolio(items: list[GradeInput]) -> dict[str, GradeOutcome]   # pending tickers absent
def letter_to_grade_info(grade: str) -> GradeInfo                          # grading_system.py
```

Share from the top for one item: `(average 1-based rank among equal scores - 1) / n`, n = graded items in the class.

- [ ] **Step 1: Write failing tests** (one helper `_items(scores, asset_class="stock", ai=None)` building `GradeInput`s with tickers `T0..Tn`):
  - `test_twenty_ranked_holdings_spread_over_letters`: scores `0.80 - 0.01*i` for 20 items → T0 `A+`, T1-T2 `A`, T19 `F`, all `basis == "relative"`.
  - `test_nine_holdings_keep_absolute_letters`: 9 items → every `grade == absolute_grade`, `basis == "absolute"`.
  - `test_ten_holdings_are_ranked`: 10 items → `basis == "relative"`.
  - `test_ties_share_a_letter`: two equal top scores → same grade.
  - `test_sell_needs_bottom_decile_and_a_reason`: 20 items, last score 0.45 → `SELL`, reason `"score absolu < 0,50"`; same with last 0.60 and `ai_recommendation="SELL"` → reason `"analyse IA : vendre"`; last 0.60, no AI SELL → `HOLD`.
  - `test_ai_sell_mid_class_stays_hold`: item at share 0.5 with AI SELL → `HOLD`.
  - `test_buy_needs_top_and_absolute_strength`: top item 0.80 → `BUY`; top item 0.70 → `HOLD`.
  - `test_pending_is_not_ranked`: add `absolute_grade="N/A"` item → absent from result, others' letters unchanged.
  - `test_absolute_group_sells_below_half`: 5 crypto, one at 0.45 → `SELL` reason `"score absolu < 0,50"`.
  - `test_letter_to_grade_info_matches_score_table`: `letter_to_grade_info("B").description == score_to_grade(0.75).description`.
  - in `test_scoring_thresholds.py`: `DEFAULT_THRESHOLDS.sell_threshold == 0.50`; `REVIEW_GRADES == {"D", "F"}`.
- [ ] **Step 2:** `uv run pytest tests/unit/scoring/test_relative_grading.py -v` — FAIL (module missing).
- [ ] **Step 3:** implement per Global Constraints; `letter_to_grade_info` maps a letter to its table floor and calls `score_to_grade` (no second table).
- [ ] **Step 4:** `uv run pytest tests/unit/scoring -v` — PASS; fix tests that asserted the old 0.65 SELL cut or `C` in `REVIEW_GRADES`.
- [ ] **Step 5: $0 replay against the last run** (no commit of data):

```bash
uv run python - <<'EOF'
import glob, json, collections
from finwiz.scoring.relative_grading import GradeInput, grade_portfolio
items = []
for f in glob.glob("output/*/*_enriched.json"):
    d = json.load(open(f)); q = d.get("qualitative") or {}
    ai = ((q.get("investment_synthesis") or {}).get("final_recommendation"))
    items.append(GradeInput(d["ticker"], d["asset_class"], d["final_score"], d["final_grade"], ai))
out = grade_portfolio(items)
print(collections.Counter(o.grade for o in out.values()))
print(collections.Counter(o.recommendation for o in out.values()))
print([(t, o.reason) for t, o in out.items() if o.recommendation == "SELL"])
EOF
```

Expected: SELL count in single digits, each with a reason; crypto `basis == "absolute"`. Paste the three lines into the PR description.

- [ ] **Step 6: Commit** `feat(scoring): rank grades within asset class and make SELL reasoned`

### Task 3: Apply once in the orchestrator, carry the fields, rewrite per-holding outputs

**Files:**

- Modify: `src/finwiz/flow_state_models.py` (`DeepAnalysisResult`), `src/finwiz/schemas/hybrid_analysis/enriched.py` (`EnrichedAnalysis`)
- Modify: `src/finwiz/orchestrators/deep_analysis_orchestrator.py` (`analyze_and_update_portfolio`, new `_apply_relative_grades`)
- Test: `tests/unit/orchestrators/test_deep_analysis_orchestrator.py`

**Interfaces:**

- Consumes: `grade_portfolio`, `GradeInput`, `GradeOutcome` (Task 2).
- Produces on both models: `grade_basis: Literal["relative", "absolute"] = "absolute"`, `absolute_grade: str | None = None`, `decision_reason: str | None = None`.
- `DeepAnalysisOrchestrator._apply_relative_grades(self, deep_results: dict[str, DeepAnalysisResult]) -> dict[str, DeepAnalysisResult]`: AI recommendation read from `self._enriched_analyses[t].qualitative.investment_synthesis.final_recommendation` (None if absent); updates `grade`, `recommendation`, the three new fields; updates the matching `EnrichedAnalysis` (`final_grade`, `final_recommendation`, same three fields) and calls `_store_enriched_analysis` for each.

- [ ] **Step 1: Write failing tests**
  - `test_relative_grades_applied_before_portfolio_review`: 12 synthetic stock results (scores spread), call `analyze_and_update_portfolio` with `run_deep_analysis_concurrent` patched via `mocker` to return them; assert `state.portfolio_review` holdings carry the relative letters and `state.deep_analysis_results[t].grade_basis == "relative"`.
  - `test_enriched_json_rewritten_with_relative_grade` (tmp_path, `monkeypatch.chdir`): after the call, `output/stock/<t>_enriched.json` has `final_grade` equal to the relative letter and `absolute_grade` equal to the old one.
  - `test_pending_result_untouched`: a `grade="N/A"` synthetic pending keeps `N/A` and `grade_basis == "absolute"`.
- [ ] **Step 2:** run — FAIL.
- [ ] **Step 3:** add the fields; call `deep_results = self._apply_relative_grades(deep_results)` right after `deep_results` is obtained and before coverage accounting/`_update_portfolio_review_with_enriched_data`; assign back to `self.state.deep_analysis_results`.
- [ ] **Step 4:** run the test file and `tests/unit/orchestrators tests/unit/schemas` — PASS.
- [ ] **Step 5: Commit** `feat(analysis): apply relative grades once after deep analysis`

### Task 4: One review rule and score-based alternatives

**Files:**

- Modify: `src/finwiz/tools/alternative_finder_tool.py:121` (underperformer test) and `_find_sector_alternatives` (compare and sort by `composite_score`)
- Modify: `src/finwiz/reporting/python_report_generator.py:172` (use `REVIEW_GRADES`)
- Modify: `src/finwiz/orchestrators/portfolio_review/merge.py:96-98` (`letter_to_grade_info(deep_result.grade)` instead of `score_to_grade(composite)`)
- Test: the existing test files of each module (`rg -l "alternative_finder|_find_sector_alternatives" tests`, `test_python_report_generator*`, merge tests)

**Interfaces:** Consumes `REVIEW_GRADES`, `letter_to_grade_info` (Task 2).

- [ ] **Step 1: Write failing tests**
  - `test_c_plus_holding_gets_no_alternatives`: `HoldingProfile(grade="C+")` → `find_alternatives` returns `[]`.
  - `test_sector_alternative_compares_scores`: holding `grade="D"`, `composite_score=0.62`; candidate same sector `grade="C"`, `composite_score=0.60` → excluded; candidate `composite_score=0.70` → included, sorted by score.
  - `test_underperformer_count_uses_review_grades`: holdings C, D, F → count 2.
  - `test_merge_describes_relative_letter`: deep result `grade="B"`, `composite_score=0.60` → `grade_description == letter_to_grade_info("B").description`.
- [ ] **Step 2:** run — FAIL.
- [ ] **Step 3:** implement; the finder returns `[]` when `holding.grade not in REVIEW_GRADES`.
- [ ] **Step 4:** run the touched test files — PASS.
- [ ] **Step 5: Commit** `fix(alternatives): one review rule and score-based sector matching`

### Task 5: Show basis and reason in the report

**Files:**

- Modify: `src/finwiz/templates/enriched_analysis_report.html:736-738`, `src/finwiz/reporting/enriched_analysis_report_generator.py` (pass the new fields), `src/finwiz/orchestrators/reporting/data_loading.py:157` (`recommended_action` appends `" — " + decision_reason` when set)
- Test: `tests/unit/reporting/test_enriched_analysis_report*.py`, data-loading test
- Docs: `docs/tutorials/portfolio_analysis.md` (how to read a grade), `src/finwiz/scoring/CLAUDE.md` (Grading Thresholds block: absolute scale + relative rule), `CHANGELOG.md`

**Interfaces:** Consumes the three fields from Task 3.

Copy: basis label `"rang dans la classe d'actifs"` (relative) / `"échelle absolue"` (absolute); reason line `"Raison : {decision_reason}"`.

- [ ] **Step 1: Write failing tests**: rendered HTML for a relative SELL contains `"rang dans la classe d'actifs"` and `"Raison : score absolu &lt; 0,50"` (escaped); absolute basis renders `"échelle absolue"`; `recommended_action` contains the reason.
- [ ] **Step 2:** run — FAIL.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** `make test`, then `make lint check-unittest-mock check-file-size docs-validate check-stage-contract lint-complexity deadcode` — all pass.
- [ ] **Step 5:** CHANGELOG `### Changed`: "Grade holdings by rank within their asset class (10+ holdings; smaller classes keep the absolute scale). SELL now needs the bottom decile plus an absolute score below 0.50 or an AI sell, and shows its reason. Review set narrowed to D and F; alternatives compare scores."
- [ ] **Step 6: Commit** `feat(reporting): show grade basis and sell reason`

### Task 6: Ship

- [ ] Push `feat/relative-grading`, open the PR (replay counts from Task 2 Step 5 in the body), wait for CI, merge with `gh pr merge --merge`.
- [ ] User-gated: one paid `uv run kickoff`; compare grade and SELL counts with the replay.
