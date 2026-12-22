# Discovery Module

Individual discovery components for finding newcomer investment candidates.

## Entry Points

| File | Class | Purpose |
|------|-------|---------|
| `universe_provider.py` | `DynamicUniverseProvider` | Mine stock/ETF/crypto universe from ETF holdings |
| `ipo_screener.py` | `IPOScreener` | Find recent IPO candidates from SEC filings |
| `breakout_detector.py` | `BreakoutDetector` | Detect price/volume breakout patterns |
| `momentum_scanner.py` | `MomentumScanner` | Scan for momentum signals (RSI, volume, ROC) |
| `candidate_scorer.py` | `CandidateScorer` | Score and grade candidates (A+ to F) |
| `market_data.py` | `get_returns`, `get_sectors`, `factor_score_from_returns` | Batched prices/sectors (per-day file cache) + standalone factor score for the Portfolio-Aware Opportunity Cascade |

## Notes

`ScreeningRanking` comes from `crewai_custom_tools.tools.analytics.screening_ranking`, not `finwiz.tools`.
