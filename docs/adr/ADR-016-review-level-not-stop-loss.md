# ADR-016: Review Level Instead of a Stop-Loss, Scenario Instead of a Target

- **Status:** Accepted
- **Date:** 2026-12-23
- **Deciders:** FinWiz Core Team
- **Supersedes:** ADR-011 (Tactical Price Targets and Sell-Level Floors)

## Context

ADR-011 gave each holding two prices and told users to "plug [them] straight into
broker stop-loss / take-profit orders". The sell level was the *higher* of the
nearest support and price − 2 × ATR, so the tighter of the two always won. The
nearest support is often a hair below the price.

Measured on 23 December 2026: ten public tickers (seven stocks, two funds, one
crypto), five years of closes, one window every ten trading days.

| Level | Median distance | Hit within 20 days | Hit within 63 days | Price above the level six months later, when hit |
|---|---|---|---|---|
| ADR-011 rule | 0.8 % | 70 % | – | – |
| 2 × average move | 1.9 % | 57 % | 71 % | 72 % |
| 4 × | 3.8 % | 35 % | 53 % | 73 % |
| 6 × | 5.7 % | 21 % | 39 % | 75 % |
| 8 × | 7.6 % | 13 % | 30 % | 74 % |

Selling at the level would have been the worse choice about three times in four,
at every distance. The sample is small, covers a rising market and uses tickers
that still exist, so it cannot prove the opposite rule either. It is enough to
rule out presenting the number as an order.

The upside number is the higher of the next resistance and last year's trend
carried forward, capped. It is a scenario, not a valuation.

## Decision

- The lower number is a **review level**: the lower of the nearest support and
  price − 6 × the average daily move, never further than the upside cap (25 %,
  or 40 % for crypto). Crossing it means "read the holding's page again".
- The upper number is an **upside scenario** and says so.
- Neither is an order. No page or document suggests a broker order from them.
- Field names (`sell_target_primary`, `stop_loss_level`, `buy_target_primary`)
  stay, to keep saved files readable. Their meaning is the one given here.
- The other parts of ADR-011 stand: deterministic Python, no added data source,
  60-day minimum history, the seven-day freshness check, the confidence bands.

## Consequences

- The level is crossed about once in five months-long windows instead of most of
  the time, so a crossing carries some information.
- A sell rule needs its own evidence: dated decisions compared with holding and
  with an index. That work is not part of this decision.

## References

- `src/finwiz/quantitative/tactical_pricing.py`
- `tests/unit/quantitative/test_tactical_pricing.py`
