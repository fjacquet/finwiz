# Scoring Module

Python-based deterministic scoring for financial analysis. All scoring is pure Python — NOT AI (AI Minimalism).

## Notes

Composite score: 40% fundamental, 30% technical, 30% risk (`deep_analysis_scorer.py`).
The discovery analyzers always route through `NewcomerDiscoveryPipeline`; there is no mocked or legacy fallback.

## Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `deep_analysis_scorer.py` | `DeepAnalysisScorer` | Composite scoring engine |
| `grading_system.py` | `score_to_grade()` | Convert score (0-1) to letter grade (A+ to F) |
| `grading_system.py` | `GradeInfo` | Grade with label, description, action |
| `portfolio_deep_analyzer.py` | `analyze_portfolio_with_python()` | Score entire portfolio |
| `asset_analyzers/factory.py` | `AnalyzerFactory` | Get analyzer by asset class |

## Grading Thresholds

Absolute scale (`score_to_grade`; discovery candidates and asset classes under 10 holdings):

```
A+ >= 0.95 | A >= 0.85 | B+ >= 0.80 | B >= 0.75
C+ >= 0.70 | C >= 0.65 | D >= 0.50  | F < 0.50
```

Holdings are re-graded by `relative_grading.grade_portfolio`, applied once in
`DeepAnalysisOrchestrator` before the portfolio review: rank within the asset class
(A+ top 5 %, A 10 %, B+ 15 %, B 20 %, C+ 20 %, C 15 %, D 10 %, F 5 %). SELL = bottom
10 % and (score < 0.50 or AI SELL), with `decision_reason`. `REVIEW_GRADES` = D, F.
Never compare a holding letter with a candidate letter: compare `composite_score`.
