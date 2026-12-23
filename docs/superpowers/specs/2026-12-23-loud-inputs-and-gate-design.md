# Loud inputs and an honest gate: design

Date: 2026-12-23. Status: awaiting approval. Step 1 of the 2026-12-23 audit plan.

## Intent

A run must never look healthy on an incomplete portfolio, a mislabelled price or
a report that was not written. Today each of these can end with exit 0.

## What happens today

- `load_all_holdings` skips a missing CSV without a log line. `_read_csv_holdings`
  catches every error and returns the rows read so far.
- `_parse_quantity` turns `1'000` or `1,5` into `None`. The line then counts as a
  watched value and leaves the valuation check.
- `check_portfolio` catches every error, so the flow carries on through
  discovery and reporting without a portfolio.
- Both Yahoo fallbacks in `_get_stock_etf_price` label the price `USD`.
- `report()` records a crash in `report_generation_success`; no gate check reads it.

## Goals

1. **CSV files.** A configured file that is missing or unreadable raises an error
   naming the file. Owning no crypto is expressed by a file with only its header.
2. **Quantities.** Blank stays a watched value. Anything else that is not a finite
   number raises one error listing every bad line (file, line number, ticker).
   Inactive rows are not checked.
3. **Stop early.** If phase 2 fails, the flow raises before any paid AI call.
   The process exits 2: nobody judged this run.
4. **Currency.** The direct fallback uses Yahoo's `currency`, the history fallback
   uses `history_metadata["currency"]`. An absent or `N/A` currency means no price,
   on the primary route too. The valuation check then reports the gap.
5. **Gate.** A ninth check, `report`, severity FAIL: passes only when this run
   wrote its report. Exit 1 otherwise.

## Non-goals

- Guessing number formats. `1,000` can mean one or one thousand, so it is refused
  and the message says to write `1000` or `1.5`.
- Deleting the previous HTML after a crash. The gate says not to trust it.
- New settings or switches. Missing company figures are step 2.

## Approaches

- **A. Raise at the reader, stop in the flow (chosen in the plan).** Small, and no
  money is spent on a wrong portfolio. One typo stops the whole run.
- **B. Carry on and let the gate fail.** You still get a report, but you pay for it
  and it can be read before the exit code is.
- **C. Accept Swiss and French formats.** Friendlier, but ambiguous on commas.

## Behaviour changes to expect

- A missing CSV used to be tolerated; it now stops the run.
- `make gate` on a `run_summary.json` written before this change reports
  `report: not measured` and FAILs, like every other unmeasured input.
- Checked on 2026-12-23: the three local CSV files exist, are UTF-8 and contain no
  unreadable quantity, so the next real run is not blocked by this.

## Tests

Each starts by failing, with no network:

- missing file, unreadable file (bad byte halfway), two bad quantities listed together;
- flow: failed phase 2 means deep analysis and discovery are never called;
- `NESN.SW` in CHF and `ULVR.L` in GBp through both fallbacks; no currency gives no price;
- gate: report crash gives FAIL and exit 1; old summary gives "not measured".

Four existing tests pin the old silent behaviour (missing file, read error,
garbage quantity, non-finite quantity). They change on purpose. The read-error
test also patches the wrong `open`, so it never tested a read error.

## Documentation, same PR

`CHANGELOG.md`, ADR-009 (a dated note: silent failures were possible, these are
closed), the CSV section of `docs/tutorials/portfolio_analysis.md`, and
`CLAUDE.md`. The link to `PLAN-ACTION-FINWIZ.md` is removed there; its order of
work is already written out below the link. Your two uncommitted deletions
(`PLAN-ACTION-FINWIZ.md`, `AUDIT-FINWIZ-2026-12-19.md`) are committed with it.

## Left to the builder

Error class names, exact wording, and how the flow test is wired.
