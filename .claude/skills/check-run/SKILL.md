---
name: check-run
description: Use when a FinWiz run shows ERROR or WARN lines, a gate WARN or FAIL, a symbol without a grade (N/A, "Missing critical fields", "at least one company figure"), "possibly delisted; no price data found", or when the user asks to check the logs or why a line of the report has no grade.
---

# Check a FinWiz run

An empty field is not proof that the data does not exist. Say "Yahoo has no X" only after the probe has looked at X.

## Steps

1. **Wait for the end of the run**, then read `output/run_summary.json` and the gate block. An ERROR line does not mean the run failed.
2. **Group the ERROR lines by cause**, with the affected symbols. Lines for symbols absent from `data/*.csv` come from discovery: they are not the user's.
3. **For each ungraded symbol, read its row in `data/*.csv`** (columns `Name,Ticker,Currency,Active,Quantity`; crypto has no `Currency`). An empty last field means a watched value, not a position. Another row with the same fund or company is a duplicate.
4. **Probe it** (about 5 seconds per symbol):

   ```bash
   uv run python .claude/skills/check-run/probe_symbol.py SYMBOL
   ```

   Read quote, history, ratios, accounts and fees separately. The `listing` lines come from a text search: keep only those whose name is the same company or fund.
5. **Pick the fix from the table**, then report. Change the table or the code only once the user agrees.
6. **Prove a code fix on the report itself**, with a one-line portfolio in a separate git worktree, so the user's `output/` is not overwritten. Set the three `PORTFOLIO_*_CSV` variables: this also skips the n8n sync.

## What the probe shows, and the fix

| Probe result | Meaning | Fix |
|---|---|---|
| Another row already holds the same fund or company | Duplicate | Remove the row without a quantity |
| Quote but no history | Minor listing | Same fund or company on its main exchange, in the n8n `positions` table |
| Few days with trades | Quiet exchange, stale prices | Same, and say the holding itself is fine |
| No ratios, accounts present | Yahoo computed nothing | `YFinanceStatementsAdapter` should fill them: find out why it did not |
| No ratios, no accounts | No figures at Yahoo | Leave ungraded. Never invent a figure (ADR-014) |
| Short history (under 35 days) | Recent listing | Nothing: it resolves with time |
| Crypto symbol unknown | Yahoo adds a number to some symbols | The numbered symbol in the `listing` lines |

`data/*.csv` is rewritten from the n8n table at each run: a fix made there is lost.

## Report

Verdict first, then one line per cause: symbols, position or watched value, cause as the probe showed it, effect on the report, fix. State what was not checked.

The repository is public: no holding, quantity or log extract in a commit, PR, test or changelog. Use an invented symbol.
