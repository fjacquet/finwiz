# Portfolio news podcast implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task.

**Goal:** a daily French podcast and email on the positions held, fed by one positions table shared with FinWiz.

**Architecture:** n8n Data Table `positions`; an n8n workflow without agent (feeds, one model call, code rendering, audio, email); a protected webhook that FinWiz reads at startup.

**Tech stack:** n8n Workflow SDK through n8n-mcp, OpenRouter, Gemini TTS, Python, httpx, pytest-mock.

**Spec:** `docs/superpowers/specs/2026-12-24-portfolio-news-podcast-design.md`

## Global constraints

- Email goes to the investor only. Quantities never reach a model.
- No credential, address, instance URL or position in the repository.
- No network in unit tests; `unittest.mock` is banned.
- `httpx`, already a dependency, is the only HTTP client used.

## Review focus

- A feed fails: the email names it, the edition still goes out.
- The model cites an article number or ticker that does not exist: the item is dropped.
- A Data Table cell is null: blank quantity, active by default.
- The table changed nothing: the `.bak` files keep the last different version.
- The token is wrong: the run stops instead of using old files for months.

## Tasks

### Task 1: positions table

- [ ] Create `positions` and `portfolio_news_history` (`digest_date`, `title`, `url`).
- [ ] Insert the rows of the three CSV files, `Yahoo:` prefix removed.
- [ ] Check: row count and rows with a quantity match the CSV files.

### Task 2: podcast workflow

- [ ] Write the code nodes as files, run them with Node on live feeds: articles are
      under 36 hours old, a failed feed is listed, invalid references are dropped.
- [ ] Create the workflow, unpublished. Manual run with each digest model.
- [ ] Check: email received by the investor only, audio attached, history saved.
- [ ] Publish after the investor has picked the model.

### Task 3: `daily-news` purge

- [ ] Save a CSV copy, add the delete node with dry run, run it, compare the row count.
- [ ] Turn dry run off and publish.

### Task 4: FinWiz sync

**Files:** create `src/finwiz/orchestrators/positions_sync.py`,
`tests/unit/orchestrators/test_positions_sync.py`; modify `src/finwiz/core/app_initializer.py`,
`docs/how-to/OPERATIONS_GUIDE.md`, `CHANGELOG.md`, `CLAUDE.md`.

**Produces:** `sync_positions(data_dir: Path = DATA_DIR) -> None`, called by `kickoff`
after `initialize_environment()`. Raises `PortfolioInputError` on refused or bad data.

- [ ] Failing tests: good sync, unchanged table, unreachable, 401, empty table, bad row
      (nothing written), skip when `PORTFOLIO_STOCK_CSV` is set or `POSITIONS_URL` is not.
- [ ] Implement, run the tests, then the full checks.
- [ ] Create the webhook workflow with header authentication; publish it only once the
      investor has created its credential. Test no token, wrong token, right token.
