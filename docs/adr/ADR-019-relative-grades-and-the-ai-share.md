# ADR-019: Grades Rank Within a Class, and the AI Holds 15 %

- **Status:** Accepted
- **Date:** 2026-12-23 (records decisions in force since 2026-12-19 and earlier)
- **Deciders:** FinWiz Core Team

## Context

Two rules that shape every grade had no ADR: ranking holdings against each other (only
a design note), and the share of the AI's rating in the score (only a comment).

## Decision

**The score.** 40 % fundamentals, 30 % technicals, 30 % risk. A stock with strong
fundamentals (score of at least 0.80, high ROE, low debt, good margins) uses 50, 25
and 25. When the strategic research exists, a fixed split replaces both: 35, 25, 25,
and 15 % for the rating the AI gives its own SWOT and Porter analysis. That
recomputation starts from the three component scores, so the sentiment and macro
adjustments added to the first score are not carried over. A crypto without any
fundamental figure keeps its first score. Python combines them in every case.

**The letter.** With at least ten holdings of a class, the letter is the holding's rank
in that class for this run: A+ for the top 5 %, F for the bottom 5 %. Below ten, the
absolute scale applies. The page says which one was used.

**The decision.** SELL needs the bottom decile *and* a score under 0.50 or an AI sell.
BUY needs the top 15 % *and* a score of at least 0.75. Below ten holdings: SELL under
0.50, BUY from 0.85.

## Consequences and limits

- A letter compares a holding with your other holdings, not with the market. Adding or
  removing one can change another's letter with nothing new about either.
- Letters are not comparable between classes, nor between a ranked class and one on the
  absolute scale. The composite score is.
- 15 % can move the score by at most 0.15, so it can change a letter. The AI's text is
  not repeatable, so neither is that part.
- **The weights and thresholds are judgement.** They have never been tested against
  later returns. A grade orders your reading; it does not predict a return.

## What would change this

Dated grades compared with the returns that followed, out of sample, against an index.
If the grades do not order those returns, the weights have to go.

## References

- `src/finwiz/scoring/relative_grading.py`, `src/finwiz/scoring/thresholds.py`
- `docs/superpowers/specs/2026-12-19-relative-grading-design.md`
