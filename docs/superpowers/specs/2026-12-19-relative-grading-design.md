# Relative grading and a rare, reasoned SELL — design

Date: 2026-12-19. Status: approach C, review set and BUY rule decided by the user.

## Intent

The run of 2026-12-19 graded 76 holdings: 1 A, 4 B+, 7 B, 20 C+, 14 C, 28 D, 2 F.
About 30 came out SELL and 1 BUY, although the mean composite score is about
0.70 (C+). A practitioner would read this as a miscalibrated tool, not a bad
portfolio: S&P 500 analyst ratings run near 55-60 % Buy, 35-40 % Hold, 5 % Sell.

Three causes, measured on that run:

- `sell_threshold = 0.65` and `buy_threshold = 0.85` (`scoring/thresholds.py`)
  are asymmetric, and composite scores cluster between 0.55 and 0.80.
- Absolute letters compare a diversified ETF with a single stock on raw
  volatility: VUSA.L (S&P 500 ETF) gets A, MSFT B, NVDA C.
- `risk_scorer.py` scores `abs(beta - 1.0)`, so NESN.SW (beta 0.46) is scored
  riskier than a beta-1 stock. The low-beta literature (Black 1972,
  Frazzini-Pedersen 2014) points the other way.

The AI strategic recompute is not a cause: it moves composites by -0.01 on
average.

## Goals

1. A beta below 1 is no longer penalised.
2. The letter a holding shows is its rank within its asset class in this run.
3. SELL is rare and always carries the criterion that triggered it.
4. One rule feeds every reader: per-holding JSON/HTML, portfolio review,
   decision summary, gap profile, alternatives, run gate.

## Non-goals

- A reference universe (index constituents) for ranking. That was option B;
  the user chose C.
- Historical validation of the new thresholds against a benchmark. That is the
  next step (PLAN-ACTION-FINWIZ order, item 3), not this change.
- Changing discovery scoring or the composite weights.

## Anti-goals

- A healthy portfolio producing SELL by construction (pure rank would).
- Per-holding pages disagreeing with the summary of the same run.
- Comparing a relative holding letter with an absolute candidate letter.

## Approaches considered

- A. Rank within own holdings only. Cheap, but a bottom decile always exists,
  and 5 cryptos give one holding per bucket.
- B. Rank against a reference universe scored the same way. Closest to
  practice, but fetches hundreds of tickers per run.
- **C. Chosen by the user.** Letters by rank within the run's asset class;
  SELL additionally needs absolute weakness or an AI SELL.

## Design

### Point 1 — beta

`risk_scorer.py`: `beta_deviation = max(beta - 1.0, 0.0)`. Low-beta stocks,
bond and defensive ETFs rise. Update `test_risk_scorer.py`,
`test_deep_analysis_scorer.py`, `docs/explanations/deep_analysis.md`.

### Point 2 — relative grading

A pure function, `scoring/relative_grading.py`, takes the run's results and
returns, per ticker: relative letter, decision, decision reason.

- **Group:** asset class. Pending holdings (`grade == "N/A"`) are excluded from
  the rank and stay in coverage, as CLAUDE.md requires.
- **Small groups:** fewer than 10 graded holdings in a class keep the absolute
  letter (`grade_basis = "absolute"`). Crypto (5) falls here today.
- **Letter by percentile rank of `composite_score`** (best first):
  A+ top 5 %, A next 10 %, B+ 15 %, B 20 %, C+ 20 %, C 15 %, D 10 %, F 5 %.
- **SELL:** bottom 10 % of the class **and** (`composite_score < 0.50` **or**
  AI synthesis concluded SELL). Reason recorded: `"score absolu < 0,50"` or
  `"analyse IA : vendre"`. Otherwise HOLD.
- **BUY:** top 15 % of the class **and** `composite_score >= 0.75`
  (approved by the user).
- `composite_score` stays absolute and untouched; the absolute letter is kept
  as `absolute_grade` for traceability.

### Placement

`DeepAnalysisOrchestrator.analyze_and_update_portfolio`, after `deep_results`
is complete and before `_update_portfolio_review_with_enriched_data`. Apply
the function, update each result and its `EnrichedAnalysis`
(`final_grade`, `final_recommendation`, new `absolute_grade`, `grade_basis`,
`decision_reason`), then call `_store_enriched_analysis` again so JSON and
HTML match the summary.

### Readers

- Display and decision (relative letter): portfolio review, decision summary,
  holdings section, `gap_profile._underperformer_slots`,
  `python_report_generator` underperformer count.
- Cross-universe comparison (absolute): `alternative_finder_tool`
  `_find_sector_alternatives` compares `composite_score`, not letters, against
  discovery candidates.
- `REVIEW_GRADES` (`scoring/grading_system.py`) narrows to D and F (user's
  choice): about 15 % of a ranked class is flagged for review, not 30 %.
- `thresholds.sell_threshold` moves to 0.50 so the Phase-3 preliminary
  recommendation (also used by `_qualify_fallbacks`, `ai_output.py` and the
  small-group fallback) no longer sells a C.

### Report

Each per-holding page and table shows the letter with its basis
("rang dans les actions", or "échelle absolue" for small groups) and, for a
SELL, its reason.

## Success criterion ($0)

Replay the 79 `*_enriched.json` of the 2026-12-19 run through the new
function (beta change excluded: it needs the raw inputs, which are present in
`risk_metrics`). Compare before and after: letter counts, SELL count,
underperformer count. Target: SELL in single digits, each with a reason; no
crypto holding graded by rank. Then one paid `uv run kickoff`.

## Left to the builder

Schema field names, the exact French labels, rounding of percentile ties
(average rank), test fixtures.
