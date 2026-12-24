# Portfolio news podcast and shared positions table: design

Date: 2026-12-24. Status: approved 2026-12-24.

## Intent

Every morning, one French press review of the investor's own positions, told as a
podcast and backed by an email with the sources. Its purpose is to understand what
is happening to the positions before thinking about changing any of them. It
explains; it does not recommend.

## Goals

1. **Podcast first.** Two voices tell the facts, the reasons, and the links between
   positions. Length follows the news.
2. **One list of positions.** An n8n Data Table feeds both the podcast and FinWiz.
3. **History stays small.** Rows older than 30 days are purged, in the new workflow
   and in the existing `daily-news`.

## Non-goals

- No buy, sell or "to review" verdict.
- The daily "gem" (a stock not held) comes later, from FinWiz discovery results.
- No change to FinWiz scoring, reports or run gate.

## Anti-goals

- Filler on a quiet day. "Nothing notable" is a valid edition.
- A failed collection presented as a quiet day.
- Quantities sent to a model, or the email sent to anyone but the investor.

## Approaches

| Approach | Trade-off |
| --- | --- |
| **Separate n8n workflow (chosen)** | Reuses the audio, email and history patterns of `daily-news`. Needs the positions in n8n. |
| FinWiz writes, n8n speaks and sends | Direct access to discovery, but FinWiz must run every morning before the email. |
| Everything in FinWiz | One tool, but audio, email, history and scheduling must be rebuilt. |

For the shared list, a Data Table was chosen over Airtable (nicer on a phone, but
quantities go to a third party) and Google Sheets (private access is heavier to set up).

## Part 1: the positions table

Table `positions`, columns `name`, `ticker`, `type` (`stock`, `etf`, `crypto`),
`currency`, `active`, `quantity`, `search`.

- `quantity` is text. Blank means watched, not owned, as in today's CSV files.
- `search` is the news query. Stocks: an unambiguous name (`Shell plc`, not `shell`). ETFs: the
  index or sector to follow (`semiconductor stocks`). ETFs may share one.
- The first import is a CSV file generated from the three current files. Searches are
  proposed from the names and corrected by the investor. The file stays local.

## Part 2: the podcast workflow

1. **Trigger** at 06:45, after `daily-news` (06:15).
2. **Positions.** Keep active rows with a quantity above zero, then drop the quantity column.
3. **Collect** the last 36 hours, without a model. Stocks: Yahoo Finance RSS by ticker
   and Google News RSS by search. ETFs: Google News RSS once per distinct search.
   A failing feed is recorded and does not stop the others.
4. **Prepare.** Remove duplicates, number each article, load 7 days of history.
5. **Write**, in one model call with a JSON schema and no agent. Each item has a title,
   the positions concerned, the facts, the reason, and article numbers. Code turns
   numbers into links, so a URL cannot be invented. Off-topic articles are dropped.
   Topics already published return only with a new fact.
6. **Email.** Code renders the HTML: items, links between positions, positions without
   news, and feeds that failed.
7. **Podcast.** Same two voices, text-to-speech and M4A encoding as `daily-news`. The
   script uses only the written digest.
8. **Save and purge.** Titles go to `portfolio_news_history`; older rows are deleted.

| Situation | Result |
| --- | --- |
| No notable news | Short email, no podcast |
| Audio fails, or the email with the audio is refused | Email without podcast |
| Some feeds fail | Normal edition that names the positions not covered |
| All feeds or the model fail | No edition; the existing error workflow is triggered |

## Models

Prices per million tokens, read from OpenRouter on 2026-12-24.

| Role | Model | Input | Output |
| --- | --- | --- | --- |
| Digest | `google/gemini-3.8-flash` | $0.83 | $4.13 |
| Digest fallback | `mistralai/mistral-5-flash` | $0.08 | $0.24 |
| Podcast script | `google/gemini-3.8-flash` | $0.83 | $4.13 |

Both models wrote the digest from the same articles on 2026-12-24. Gemini was shorter,
clearer and four times faster, for about $0.50 more per month, so it is the default here
even though `daily-news` uses Mistral. The voice model is unchanged and is called through
Google, not OpenRouter.

At most 20 topics. The script develops the first 8 and gives the others one sentence
each, which keeps the audio around 7 minutes.

Output limit 32,000 tokens; low reasoning effort for the script. An empty or truncated
reply is refused before any email is sent.

## Part 3: FinWiz reads the table

- A second small n8n workflow returns the table as JSON from a webhook protected by a
  header token. The response includes quantities, so it is served over HTTPS only.
  The public API is not used: its key is refused on Data Tables.
- At the start of `kickoff`, when `POSITIONS_URL` is set, FinWiz reads it with
  `POSITIONS_TOKEN` and rewrites `data/stock.csv`, `data/etf.csv` and `data/crypto.csv`.
  Everything downstream is unchanged.
- The sync is skipped when any `PORTFOLIO_*_CSV` variable is set, so cheap test runs
  never overwrite the real files.
- n8n unreachable (network error or 5xx): keep the current files and log a warning with their date.
- Request refused (4xx, such as a wrong token), table empty, or a row with an unknown type or no ticker: write nothing and stop the
  run, naming the row. Quantity checks stay in the existing loader.
- The previous three files are kept as `.bak` before being replaced.

## Part 4: cleaning `daily-news`

One Data Table delete node after `Save History`, run once per execution, removing rows
whose `digest_date` is more than 30 days old. A CSV copy comes first, and the rows to delete are counted in it.

## Checks

- FinWiz: unit tests for a good sync, n8n unreachable, a bad row, an empty table, and
  the skip when `PORTFOLIO_*_CSV` is set. No network in tests.
- Round trip: the exported table gives the same holdings as the current CSV files.
- Podcast: one manual run to the investor only, before the schedule is enabled.
- Coverage: count the articles per owned position on that run, and adjust the feeds
  or searches of positions that have none.

## Delivery

Order: table, podcast, `daily-news` purge, FinWiz sync. The podcast does not depend on
the sync. The workflows are built and validated against the live n8n instance through
its MCP server, following the investor's `n8n-expert` skill, then published. Importable
JSON is the fallback. Nothing committed here contains credentials, email addresses,
instance addresses or positions.

## Left to the builder

Node layout, prompt wording, the duplicate threshold and the HTML style.

## To confirm while building

- The webhook's header-token check, tested with a missing and a wrong token.
- Node versions, since the instance follows a rolling pre-release channel and n8n v3
  is near. No unverified community node is used, because v3 disables them by default.
