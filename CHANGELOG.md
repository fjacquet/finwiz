# Changelog

All notable changes to the FinWiz project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [6.2.1] - 2026-12-25

### Changed

- Dependencies refreshed; overrides and constraints that no longer had an effect removed.

## [6.2.0] - 2026-12-24

### Added

- Claude Code skill `check-run`: finds out why a run logged errors or left a symbol without a grade. Its script shows what Yahoo has for a symbol (quote, history, ratios, accounts, fees) and its other listings.

### Changed

- The report shows the publication date beside each news headline, in the portfolio section and on both pages of a holding.

### Fixed

- News in the sentiment section is at most seven days old, whatever its source. The Yahoo feed had no limit and served articles up to a year old for quiet tickers; an article without a readable date was treated as published right now. Both are now left out, so a holding may be listed under « Sans actualités » where it used to show old headlines.
- `StandardizedSentimentAnalysisTool` no longer dates every article "yesterday". It keeps the source's date, leaves out articles older than `days_back`, and says nothing when a web search gives no date.
- A company for which Yahoo publishes accounts but no ready-made ratio is graded. When no source has a ratio, it is computed from the latest annual accounts: return on equity, debt to equity, revenue growth, profit margin. **Grades may change** for a company that had only some of the four.
- News for symbols longer than 10 characters (an ISIN plus an exchange suffix) is no longer rejected.

## [6.1.0] - 2026-12-24

### Added

- `POSITIONS_URL` and `POSITIONS_TOKEN`: FinWiz can read its holdings from an n8n Data Table, the one that also feeds the daily portfolio podcast, instead of three CSV files edited by hand. See the operations guide.

### Fixed

- A connection that goes silent (Google News, Yahoo RSS, FRED, Fear & Greed) is given up after 15 seconds or less per attempt. These calls had no limit, so a Mac that slept for three minutes left two holdings blocked for 15 minutes and then ungraded.

## [6.0.1] - 2026-12-23

### Removed

- The unused portfolio optimiser and its charts (`quantitative/performance_benchmarks.py`): no production code ever called them. `pyportfolioopt` (with `cvxpy` and its solvers), `plotly` and `types-psutil` are no longer installed.

## [6.0.0] - 2026-12-23

### Removed

- **CrewAI is no longer used to run FinWiz.** The deep-analysis crew (one agent, one task, no tool) is one direct OpenRouter call, and the flow is a plain class. `crewai flow kickoff`, `run_crew` and `plot` are gone: use `uv run kickoff`, whose exit code is the run gate's. Every LLM call goes through OpenRouter, so `OPENROUTER_API_KEY` is required; `OPENAI_API_KEY` and `SERPER_API_KEY` no longer are. Costs are the provider's exact figures, not estimates. See ADR-017.
- `PortfolioDeepAnalyzer` and `analyze_portfolio_with_python` (`scoring/portfolio_deep_analyzer.py`): no caller since the demo scripts went in #64.
- `IndustryAveragesAdapter`, and the `sector` argument of `DataSourceOrchestrator.get_fundamental_data` that only fed it.
- `USE_MINIMAL_RISK_TOOLS`: it chose tools for an agent that no longer exists. Setting it does nothing.

### Changed

- Missing data is no longer replaced by invented numbers, for any asset class (ADR-014 extended). Sector averages, neutral ETF scores and neutral RSI/MACD are gone; what is missing is left out of the grade and named on the page, in the JSON and in the AI prompt. **Grades change**, mostly for cheap ETFs without a tracking error (up) and for companies with incomplete figures.
- Stress tests use the real weight of each valued position instead of equal weights, recognise Yahoo's sector names (banks now gain from a rate rise), and look inside funds: bond share and sector mix. The profit-and-loss figure, always `$+0`, is gone. An assumed beta is no longer shown as measured.
- The protection level is a review level, placed six average daily moves away instead of the nearest support or 2 × ATR, which was hit within 20 trading days 70 % of the time. ADR-016 replaces ADR-011 and its advice to place broker orders.
- Scenario percentages come from option prices (45 to 180 days) and are labelled as such, or are not shown. AI guesses and the score-based formula no longer fill the same bar.
- A stock for which no source returns any company figure is not graded. The per-source timeout goes from 3 to 15 seconds: under parallel load Yahoo often needed more, and each miss had silently become a sector average.
- A single implausible figure no longer discards a source's whole record.

### Fixed

- `.env` is loaded before the modules that read the environment when imported. `FINWIZ_CREW_TIMEOUT`, `RESEARCH_CONCURRENCY` and the endpoint URLs relied on CrewAI loading it early.
- A holdings CSV that is missing, unreadable, without a `Ticker` column, or that holds an unreadable quantity (`1'000`, `1,5`) now stops the run with the file and every bad line named (exit 2), before any paid call. It used to shrink the portfolio silently. If you own no crypto, keep a file with only its header.
- A holding's page shows one verdict. Its headline was written before the strategic rating and the ranking changed the grade, so it could read « D, HOLD » above « F, SELL ».
- A failed analysis keeps its asset class, so its specific reason reaches the report and a failed ETF is no longer filed under `output/stock/`.
- Decision page: watched lines (no `Quantity`) no longer suspend the contribution simulation, and are counted apart from positions.
- When the company-data lookup crashes, its Yahoo backup applies the same range checks. A negative debt ratio used to earn the best debt score there, and a missing figure could be refilled with Yahoo's raw percentage (450 instead of 4.5).
- A price from a Yahoo fallback keeps the quote's own currency instead of being labelled USD. A quote without a known currency is no longer a price.
- The run gate has a ninth check, `report`: a run whose report was not written now FAILs (exit 1). `make gate` on an older `run_summary.json` reports it as `not measured` and FAILs.

### Changed

- Trimmed derivable content from `CLAUDE.md` files and removed 19 unused generic agents from `.claude/agents/`.

## [5.21.0] - 2026-12-20

### Changed

- Decision page: every table sorts on a header click and has a « Copier le tableau » button (tab-separated, ASCII minus, pastes as columns). The positions table is open by default, adds `Δ Objectif` and `Δ Protection` (gap to the price, in % of the price), puts the currency in its own column and prices in French format, moves the quote date into its intro, and shows held lines (CSV `Quantity`) in bold, also in « Vos lignes face à un ETF monde ». Graded tickers in both tables link to their detailed report, and every ticker has a ↗ link to its Yahoo Finance quote (CSS arrow, so sorting and copying still read the bare ticker).
- `make clean` now removes tool caches only (also `.hypothesis`, `.coverage`, `coverage.xml`, `site/`, `.dmypy.json`) and no longer walks `.venv`. It no longer deletes `output/` or the fact-pack and analysis caches: use `make clean-output`, `make clean-cache` or `make clean-all` (`cache/research` is always kept).

## [5.20.0] - 2026-12-20

### Changed

- Docs: 149 pages cut to 67. Removed completion reports (`docs/setup`, `docs/testing`), generic doc-governance pages (`docs/maintenance`), the stale Python-pipeline pages and merged plans/specs (kept: those an ADR or the Makefile cites, and December's). One page per subject: `how-to/troubleshooting.md`, `how-to/performance.md`, `how-to/llm_configuration.md`, `explanations/PYTHON_SCORING_ENGINE.md`. Every page is in the site navigation; plans and specs are excluded from the published site.
- Decision page: new block "Vos lignes face à un ETF monde" with each held, graded line's 1, 3 and 5 year gap versus a world ETF in its own currency (same span on both sides, at least 90% of the period), worst 3-year gap first. The returns cache is now keyed by period.
- Decision page: new first block "Humeur du marché" (VIX with label, world index versus its 200-day mean and 3-month return, share of positive headlines among decided ones, neutral excluded, watched values included). Each line is omitted when its data is missing; context only, never a signal.
- Decision page: « À revoir en priorité » lists every D or F line (no cap of three), shows the best replacement lead under each (its discovery score, not comparable to the line's grade), names weak lines that have none and those left out for low confidence. Rendering only; a lead is a starting point for review, not an order.
- Stop penalising beta below 1 in the risk score: defensive stocks and bond ETFs score higher.
- Grade holdings by rank within their asset class (10+ holdings; smaller classes keep the absolute scale). SELL now needs the bottom decile plus an absolute score below 0.50 or an AI sell, and shows its reason. Review set narrowed to D and F; alternatives compare scores.

## [5.19.1] - 2026-12-19

### Fixed

- Let new documentation pages pass the strict docs build before their first commit.
- Treat CSV rows without `Quantity` as watched values: the run gate's valuation check and the allocation hero count only held positions, and the hero lists watched values on their own line.

## [5.19.0] - 2026-12-19

### Added

- French portfolio decision brief with offline replay, contribution scenarios and benchmark comparisons.
- Separate counts for holdings under review and model sell signals.

### Fixed

- Match reports to the current run and restore verified facts from serialized analyses.
- Exclude missing grades from averages and hide price thresholds when currencies conflict.
- Estimate missing OpenRouter rates from the public catalog and allow more room for structured analysis.

## [5.18.5] - 2026-11-21

### Fixed

- **Strategic risk scale.** The synthesize recompute read `risk_score` as 0-5 (lower = better); it is 0-1
  (higher = safer). Final grades shift for every holding with a strategy score: risky holdings were inflated
  (HPE D → C, 0.558 → 0.696, correct ≈ 0.572) and very safe ones deflated. The shift is the correction, not a
  regression. Same fix in the gap-profile `_to_low_risk` and the scenario-probability signal; the "Risque x/5"
  text now reads "Solidité face au risque NN%". `DeepAnalysisResult.risk_score` is bounded `le=1.0`.
- **Stock sector reaches alternatives matching.** `EquityFacts.sector` is filled from yfinance
  `info["sector"]` (caller's sector wins), and `_fact_pack_details` reads a live `FactPack` instead of
  returning `{}`. The fact-pack cache schema moves 5.3 → 5.4, so the first run after the upgrade re-fetches
  every fact pack once (stock, fund and crypto: the schema version is global).
- **Alternatives only match after discovery.** The Phase 3 alternatives pass, which read the previous run's
  discovery file, is removed; alternatives are matched in Phase 4.5 only.
- **One underperformer rule.** It lives in `AlternativeFinder` (B and above get none), so C+ holdings now get
  alternatives. The `PORTFOLIO_ENABLE_ALTERNATIVES` check lives only in `match_alternatives_after_discovery`,
  and the "(feature not yet implemented)" log lines are fixed.
- **Pending holdings no longer log false CRITICAL errors in alternatives matching.** Holdings without a usable
  grade (pending placeholders, grade "N/A", no risk score) are skipped at debug level before the fail-loud
  checks. The finder's grade table is now the shared `GRADE_VALUES` constant.
- **Per-holding report shows risk as a percent.** `enriched_analysis_report.html` rendered `risk_score` as
  `x/5.0`; it now renders `NN%`, like `deep_analysis_report.html.j2`.

## [5.18.4] - 2026-11-21

### Security

- Dependency refresh: `types-psutil` 7.2.2.20261111 and `pymdown-extensions` 13.1 (dev/docs groups), plus the
  lockfile updates merged since 5.18.3.

## [5.18.3] - 2026-11-14

### Security

- **`make vuln` and the Security workflow now actually scan.** `uvx osv-scanner` never resolved
  (osv-scanner is a Go binary, not on PyPI) and `|| true` hid the failure, so no CI run had ever
  scanned `uv.lock`. `make vuln` now runs `osv-scanner scan source --recursive .` and fails on
  findings; fjacquet/ci v1.6.0 installs a pinned, checksum-verified binary in CI.
- `security.yml` moves to `python-security.yml@v1.6.0`.

## [5.18.2] - 2026-10-24

### Security

- Full `uv lock --upgrade` refresh: `pillow` 12.3.0 → 13.0.0 (41 advisories), `certifi`,
  `setuptools`, `uv` 0.11.33 → 0.13.5 and `virtualenv` to their patched releases, `crewai` 1.15.30.
- `certifi`, `filelock`, `setuptools`, `uv` and `virtualenv` join `exclude-newer-package`: as
  transitive dependencies the 7-day cooldown was holding back their security releases.
- `filelock` 3.32.7 → 4.2.4 for GHSA-v4x8-3wr5-3wq8 (High), GHSA-9vhv-jxww-xfm5 and GHSA-567q-5qvw-pf92,
  through a uv `override-dependencies` entry `filelock>=4.2.1,<5`: litellm caps `filelock<4`.
  Dependents use only `FileLock`, `SoftFileLock`, `BaseFileLock` and `Timeout`. Drop the override
  once litellm allows filelock 4.2.1.

### Fixed

- Cost tracking: litellm's cost map no longer carries `openrouter/google/gemini-3*` ids and answers
  `(0.0, 0.0)` for them instead of raising, so every deep-analysis crew was recorded as a known $0.
  `record_usage` now treats a zero price for non-zero tokens as unpriced and falls through to the
  `gemini/` id, or marks the cost unknown.

## [5.18.1] - 2026-10-18

### Security

- `mcp` moves from 1.28.1 to 2.3.0 for GHSA-84m7-p3x7-pcfv (fixed in 1.30.0).
  crewai pins `mcp~=1.28.1`, so `pyproject.toml` lifts it with a uv
  `override-dependencies` entry. finwiz does not import `mcp` directly.

### Changed

- `crewai-custom-tools` pinned to `v0.32.0` (was `v0.31.1`), the release that
  moves its MCP server to the mcp 2 API.
- `hypothesis` is exempt from the 7-day `exclude-newer` cooldown so the
  Dependabot floor (>=6.169.4) resolves.
- Dependency floors raised by Dependabot: `faker`, `hypothesis`, `gnews`,
  `bandit`, `pandas`, `mypy`, `pytest-mock`, `types-psutil`, `litellm`, plus
  GitHub Actions patch and minor bumps.

## [5.18.0] - 2026-10-02

### Fixed

- `make clean` deleted `cache/research/` along with the other caches, so the
  next full run paid for all web research again (~$4.58 on 67 holdings). It now
  keeps that directory; delete it explicitly to force fresh research.
- The LLM cost summary ignored provider prompt-cache reads. Crew cost was
  estimated as if every prompt token were billed at the full input rate, so the
  cache-friendly prompt layout (#229) could never show a saving. CrewAI's
  `cached_prompt_tokens` are now passed to litellm as `cache_read_input_tokens`
  (10× cheaper on `gemini-3-flash-preview`), research calls read OpenRouter's
  `prompt_tokens_details.cached_tokens`, and each summary line shows the count:
  `deep_analysis_stock: $0.58 (38 calls, 342827 tokens, 120000 cached)`.
- Sentiment analysis paid for two web news searches per holding: the
  asset-class sentiment search and a "general" search whose articles were
  merged and deduplicated with it (134 `research_news` calls, $1.81, on the
  67-holding run of 2026-09-21). The general search is removed, halving news
  cost on a first run of the day. It also sent crypto holdings as
  `asset_type="stock"`.

### Changed

- Refreshed `uv.lock` and the dependency floors in `pyproject.toml`:
  `litellm` >=1.102.1, `ta-lib` >=0.8.1, `faker`, `pandas-stubs`,
  `scipy-stubs`, `mkdocs-git-revision-date-localized-plugin` and
  `pymdown-extensions`.
- Removed the stale `.planning/` directory and editor rule files.
- `ruff format` now also formats Python code blocks in the Markdown docs.

### Added

- Web-research answers are cached on disk (`cache/research/`, ADR-015). SWOT
  and Porter are reused for 72 h and news for 24 h, keyed per holding, so a
  same-day re-run no longer pays the ~$4.58 of research again (82% of the
  2026-09-21 run's cost). Failed calls are never cached; a hit records no cost
  and is counted on its own line of the LLM cost summary. Delete
  `cache/research/` to force fresh research.

## [5.17.0] - 2026-09-21


### Fixed

- Crypto market data was fabricated in production. `_collect_crypto_data` sent
  the yfinance-normalized ticker (`BTC-USD`) to CoinGecko, which keys on the
  bare symbol, and the failure was swallowed into invented defaults
  (`market_cap 10e9`, `volume_24h 1e9`, `age_years 3.0`). Those fields carry
  80% of the crypto fundamental score. Resolved through a new
  `CryptoSourceOrchestrator` over CoinGecko, yfinance and Kraken, with per-field
  lineage and confidence (ADR-014).
- `CryptoAnalyzer` scored a missing component as the worst possible value
  (`_safe_get_float(..., 0.0)`). It now excludes the component and renormalizes
  the remaining weights; with no component left the score is `None` and the
  composite renormalizes over technical and risk.
- `market_cap`, `volume_24h` and `age_years` were `CRITICAL_FIELDS` for crypto,
  so once the fabricated defaults above were removed, a `None` in any of them
  raised `CriticalFieldError` and silently dropped the holding from the
  report — on every CoinGecko outage, and unconditionally for any symbol
  outside the curated genesis-year table. Reclassified as `OPTIONAL_FIELDS`
  (only `current_price` and `volatility` remain critical for crypto), so the
  holding is kept and scored on whatever fundamental components survived, per
  spec. Their now-unreachable `SANITY_CHECKS` entries were also deleted.
- `data_quality.missing_fields` reported `[]` for crypto holdings whose every
  fundamental field was fabricated, because a fabricated value counted as
  present. Gaps are now `None` from acquisition through scoring, and
  `CryptoAnalyzer` tracks each field's calculated/defaulted status instead of
  silently reporting full completeness regardless of what actually resolved.
  `market_cap` was also added to `CrewExportGenerator._identify_missing_fields`'s
  crypto field list, but that generator has zero production callers today —
  declaring these gaps in the *exported* quality metadata (`*_enriched.json`)
  is a known follow-up blocked on reviving or replacing that dead export
  path, not something this change delivers. `missing_fields` on the exported
  JSON is `[]` for every asset class today, sourced from
  `ScoreResultBuilder.build_result`'s hardcoded `warnings=[]`.
- A crypto holding with no fundamental component resolved was scored
  `fundamental_score = None` by `CryptoAnalyzer`, then coerced to a hard
  `0.0` — the worst possible value — at the `QuantitativeAnalysis` schema
  boundary (`fundamental_score=result.fundamental_score or 0.0`), inverting
  "never measured" into "measured as catastrophic". The schema field is now
  `float | None`, and every consumer that formats it (`ai_output.py`,
  `_synthesize_helpers.py`, `_qualify_fallbacks.py`) renders "unavailable"
  instead of a number. A post-PR review round found the list above was not
  exhaustive — see the follow-up fixes below.
- A post-PR review round found four more `fundamental_score = None`
  consumers, one hop further out than any earlier review reached (report
  generators, a template, and the AI crew's prompt-input builder), each the
  same shape: a `.get(key, default)` / `setdefault(key, default)` that never
  fires because the key is present with value `None`, or an f-string/format
  filter applied directly to `None`.
  `EnrichedAnalysisReportGenerator`/`enriched_analysis_report.html` and
  `DeepAnalysisReportGenerator`/`deep_analysis_report.html.j2` formatted it
  with `"%.0f"|format(fundamental_score * 100)` and raised `TypeError`
  (the enriched path's exception is swallowed by
  `_store_enriched_analysis`, so the holding silently lost its HTML report
  while the JSON looked fine); `portfolio_deep_analyzer._update_holding_with_analysis`
  formatted it into a rationale bullet with `:.3f` and raised the same way;
  `_helpers._build_crew_inputs` coalesced it to a fabricated `0.5` and fed
  that to the AI crew as if it had been measured. All four now render
  "Indisponible" / "unavailable" instead of a number.
  `crypto_source_orchestrator._resolve_market_data` also discarded a
  CoinGecko-reported `max_supply` whenever `circulating_supply` was absent
  (the assignment lived inside that `if` block); it is now copied
  independently, while the supply component still counts as unresolved only
  when `circulating_supply` is `None`.
  `QuantitativeAnalysis.fundamental_score` is now a required field (still
  `float | None`) so a construction site that omits it fails validation
  instead of silently defaulting to `None` indistinguishable from a stated
  "no component survived".
- `DeepAnalysisDataCollector.__init__` constructed `CryptoSourceOrchestrator()`
  (and its CoinGecko/Kraken adapters) unconditionally, so a construction
  failure could abort a stock- or ETF-only run that never touches crypto.
  Construction is now lazy, on first crypto use.
- `synthesize.py`'s `_apply_strategic_recompute` substituted a neutral `0.5`
  for a missing fundamental score before plugging it into
  `recompute_with_strategic`'s fixed 35/25/25/15 weighting. Unlike the
  display-string fixes above, this recompute's result — via `model_copy` —
  *replaces* `composite_score`, `grade` and `recommendation` as the
  holding's final, authoritative values whenever an AI strategic analysis
  exists, which is the common case, not a failure path. Now skipped
  entirely when the fundamental score is unavailable, keeping the primary
  composite score, which `_compute_weighted_score` already renormalized
  over the components that survived.
- XRP was scored as three years old. Ages now derive from a curated genesis-year
  table (XRP 2012), and an uncurated symbol yields no age instead of a default.
- `_FactPackRaw` accepts a null `leadership` / `corporate_structure` (mapped
  to the placeholder) instead of failing validation and retrying.
- The JSON-repair monkeypatch repairs only registered crew schemas; research
  models no longer log "JSON repair failed".
- Log labels: "Web research initiated/completed" replace the Perplexity
  wording; the 2x-baseline warning is gone.

### Added

- `data/adapters/crypto/` — CoinGecko and Kraken adapters, symbol normalization
  and the curated genesis-year table.
- `data/crypto_source_orchestrator.py` — multi-source resolution with lineage,
  pinned confidence and price-divergence observation.
- OpenRouter web-grounded research provider. SWOT/Porter, portfolio posture,
  equity fact-pack gap-fill and sentiment news now run on
  `google/gemini-3.8-flash` through OpenRouter's `web` plugin (Exa, 8 results)
  with a strict `json_schema` response, via `research_with_retry`
  (`infrastructure/resilience/research_retry.py`). Each call's exact
  `usage.cost` is recorded under `research_swot`, `research_porter`,
  `research_posture`, `research_factpack` and `research_news` in
  `output/run_summary.json`, where Perplexity spend was invisible before.
  Perplexity is kept as a one-attempt fallback when a PPLX key is set. New env:
  `RESEARCH_MODEL`, `RESEARCH_CONCURRENCY`, `RESEARCH_WEB_MAX_RESULTS`,
  `RESEARCH_BASE_URL`. See ADR-012.

### Changed

- Fact-pack provenance tag `perplexity.gap_fill` is now `research.gap_fill`
  and renders as "recherche web". `PPLX_API_KEY` is optional.
- Consolidated family report folded and reordered for reading. A sticky
  table of contents with "Tout déplier / Tout replier" (the report's only
  script) sits under the header; sections follow a decision-first order
  (résumé, allocation, posture, recommandations, découvertes, positions,
  vue d'ensemble, macro, stress, calendrier, quintessence, sentiment, meta).
  Allocation and holdings fold by asset class with subtotals / decision
  counts in the summary line; quintessence cards bucket by grade, worst
  first, with only D/F open; sentiment renders a portfolio digest plus a
  compact bearish-first table with headlines folded per row and the
  no-news tickers collapsed to one line; stress-test per-holding tables
  fold per scenario. On the 67-holding run this cuts the collapsed page from
  a single ~90 000 px scroll to ~10 000 px.
- Deep-analysis prompt revalidated and reordered for implicit prompt caching.
  The task sends its schema once, as a strict `json_schema` response format
  (`Task(response_model=...)`), instead of also appending the 9 kB schema
  text and CrewAI's converter boilerplate to every prompt. Every model-filled
  field in the qualitative, strategic, fact-pack and news schemas now carries
  a French description with a length target. `tasks.yaml` keeps static rules
  first, before a `---` separator, and frames the task per asset class
  (`{asset_focus}`); the agent goal no longer carries the ticker, so
  OpenRouter's Gemini cache sees a shared prefix across the 67 per-holding
  calls (cents per run saved). The date, holding, fact pack, context and
  retry guidance sit in the dynamic block after the separator. Strategic
  research (SWOT/Porter) runs before the crew and is rendered into its
  prompt (`{strategic_block}`); the research prompts carry the fact pack as
  verified facts. `tests/unit/crews/test_deep_analysis_prompt_layout.py`
  pins the layout. See ADR-013.

### Removed

- `get_configured_llm(force_json_object=...)`: the extra_body `json_object`
  override never reached the request.


## [5.16.0] - 2026-09-09

### Added

- Same-sector and cheaper-ETF alternative matching. Two of the finder's three
  search steps were `return []` placeholders and the third only accepts A-band
  candidates, so the run gate's `alternatives` check could not pass by
  construction: a real run graded 2 of 17 opportunities A-band, both stocks,
  leaving a portfolio of underperforming ETFs unmatchable by any path. Sector
  matching now accepts any grade strictly above the holding's; the cheaper-ETF
  search requires a known expense ratio on both sides and never trades a lower
  cost for a worse grade. A fund's sector is the dominant `sector_weights`
  entry, used only above 40% so a world index is not filed under Technology.
- The three fact-pack fields that were collected and discarded: `sector_weights`,
  `turnover`, and `volume_24h_market_cap_pct` now render in the report.
  ([#186](https://github.com/fjacquet/finwiz/issues/186))

### Fixed

- Fact packs no longer normalise an unrecognised `asset_class` to `"stock"`. The
  guess routed BTC through the equity path, which fetched a Grayscale trust and
  priced a different instrument; the existing quote-type cross-check could not
  catch it, because it compares against the guessed class. Unknown classes are
  now refused with a log line naming the ticker.
  ([#177](https://github.com/fjacquet/finwiz/issues/177))
- News headlines are screened for relevance to the holding, not merely for an
  allowlisted provider. A travel article about "EL NINO" was reaching the model
  as a corporate event for `EL.PA`. Matching is now word-initial against company
  name tokens and the ticker root.
  ([#169](https://github.com/fjacquet/finwiz/issues/169))
- Report tooltips name fact-pack sources in the reader's language instead of
  leaking internal identifiers such as `composer.schema_fallback`.
  ([#174](https://github.com/fjacquet/finwiz/issues/174))
- Alternative comparisons no longer fabricate financial figures. Expense-ratio
  savings were computed from substituted defaults (0.50 held, 0.10 candidate) on
  the wrong scale — real ratios are fractions — publishing a 0.40 "saving" where
  a genuine gap is ~0.005; a missing crypto market cap always produced exactly
  +900% "liquidity improvement". Both are now reported only when both sides are
  known.
- Discovery persists the expense ratio it already fetches. The screener reads
  `annualReportExpenseRatio` but the writer dropped it, which is why the
  cheaper-ETF search had nothing to compare against.
- The unit suite no longer writes into the real `output/` directory. Production
  writers resolve paths relative to the working directory, so a `make test` run
  overwrote the repository's own run artefacts — `consolidated_discovery.json`
  and friends — with test fixtures. Non-integration tests now run in a scratch
  directory.

### Changed

- Alternative matching and discovery no longer refer to deleted crews. The
  `investment_discovery_crew` source label and "discovery crew" log lines date
  from before [#187](https://github.com/fjacquet/finwiz/issues/187); discovery
  is Python scoring.

### Removed

- `FinwizFlow`'s ten `@listen` methods. The chain's root trigger had no
  producer, so none of them could fire; every body duplicated a call
  `run_sequential_workflow` already makes. No behavior change. ([#193](https://github.com/fjacquet/finwiz/issues/193))
- The dead HTML template chain: sixteen Jinja templates outside
  `crew_reports/`, `JsonToHtmlConverter` and its `TEMPLATE_MAPPING`,
  `auto_generate_html` / `auto_generate_html_for_crew`, and the report-generator
  island behind them (`HTMLReportGenerator`, `HTMLReportFormatter`, the scenario
  report trio, and `tools/reporting/`). None had a reachable caller; the live
  reporting path in `finwiz.reporting` is unaffected. ([#194](https://github.com/fjacquet/finwiz/issues/194))
- The orphan quantitative rebalancing island (eleven modules, ~1,200 statements),
  `ReportingOrchestrator.generate_final_report()`, the duplicate enriched-HTML
  render pass, `validation/flow.py`, `RebalancingCalculations`, and two dead
  scripts under `bin/`. None had a reachable caller. The six `*_crew` availability
  labels now name the Python discovery scanners that actually produce the data.
  ([#195](https://github.com/fjacquet/finwiz/issues/195))
- Seventeen modules unreachable from any entry point: five `orchestrators/error_handling/`
  helpers that were never wired in, ten orphaned `validation/` modules, and the two dead
  roots in `integration/` holding that subtree up. Two of the validation modules had
  stopped running silently in 4600d1a7 — see [#202](https://github.com/fjacquet/finwiz/issues/202).
  ([#200](https://github.com/fjacquet/finwiz/issues/200))
- Twenty further modules unreachable from any entry point, cleared by a history
  pass rather than a present-tense grep: fifteen infrastructure orphans, the
  discovery/integration chain, and `tools/perplexity_performance_benchmark.py`.
  ([#213](https://github.com/fjacquet/finwiz/issues/213))
- Vacuous tests that asserted nothing about the codebase, including three
  flow-delegation property tests and a "circuit breaker" test that incremented a
  local counter and checked its own arithmetic.
  ([#201](https://github.com/fjacquet/finwiz/issues/201))
- The broken Perplexity retry suites. Twenty-two tests sat behind class-level
  skips that were hiding a fixture error, not deferring scope: their fixture
  builds a real client, which now refuses to construct without an API key. Two
  tests in those classes were sound and are revived.
- `generate_recommendation`'s unused `perf_metrics` parameter, kept "for API
  stability" that no longer existed.


## [5.15.0] - 2026-09-07

### Removed

- **The uncalled crew subsystem is gone — 23,500 lines.** Six of the seven crews
  had no caller, and neither did the factory that built them, the modules that
  would have consolidated their output, nor the generators that would have
  rendered it. This was not a mistake at the time: discovery moved from AI crews
  to Python scoring, correctly, and nothing was deleted afterwards. The cost was
  that a reader could not tell which parts of the codebase run. `stock_crew` had
  rotted until it could no longer be instantiated at all — `agents.yaml`,
  `tasks.yaml` and the `@agent` methods had diverged into a `KeyError` — and
  nothing anywhere reported it, because nothing called it.

  Removed: the `stock_crew`, `etf_crew`, `crypto_crew`, `investment_discovery_crew`,
  `portfolio_rebalancing_crew` and `report_crew` packages; `crew_factory.py`;
  `reporting/consolidator.py`, `export_loaders.py`, `html_collector.py` and
  `final_report_generator.py`; the five per-crew report generators and the
  `CREW_GENERATORS` registry; six `crew_reports/` Jinja templates and the three
  separate loaders that reached them; the per-crew export schemas; fifteen
  `FinwizState` fields with no writer; five feature flags; the crew-data query
  paths that returned zero; and the tool and orchestrator closure those
  deletions orphaned, including `PortfolioRebalancingOrchestrator`, which was
  never wired into `FinwizFlow` even before this change.

  Kept: `deep_analysis`, the one crew that runs; `DeepAnalysisCrewExport`; the
  CrewAI **Flow** framework, which is the phase state machine and is
  load-bearing; and the tool abstraction.

  Verified by a live 3-holding run, not by the test suite — the suite passed
  with this subsystem entirely dead and would have passed with it half-deleted.
  The run returns `VERDICT: PASS` with all eight gate checks green, and its
  `run_summary.json` matches the pre-deletion baseline field for field:
  `checks`, `coverage`, `fact_pack`, `phases`, `valuation` and `verdict` all
  identical. Only `cost` moved, by two tenths of a cent across the same three
  LLM calls.

### Fixed

- **Crew-data aggregation was deleted mid-refactor and is restored.** One step of
  the removal deleted `consolidate_crew_ticker_files()` and narrowed the
  consolidated-data source list, on the premise that those queries searched for
  producers that no longer existed. The producer exists: deep analysis writes
  `output/{asset_class}/{ticker}_enriched.json` on every run. Without the
  aggregator, `core_analysis_summary` was permanently empty and per-asset
  availability was judged from whichever file in the directory happened to be
  newest — a discovery dump, in practice. Caught by review before release.
- **`portfolio_allocation_updates` is typed as the list it has always been**,
  ending a Pydantic serializer warning on every run that populated it.

- **The report's fact-pack block no longer disappears as it ages.** A holding's
  cached analysis stores the freshness it had when written; `FactPack`
  cross-checks that against `fetched_at`, so once a file crossed the 3-day
  boundary it failed validation and the whole fact-pack card was dropped from
  the report — silently, and triggered by nothing but the clock. Freshness is
  now re-derived on load, as the cache layer already did.

### Changed

- **Fact packs are built from structured data, not an LLM.** For equities:
  business summaries, officer lists, and for US listings and ADRs the SEC filing
  index with EDGAR links. Perplexity is called only for fields those sources
  leave empty, so a quota outage costs a few event lists instead of every
  holding in the run.
- **Each asset class now has its own fact pack shape.** A fund reports its
  issuer, legal form, ongoing charges and top holdings; a crypto asset reports
  its supply and whether that supply is capped. Neither is asked who its chief
  executive is.
- **`FactPack.confidence` is Python-derived and scored per class**, so a
  complete fund reaches 1.00 rather than being capped by a field it cannot have.
- **The fact-pack cache is invalidated once** by this change. Rebuilding it is
  free, which it was not when Perplexity was the only source. The first run
  after invalidation reports `fact_pack_stale` at 0% because every pack is
  new — expected and self-correcting, but it means the run gate's staleness
  signal carries no information on that one run.
- **List-shaped facts render as lists.** A fund's top holdings, a holding's
  recent events and a fund's allocation buckets are now nested under their own
  label in both the report and the qualitative prompt. Previously they were
  flattened onto the same level as the labels themselves, so inside the block
  the prompt calls authoritative, a fund's six holdings read as six more facts
  *about* the fund.
- **The per-holding report's fact-pack "Événements récents" block no longer
  truncates to 3 items** — it now shows every event the fact pack carries
  (bounded by the schema's `max_length=10`), consistent with the same values
  the qualitative prompt sees.

## [5.14.1] - 2026-09-05

A reporting correctness fix, a CI hardening, and a dependency sweep that moves
two majors.

**Not validated against a live `crewai flow kickoff`.** The 5138-test suite
passes on the new dependency set, but it mocks the network, so yfinance 1.7.0
is unexercised against the real API in this release.

### Fixed

- **The position count now describes the money beside it.** `total_value_eur`
  covers priced holdings only — the field's own description says so — but the
  allocation hero captioned it with `len(holdings)`. The 2026-08-17 run
  rendered **30 positions summing to 34 046 EUR under the label "64
  positions"**: the total understated the portfolio by roughly half, and every
  weight was inflated by the missing denominator, showing ASML at 23.3 %. The
  count now comes from the same set as the total, and holdings that could not
  be priced get their own line instead of vanishing.

### Security

- **The Dependabot auto-merge workflow no longer trusts a spoofable actor
  check.** The guard read `github.actor`, which zizmor's `bot-conditions` audit
  flags as spoofable; it now reads `github.event.pull_request.user.login` from
  the event payload. `pull_request_target` is kept — a `pull_request` event
  gives Dependabot a read-only token that cannot enable auto-merge — and is
  safe here only because the job never checks out the PR. That reasoning is now
  written into the workflow so a future edit does not silently add a checkout
  step.

### Changed

- **Dependency sweep, 11 constraint bumps and a full lockfile refresh** (66
  packages). Two majors: `plotly >=7.0.0` (used only by
  `quantitative/performance_benchmarks.py`) and `yfinance >=1.6.0`, locked at
  1.7.0 and imported across the price service, data loaders and ETF tooling.
  Also `numpy >=2.5.2`, `litellm >=1.97.0`, `langchain-core`, `feedparser`,
  `pre-commit`, `pytest-socket >=0.8.1`, `mkdocs-material`.
- **Documentation code blocks now follow `ruff format`.** ruff 0.16.5 extends
  the formatter to Python snippets inside Markdown, which reformatted 66 files
  under `docs/`, `.claude/skills/` and the per-package `CLAUDE.md`. Applied
  rather than suppressed. Note that ruff de-indents class-body snippets, so a
  few examples now read as top-level code.

### Chore

- `make check` passes end to end again. It had been failing at `docs-lint` on
  10 MD032 violations in the drop-PESTEL plan. No CI workflow runs markdownlint,
  so only the local gate ever saw it.

## [5.14.0] - 2026-08-17

PESTEL removal, plus two data-correctness fixes found by the live 64-holding
run that validated it.

**Validated against a live `crewai flow kickoff`**: posture 72 % on **64/64
holdings, 100 % of portfolio value**, zero PESTEL references in the report,
no synthesis-payload budget warning. The 2-point move from the 2026-08-16
baseline of 74 % is the two-framework scoring change below, not a coverage
regression.

### Fixed

- **Asset class is no longer guessed from ticker length.**
  `PortfolioPriceService._is_crypto_symbol` classified any ticker longer than
  five characters as a cryptocurrency, so 33 of 35 European-listed holdings —
  `NESN.SW`, `SAN.PA`, `UBSG.SW`, `VOW.DE` among them — were routed through
  CoinGecko and the crypto research tool. Only `SCL.F` and `EL.PA` escaped, by
  being exactly five characters.

  The visible damage was in the family report's portfolio allocation: every
  misrouted holding ended with no price, was dropped from the valuation, and
  the remaining weights were normalised over the survivors. One run showed
  **30 positions summing to 100 % and 34 046 €, under a header reading "64
  positions"** — an understated portfolio total and overstated concentration
  (ASML at 23.3 %), presented as complete. Callers now pass the `asset_class`
  they already know from the source CSV instead of letting the price service
  re-derive it.

  Per run this also wasted ~95 paid Perplexity "crypto insight" calls on
  European blue chips and provoked 136 CoinGecko rate-limit errors.
- **CPI is now a year-over-year rate, not an index level.** `cpi_yoy` was
  mapped to FRED's `CPIAUCSL`, an index (~332 in 2025), so the macro dashboard
  read `IPC (Inflation) 332.8 %` and the scorer — whose band tops out at 5 % —
  held the indicator permanently red. It now requests `units=pc1`, recorded in
  `data_sources` as `FRED:CPIAUCSL(pc1)` so a derived series stays auditable.

### Changed

- PESTEL analysis removed from per-holding strategic research. Macro analysis
  now runs once, outside FinWiz, instead of being repeated for every holding
  in the portfolio. Per-holding strategic research keeps SWOT and Porter's
  Five Forces.
- `composite_strategic_score` now averages two frameworks (SWOT, Five Forces)
  instead of three, so displayed grades and BUY/HOLD/SELL calls shift for
  reasons unrelated to the market. Measured across the 26 researched holdings
  of the 2026-08-16 run: mean composite 0.651 → 0.638, median delta −0.012,
  range −0.090 to +0.057, with 4 of 26 holdings moving more than 0.05. The
  next run's grades will differ from the last one's for this reason alone —
  expect a few holdings to cross a grade boundary.
  - The first run after this change may briefly mix grading bases: a holding
    whose deep analysis fails re-analysis keeps its previous
    `*_enriched.json`, whose grade was computed on the old three-framework
    composite, and renders beside holdings computed on the new two-framework
    basis with nothing marking the difference. This is confined to the
    per-holding grade table — the portfolio posture is unaffected, since a
    stale `pestel` key is dropped before the composite is computed there.
- The posture page's macro block ("🌍 Environnement Macro") is removed, not
  replaced. The posture page is now competitive landscape plus aggregated
  SWOT.
- The portfolio synthesis payload is now fixed-size aggregates and extremes
  (holding count, per-framework means, a score distribution, and the five
  weakest/strongest holdings) instead of a per-holding digest that grew with
  the portfolio. Coverage figures (`holdings_covered`, `value_covered_pct`,
  `uncovered_tickers`) are unaffected — they are computed in Python and
  merged after the model responds.

## [5.13.0] - 2026-08-17

Strategic posture coverage (PR #138). 13 tasks plus a whole-branch review and a
CodeRabbit pass. **Validated against a live `crewai flow kickoff` run of 64
holdings** — the defects below were found by that run, not only by review.

The headline: the portfolio's strategic posture was synthesized from **1 of 64
holdings** while reporting itself as complete. It now covers 64/64.

### Added

- Dedicated strategic posture page (`reporting/sections/posture_page.py`):
  coverage banner first, verdicts in the open, analyst-length synthesis behind
  `<details>`, per-holding PESTEL/SWOT/Porter score table with a plain-language
  legend, and a sources list.
- Escape-first markdown render boundary (`reporting/markdown_fragment.py`), so
  model-authored text reaches HTML as rendered markup instead of literal `**`
  and `[1]` markers. `_is_safe_url` gates every citation URL on both surfaces.
- ETF- and crypto-specific strategic framings, instead of applying the equity
  framing to every asset class.
- `LLM_MAX_TOKENS_DEEP_ANALYSIS` (default 8192), sized from measured output:
  ~800 tokens median, 4.5k p90, 5.1k max. Was 40960/61440.

### Fixed

- Strategic synthesis digested every holding instead of truncating to one. The
  family artifact's posture section dropped from 17,818 to 869 characters, with
  zero raw `**` and zero unresolved `[n]` markers.
- Strategic framework research now routes through `perplexity_with_retry`
  (bounded retries, exponential backoff, concurrency throttle) instead of
  calling `perplexity_structured` directly. The live run lost all three
  frameworks for two holdings to 429s; the wrapper already existed and was
  simply not called. Attempts capped at 3 to stay inside the holding budget.
- The deep-analysis crew can no longer author `strategic_analysis` it was never
  asked for — the field is gone from the crew's output schema. Citation density
  (0 markers vs 38–82) proved the LLM was filling it from the schema whenever
  Perplexity failed.
- Value-weighted coverage is computed from real holdings and duplicate tickers
  are summed rather than collapsed; an all-`None` `StrategicAnalysis` counts as
  no evidence, not as full coverage. Coverage identity is enforced in the
  schema, not trusted from callers.
- A failed posture synthesis is now visible to the reader instead of silently
  rendering as a confident empty result.
- Crew circuit breaker reworked: timeouts no longer open it, queued holdings
  wait out the cooldown instead of failing immediately, and the recovery
  timeout is configurable via `FINWIZ_CIRCUIT_BREAKER_RECOVERY`.
- `_coerce_str_list` no longer silently discards non-list data.
- Trust-banner states now have distinct CSS rules; `.verdict` is styled.

### Changed

- `FINWIZ_PARALLEL_LIMIT` default 10 → 4, to keep per-holding retry budgets
  inside their timeout headroom.
- Strategic fields are capped in the schema, so an over-long model response is
  clamped rather than lost.
- `vulture` added as a pre-commit hook; `tests/conftest.py` now isolates
  `PERPLEXITY_API_KEY` and friends so a developer `.env` cannot make a test
  pass that would fail in CI.

## [5.12.0] - 2026-08-16

Pipeline coverage pass (PR #130) + repository hygiene. 16 tasks, 39 commits,
whole-branch review and five rounds of CodeRabbit triage. Test suite 4802 →
4924 passing.

**Not yet validated against a live run.** The coverage claim below is backed by
unit tests and code review, not by a `crewai flow kickoff` against real market
data.

### Added

- Perplexity retry wrapper with exponential backoff and a concurrency cap. The
  throttle is a `threading.BoundedSemaphore`, not an `asyncio.Semaphore`:
  production gives each holding its own event loop (one holding per
  `ThreadPoolExecutor` worker) and an asyncio primitive binds to the first loop
  that contends on it — which silently dropped 5 of 10 holdings and deadlocked a
  worker, with no rate limit involved.
- Volatility is derived from real price history in the technical fallback,
  before the critical-field gate, so a recoverable holding is no longer refused
  for a field the pipeline already had the inputs to compute.
- `output/discovery/scored_*.json` persists the full scored candidate list
  *before* filtering, so a zero-opportunity run is auditable rather than opaque.
- Minimum universe size (50) with an explicit shortfall log.

### Fixed

- Fact-pack unavailability is classified transient, so the declared retry
  actually runs; the stale-cache window widened to 90 days so an older fact pack
  can rescue a rate-limited run.
- A successful discovery run no longer renders as "No A+ opportunities
  identified". Three layered extraction seams, each only visible once the
  previous was fixed: the `opportunities` key was not accepted as a candidate
  container, `ticker` was not accepted as a `symbol` fallback, and absent
  `cost_metrics.ter` / `market_cap_usd` were read as zeros.
- A malformed candidate no longer zeroes its whole asset class — the `try` moved
  from the extraction loop to the individual candidate.
- Percent-scaled volatility is normalized rather than rejected as absurd;
  non-finite values (`NaN`, `inf`) are refused. A fabricated `0.0` previously
  defeated three defenses in sequence and scored an unanalysable holding as the
  safest in the portfolio.
- Percent-scaled `max_drawdown` no longer leaks into the risk scorer.
- Technical, backtest, and performance analysis are isolated, so one failure no
  longer drops the entire payload.
- Cache metadata is snapshotted before serialization (`default=str`): the
  C-accelerated JSON encoder does not raise on mid-serialize mutation, it
  silently writes inconsistent output.
- Seed-ETF override is honored for ETFs; ticker hygiene applied to the mined
  universe.
- A refused holding is no longer persisted as `C` / `0.5` / `HOLD`. When an
  upstream stage failed, the pipeline returned a bare
  `EnrichedAnalysis.model_construct()`, which took the schema defaults and wrote
  them to `{TICKER}_enriched.json` — the artifact the report and every
  downstream consumer read. A holding the pipeline had explicitly refused was
  therefore recorded as a confident middling hold, with `ticker: ""` and both
  analysis sections `null`, while the `DeepAnalysisResult` beside it correctly
  said `N/A` / `0.0` / `WAIT`. The refusal is now built explicitly and carries
  the upstream failure reason, and the schema's own defaults are a refusal
  (`N/A` / `0.0` / `WAIT`) so a forgotten field can never again read as a
  recommendation. Found by inspecting the 2026-08-16 run, where 24 holdings
  were each written out as C/HOLD.
- README badges: the CI badge pointed at a `quality.yml` workflow that does not
  exist, Python was listed as 3.12 against a `>=3.13,<3.14` floor, coverage was
  a stale hand-written 72%, and the MIT badge linked to a `LICENSE` file that
  was never committed.

### Removed

- Hardcoded A+ fabrication in the ETF, stock, and crypto analyzers. A failed
  newcomer discovery now returns `method: "newcomer_discovery_failed"` with an
  `error` key instead of inventing opportunities.
- `discovery_latest.json` dead template mapping.
- 31 obsolete documentation files, including the `investment_discovery/` and
  `portfolio_rebalancing/` trees, with mkdocs nav and inbound links repaired.

### Added (packaging)

- `LICENSE` (MIT) and the corresponding `license` / `license-files` metadata in
  `pyproject.toml`. Both were missing despite the README advertising MIT since
  the first release.

### Known limitations

Three of these were found by inspecting a live `crewai flow kickoff` on
2026-08-16. That run executed a pre-merge build, so it did not exercise the
fixes above — but the defects below were confirmed against the merged source
and are live in this release.

- **A Perplexity failure discards completed Python work.** When `fact_pack`
  fails, `stages/__init__.py` short-circuits the whole holding to pending, even
  though `collect` and `quantify` had already succeeded. In the observed run 24
  of 61 holdings were lost this way while their deterministic scoring was
  already done. This inverts AI Minimalism: the $0 deterministic half is held
  hostage by the flaky AI half. The fix is to emit a partial verdict carrying
  the quantitative scores with the qualitative section marked unavailable.
- **The orchestrator counts placeholders as analyses**, logging
  `Deep analysis complete: 64/64 holdings analyzed` when 27 were pending
  placeholders.
- **Perplexity transport errors log an empty message**
  (`Perplexity transport error for _FactPackRaw:`), so a failing run gives no
  indication of why.
- Discovery still surfaces few or no opportunities. `composite_score =
  standalone_factor × portfolio_fit` uses fit as a full-range multiplier, but
  fit's practical ceiling is ~0.75 (its diversification term is `1 − max_corr`,
  and cross-asset correlation is rarely below 0.3). Every candidate is therefore
  deflated ~25% before any gate: a +30% six-month performer in an unheld sector
  at 0.70 correlation scores 0.579 and is dropped as grade D. Task 13 recalibrated
  `factor`; the composition itself is an open `portfolio_fit_scorer` design
  question.

## [5.11.0] - 2026-08-10

Dependency and supply-chain maintenance. Released without a changelog entry or
a `pyproject.toml` version bump; recorded here retroactively.

### Fixed

- 10 Dependabot alerts cleared across two passes (GitPython 3.1.58,
  cryptography, lxml) plus a full `uv.lock` upgrade.
- Dockerfile installs `git` so the `crewai-custom-tools` git dependency
  resolves; base image names fully qualified for Podman.

### Changed

- Dependency floors raised: crewai >=1.15.12, pandas >=3.0.5, numpy >=2.5.1,
  scipy >=1.18.0, litellm >=1.94.1, aiohttp >=3.14.3, ta-lib >=0.7.1,
  quantlib >=1.43, gnews >=0.8.2, pymdown-extensions >=11.0.1, and the
  langchain-core / pyportfolioopt / mypy / faker / types-requests /
  scipy-stubs / cyclonedx-bom dev floors.
- Dependabot auto-merge uses rebase instead of squash.

## [5.10.0] - 2026-07-16

Deep-analysis latency pass (PR #100) + post-migration documentation cleanup (PR #101).

### Added

- `LLM_REASONING_EFFORT` (default `low`, values `low|medium|high|none`): reasoning
  effort is now explicitly pinned on every LLM construction instead of inherited
  from provider defaults — hybrid-reasoning models (glm-5.2, qwen3.7) no longer
  spend uncontrolled thinking tokens on qualitative-synthesis calls. Sent via
  OpenRouter's `reasoning` passthrough; `none` sends nothing; non-OpenRouter
  routes untouched.
- JSON repair now fixes the duplicated-leading-brace pattern some LLMs emit
  (`{` newline `{…`), turning previously unrepairable full-call retries into
  instant repairs.
- `docs/development/dependencies.md` documents the centralized-tools package:
  git-tag pin, wave→release mapping, and the local `[tool.uv.sources]`
  co-development override.

### Fixed

- mkdocs nav pointed the three Investment Discovery entries at placeholder
  stubs while the real guides sat outside the nav — repointed, stubs deleted,
  dangling cross-links fixed.
- 60 stale documentation references from the tool-centralization migration
  (dead feature-flag names, deleted module paths, tools misattributed to
  finwiz that now live in crewai-custom-tools).

### Removed

- Dead `_get_thinking_params()`/`THINKING_CAPABLE_MODELS` subsystem
  (superseded by `LLM_REASONING_EFFORT`).

## [5.9.0] - 2026-07-15

Tool centralization: all reusable tools now come from
[crewai-custom-tools](https://github.com/fjacquet/crewai-custom-tools) v0.6.0
(git-tag pin). Delivered as four waves (PRs #97, #98, #99); full acceptance
`crewai flow kickoff` compared against the 5.8.0 baseline — structural parity,
zero tool-related failures.

### Changed

- Yahoo Finance ×5, Perplexity ×2, AlphaVantage, TwelveData ×2, Kraken,
  ChartImg, ticker validation, Enhanced ETF/Crypto/SEC, DeFi (now real
  DeFiLlama), sentiment, risk scoring, file tools, valuation, ETF analysis,
  compliance, position sizing, price targets, and the A+ grading/screening
  cluster now delegate to the central package (thin wrappers where finwiz
  enrichment is preserved).
- Rate limiting now uses the central bounded token-bucket registry
  (`asyncio.to_thread` at async call sites); API-key fail-fast uses central
  `require_api_key`.
- Crew task prose updated to real tool names and 0-5 risk scale notes.

### Removed

- Local rate-limiter stack, `api_decorators`, `api_key_validation`, the no-op
  LLM retry chain (`crewai_retry_patch`, `llm_retry`), np.random placeholder
  tools (Optimization, RiskAssessment), dead `chart_analyzer`/`charts/`,
  `twelve_data/` chain, `freshness_validated_tool`, orphaned schemas/endpoints,
  the dead `alpha_vantage_rate_limit` config chain, and `aiolimiter` —
  roughly 7,000 lines net deleted across the waves.

### Fixed

- `composite_score` no longer collapses to 0.5 on the detailed scoring path
  (fixed upstream in central with regression tests).
- Perplexity `search_recency` filter is now actually applied upstream.
- ETF holdings retrieval no longer calls nonexistent yfinance APIs.
- `enable_rate_limiting=False` now genuinely disables batch throttling.
- Crypto/AlphaVantage enrichment no longer renders literal "None" for
  present-but-null fields.

### Security

- Dependency floors bumped (mypy 2.2.0, ruff 0.15.20, litellm 1.92.0,
  grpcio, filelock and others) with lockfile refresh; harden-runner added to CI.

## [5.8.0] - 2026-06-30

### Added

- **Python 3.13 support** — migrated runtime, CI, and the Docker image
  (`python:3.12-slim` → `python:3.13-slim`; all GitHub Actions workflows;
  `pyproject.toml` `requires-python`/ruff/mypy targets). Python 3.12 is no
  longer supported.
- **A 7-day dependency cooldown** (`exclude-newer` in `[tool.uv]`) for
  transitive packages, so a newly published — and potentially compromised or
  unstable — release has time to be caught before it silently lands in the
  lockfile. Direct dependencies are exempted, since their floors are already
  bumped explicitly in reviewed commits.

### Fixed

- **crewai LLM calls crashing with `TypeError: Completions.parse() got an
  unexpected keyword argument 'drop_params'`** on natively-routed models,
  including `openrouter/*` (via `OpenAICompatibleCompletion`, which subclasses
  crewai's native OpenAI provider without overriding its param-prep logic).
  `drop_params=True` was forwarded straight into the OpenAI SDK call; removed
  it from `get_configured_llm()` — it was also redundant on the litellm-routed
  path, where crewai already forces `litellm.drop_params = True` globally.
- **`FinwizFlow.__init__` silently discarding state** assigned before
  `super().__init__()` — pydantic's `BaseModel.__init__` replaces
  `self.__dict__` wholesale during validation, so the parent constructor must
  run first.
- **`RateLimiter` tests patching the wrong target** — `AsyncLimiter` uses
  `__slots__`, so `acquire()` must be patched on the class, not a per-instance
  attribute.
- **mypy error in `data_validators.py`** (`numpy.signedinteger` vs `int`),
  surfaced now that mypy resolves cleanly under the 3.13 interpreter.

### Removed

- **Unused `safety` dev dependency.** Never wired into any Makefile target or
  CI workflow — CVE scanning is already covered by `pip-audit` (`make audit`)
  and `osv-scanner` (`make vuln`, CI-gated), SAST by `semgrep`
  (`make security`). Dropped 10 packages total (`nltk`, `safety`,
  `safety-schemas`, `authlib`, `dparse`, `joserfc`, `marshmallow`,
  `ruamel-yaml`, `tomlkit`, `truststore`) — this also closes the only
  still-open Dependabot advisory with no upstream fix (path traversal in
  `nltk.data.load()`).

### Security

- Routine dependency floor bumps via Dependabot (openai, hypothesis,
  mkdocs-material, pre-commit, types-pyyaml, pytest-xdist, scipy-stubs,
  actions/checkout, pandas-stubs, cyclonedx-bom, pytest-cov, beautifulsoup4)
  plus two bulk lockfile re-resolutions.

## [5.7.0] - 2026-06-11

The three-pass codebase simplification (Delete → Merge → Decompose), ~42,000
lines removed across PRs #64, #65, and #66 with permanent guardrails so
complexity cannot silently regrow. Every commit passed spec-compliance plus
adversarial quality review; each pass was validated by a production flow run.

### Removed

- **Pass 1 (Delete, −32.7k lines):** dead notification service, unused
  `examples/` demos, the orphaned `portfolio_review_enhanced`/
  `portfolio_review_html` report chain, ~45 orphaned `scripts/` (54 → 13,
  keep-list verified against Makefile/CI/pre-commit), 61 doc pages
  (meta-docs, historical fix logs, auto-generated placeholder stubs that were
  live in the published nav), 8 never-queried feature flags, and
  vulture-confirmed dead functions.
- **Pass 2 (Merge, −7.2k lines):** three stub tools whose `_run` only returned
  "use the other tool" messages, the orphaned analyzer cluster
  (`sentiment_analyzer`, `technical_analyzer` + algorithms/patterns/models),
  the enhanced sentiment tool and its private helpers (sentiment unified on
  `StandardizedSentimentAnalysisTool` — one methodology for crews and deep
  analysis), the self-validating feature-flag loop, and the write-only
  `GradeInfo.css_class` field.

### Added

- **Build guardrails (Pass 3):** cyclomatic-complexity (C901, max 10) and
  statement-count (PLR0915) gates with a shrink-only grandfather list;
  vulture dead-code gate; pylint duplicate-code gate (37-line clean baseline)
  — all real failing gates in `make check`/`make all` AND CI.
- **Network isolation for unit tests:** a pytest-socket guard blocks all
  remote access in `make test` (integration tests exempt); 16 silently
  leaking tests were caught and mocked at the seam, roughly halving suite
  wall-clock. Remote access must be mocked — the guard enforces it.
- Shared `json_ok`/`json_error` tool-response envelopes (`tools/run_helpers`),
  a `create_report_jinja_env` factory, and `BaseReportGenerator`
  `_apply_common_defaults()` deduplicating five report generators.

### Changed

- **Pass 3 decomposition (functional core / imperative shell):** ~870 lines of
  pure CSS/JS moved from Python strings to `reporting/assets/` files
  (byte-identical, APIs unchanged); `get_integrated_data_context` (236 lines,
  the repo's worst complexity offender) decomposed to a thin orchestrator over
  module-level loaders; `run_deep_analysis_concurrent`'s nested closures
  hoisted to typed module-level helpers.
- Deep-analysis sentiment now uses the standardized rule-based scorer (same
  −1..1 scale; values shift; collector output contract unchanged).
- Docs ground-truthed: the phantom `finwiz.utils.*` namespace retired
  (14 modules repointed with execution-verified imports), fictional API
  reference pages removed, feature-flag docs rewritten to the surviving API.

### Fixed

- **Layered-timeout collision that discarded computed analyses.** The inner
  crew timeout and outer per-holding timeout both read
  `FINWIZ_HOLDING_TIMEOUT`, so when an LLM call hung, the qualify retry could
  never complete before the holding was discarded — quantitative scores
  included. Crew attempts now have their own budget (`FINWIZ_CREW_TIMEOUT`,
  default 600 s) and the holding timeout auto-raises to crew + 300 s headroom.
- `backtesting_summary` was unconditionally `None` (a flag never set since
  inception) — report-crew context now receives real aggregate summaries.
- `AttributeError` crash path when a portfolio review is marked available but
  empty is now guarded.
- GitHub Actions context-injection vector in `quality.yml` (interpolations in
  `run:` blocks) fixed via quoted `env:` indirection.
- `make html-reports`/`html-convert` had been crashing on a stale import.

## [5.6.0] - 2026-06-09

### Added

- **EUR-weighted portfolio allocation from a CSV `Quantity` column.** Each holding
  can now carry a position `Quantity`; FinWiz values it in its native currency via
  the price API, converts to a EUR base via a live yfinance FX provider (per-run
  cache; `GBp`/`GBX` pence handled with a single ÷100), and stamps
  `quantity / native_currency / native_value / eur_value / weight` plus a
  portfolio-level `total_value_eur` onto the review. 100% deterministic Python
  (`scoring/portfolio_valuation.py`, injected `price_fn`/`fx_fn`); graceful
  degradation — missing quantity/price/FX leaves a `None` weight and never crashes,
  and the EUR total is computed over priced holdings only. New `make fix-currencies`
  rewrites the CSV `Currency` column from the authoritative price API (explicit,
  atomic, idempotent; never on a normal run).
- **Allocation surfaced in the portfolio review report** — a total-value hero,
  weight-sorted breakdown with weight bars, and `Poids` / `Valeur (€)` columns in
  the holdings table. Degrades to a guidance note when no quantities are set.

### Changed

- **Modern-fintech redesign of the portfolio review report.** Replaced the
  purple-gradient / blue-table look with a restrained white-card system on a cool
  off-white background, a single emerald accent, light small-caps table headers,
  tabular numerics, and refined badges. Light + dark mode; existing section classes
  restyled coherently.

## [5.5.1] - 2026-06-08

### Changed

- **Faster default test runs (~7min → ~3min, 2.4x).** Coverage instrumentation
  was moved out of pytest `addopts` (it added a ~7-11x tax to every run); the
  fast default `make test` runs without it (`-q`), while coverage + the 65% gate
  run via `make coverage` / `make coverage-check` (CI now uses the latter).
  Four discovery "import-error" unit tests that hit the live yfinance network
  (~135s) now mock the universe provider. Added a `make test-verbose` target.
  (pytest-xdist parallelization is a deferred follow-up — the suite has latent
  test-isolation issues, e.g. a `ConfigurationManager` singleton reading the
  real environment, that must be fixed first.)
- **Parallel test runs (pytest-xdist).** Added an autouse isolation fixture
  (`tests/conftest.py`) that clears config-driving env vars and resets cached
  config singletons (configuration manager, settings, resilience, feature flags,
  token monitor) before every test — making the suite reorder-safe. This also
  fixes a latent order-dependent leak where a config test could read — and print
  on failure — the developer's real `.env` API keys. The fixture's own overhead
  is negligible. `make test` and the CI coverage gate now run with
  `-n auto --dist=loadscope`.
- **Default unit run is now network-free and deterministic (~3 min → ~1m53s).**
  Profiling showed the default suite was dominated — and made wildly
  time-variable — by ~18 deep-analysis orchestrator "unit" tests that made real
  network calls (Alpha Vantage / yfinance via the macro-snapshot and
  batch-prefetch paths) wrapped in retry/backoff. These are now marked
  `@pytest.mark.integration`, so `make test` (`-m "not integration"`) excludes
  them and runs CPU-bound at ~1m53s on a 10-core machine (was ~3 min and
  network-variable); they still run in the integration job. Pure-logic tests in
  those files stay in the fast unit run. Fully mocking the orchestrator data
  layer to return them to the unit suite is a possible future refinement.

## [5.5.0] - 2026-06-07

### Changed

- **Leaner dependency tree.** Removed `fastapi` (unused REST module deleted),
  `langchain-community` (dead `sec_tool.py` deleted), `unstructured` (replaced
  with `beautifulsoup4`), `langchain-text-splitters` (replaced with a local
  chunker), and `sec-api` (optional, EDGAR-direct path covers it). Drops their
  large transitive trees (faiss, nltk, lxml, starlette-via-fastapi, …).

### Security

- **Official SBOM + CVE gate.** New `supply-chain` CI workflow emits a
  CycloneDX SBOM (attached to releases); a dedicated `osv-scanner` PR workflow
  gates merges on newly-introduced advisories. Accepted advisories are recorded
  in `osv-scanner.toml` (currently chromadb `GHSA-f4j7-r4q5-qw2c`, server-only,
  no fix). Local parity via `make sbom` / `make audit`.
- **Cleared transitive CVEs in `pyjwt`** — bumped to `>=2.13.0`
  (PYSEC-2026-175/177/178/179), surfaced by the new CVE gate.
- **Restored shadowed dev security tooling** — `bandit`, `safety`, and
  `pip-audit` were declared in a shadowed `dependency-groups.dev` block and
  never installed; consolidated so they are active again.

## [5.4.1] - 2026-06-07

### Security

- **Patched 15 Dependabot advisories** by raising dependency floors: litellm
  `>=1.83.10`, langchain-core `>=1.3.3`, aiohttp `>=3.14.0`, plus transitive
  security floors via `[tool.uv] constraint-dependencies` (urllib3 `>=2.7.0`,
  idna `>=3.15`, GitPython `>=3.1.50`, langchain-classic `>=1.0.7`, starlette
  `>=1.0.1`, uv `>=0.11.15`) and pymdown-extensions `>=10.21.3` (docs).
- **chromadb (GHSA-f4j7-r4q5-qw2c)** has no patched release and is a transitive
  dependency of crewai core; the vulnerability is in ChromaDB's server, which
  FinWiz never runs (in-process memory only). Tracked as not-affected.

### Changed

- **Leaner dependency tree (-18 packages).** Dropped the `crewai[google-genai]`
  extra (Gemini is used via OpenRouter/litellm, which doesn't need Google's
  native SDK) and the `crewai[tools]` extra. The only tools FinWiz used from
  `crewai-tools` were `FileReadTool`/`DirectoryReadTool`; these are now
  self-contained in `finwiz.tools.file_tools` (behaviour-faithful, incl. runtime
  path override). Removed pyarrow, lancedb, pymupdf, docker, python-docx, pytube,
  youtube-transcript-api, google-genai, and more. `chromadb` remains (crewai core).

## [5.4.0] - 2026-06-07

### Fixed

- **Discovery no longer emits weak (D/F) opportunities** -- the
  portfolio-aware discovery path skipped the actionable-grade filter, so the
  `a_plus_*`/`consolidated_discovery` outputs filled with F/D candidates (and
  zero A+). `NewcomerDiscoveryPipeline.discover()` now applies
  `_filter_actionable()` on both the portfolio-aware and legacy paths; wide
  recall still happens inside scoring, but the surfaced list excludes noise.
  See `src/finwiz/scoring/discovery/pipeline.py`.
- **AI qualitative analysis no longer silently falls back to Python-only** --
  `validate_ai_output_with_retry` was called with no `retry_callback`, so any
  crew output that failed structured parsing logged a misleading double-ERROR
  and dropped to Python-only (32 holdings last run). A real `retry_callback`
  now re-runs the deep-analysis crew once with explicit JSON format
  instructions (`{retry_guidance}`) before falling back. The no-callback path
  logs a single WARNING instead of two ERRORs.
- **Stale/renamed crypto tickers no longer spam yfinance errors** -- new
  `discovery/ticker_hygiene.py` centralizes renames (`MATIC`->`POL`,
  `FTM`->`S`) and non-tradable exclusions (`XTSLA`), applied at
  `to_yfinance_symbol` and the `get_returns`/`get_sectors` fetch boundaries.

### Changed

- **Honest LLM cost summary** -- the end-of-run summary reported "No LLM calls
  made" even when the deep-analysis crew ran (CrewAI clobbers
  `litellm.callbacks`, so our callback never fired). Cost/tokens are now
  recorded from CrewAI's authoritative `CrewOutput.token_usage` at the
  `execute_crew_with_timeout` chokepoint via `record_usage()`. An unmeasured
  run says so plainly; dollar amounts are labelled estimates; unpriced models
  show "cost n/a" instead of a false $0.
- **Reduced log noise** -- downgraded ~500 by-design fallback WARNINGs to
  DEBUG (fact-pack truncation, defaulted-field metrics, news-source waterfall,
  SEC CIK misses for non-US tickers).

## [5.3.0] - 2026-05-03

### Added

- **Tactical price targets and sell-level floors per holding (ADR-011)** --
  Per-holding `PriceTargets` (buy/sell primary + secondary) computed from
  price history, support/resistance, ATR floors, and asset-class-specific
  caps (25% stocks/ETFs, 40% crypto). Surfaced in HTML report rationale.
  See `src/finwiz/quantitative/tactical_pricing.py` and PR #38.

### Fixed

- **Deep analysis cascade for 2026-04-28 across 3 workstreams** -- repaired
  cascade failure that propagated through the analysis pipeline. See PR #28.
- **Test suite robust to weekend run dates** -- `pd.bdate_range(end=Sunday,
  periods=N)` returns `N-1` business days because pandas drops a period
  when end is non-business. Affected `test_quantify_price_targets.py` (3
  tests) and `test_tactical_pricing.py` (15 tests). Snap end to the most
  recent business day via `BDay(0).rollback` before calling `bdate_range`.

### Changed

- **Dependabot enabled** for weekly dependency updates (PR #29).
- **Dependency bumps:** fastapi, beautifulsoup4, pytest-mock, pandas-stubs,
  scipy-stubs, plus CI actions (checkout, setup-uv, upload-pages-artifact).
- **Task Master AI integration removed** -- never used in practice; deleted
  `AGENTS.md`, `docs/setup/CLAUDE_007_TASKMASTER_SETUP.md`, and local-only
  `.vscode/mcp.json` / `amp.mcpServers` settings.
- **AGENTS.md/CLAUDE.md deduplication** -- removed duplicated grepai and
  code-review-graph sections (CLAUDE.md is single source of truth).

## [5.2.0] - 2026-04-28

### Added

- **Grounded qualitative analysis (v5.2 trust spine extension)** -- New
  `fact_pack` pipeline stage runs between quantify and qualify, fetches
  verified corporate facts from Perplexity (one structured call per holding),
  caches them for 7 days, and injects them into every qualitative prompt as
  the authoritative source. The qualify task template treats the fact pack as
  ground truth -- anti-hallucination is now structural, not advisory. The
  DELL/VMware class is fixed at the root: a fact pack carrying "Divested
  VMware November 2021" overrides the AI's stale training data.
- **`FactPack` schema** at `src/finwiz/schemas/hybrid_analysis/fact_pack.py`
  with Python-derived `freshness` field (AI cannot lie about staleness --
  cross-checked by `model_validator`). Carries `corporate_structure`,
  `recent_events` (last 12 months), `leadership`, `confidence` (AI-rated),
  and `source_citations` (Perplexity URLs).
- **Provenance footer in HTML reports** -- Pill (green/neutral/amber by
  freshness) + numbered citation links rendered next to the rationale cell.
  Stale (>7 days) entries show amber pill with confidence rating, prompting
  the operator to refresh.
- **`scripts/invalidate_fact_pack.py` CLI** for forced cache refresh on
  real-world events (M&A, leadership change). Usage:
  `uv run python -m scripts.invalidate_fact_pack DELL` or `--all`.
- **Hardened DELL/VMware regression test** with 10-phrase forbidden library --
  catches wishy-washy hallucination ("Dell's VMware unit", "owns VMware",
  "VMware integration", etc.), not just literal matches.

### Changed

- **Version naming aligned with milestone codename.** This release jumps from
  `0.4.0` to `5.2.0` so the SemVer tag matches the internal milestone
  ("v5.2 -- Grounded Qualitative"). The `0.X` series ends with `0.4.0`. From
  this release forward, every artifact (pyproject, git tags, GitHub releases,
  ADRs, specs, plans) references `5.2.0`. The major jump is the deliberate
  signal that the trust-spine + fact-pack lineage is the new generation.
- **Per-task Perplexity verification budget reduced** in the qualitative
  crew prompt (`tasks.yaml`) from "max 2" to "max 1" -- the fact pack
  pre-loads the common verifications, so the per-task budget can shrink.
- **`_build_crew_inputs` accepts an optional `fact_pack` parameter** and
  injects 5 new keys into the prompt template (`corporate_structure`,
  `recent_events`, `leadership`, `fact_pack_freshness`,
  `fact_pack_confidence`).
- **Trust-spine invariant preserved.** The DEGRADED outcome whitelist stays
  `{"qualify"}` only -- the `fact_pack` stage emits OK or FAILED. Staleness
  is a payload field on `FactPack`, not a stage outcome state. Same
  user-visible signal (amber pill) without weakening the v5.1 structural
  invariant.

### Fixed

- **DELL/VMware hallucination class fixed at root.** v0.3.0 patched the
  symptom (date-anchored prompts + bounded Perplexity access). v5.2 fixes
  the cause: every qualitative call now grounds against a Perplexity-verified
  fact pack. Pinned by `tests/regression/test_dell_vmware.py` with a
  10-phrase forbidden library.

### Cost / latency note

First-run cost: 60 holdings x ~5 s Perplexity p95 = ~300 s wall-time worst case.
With existing parallelism (`FINWIZ_DEEP_ANALYSIS_PARALLEL_LIMIT=2`) net add is
~2.5 minutes to the first kickoff. Subsequent kickoffs hit the 7-day cache and
pay 0 s.

## [0.4.0] - 2026-04-28

### Added

- **Trust spine (v5.1, PR #24)** -- Typed `StageResult[T]` contract (OK / DEGRADED / FAILED discriminated union) on every pipeline stage. Silent failure is now structurally impossible: the type system forces every caller to handle all three variants. A holding with any FAILED stage is marked `AnalysePending` — no partial result is ever presented as complete.
- **`@stage` decorator** -- Wraps each stage function with per-unit timeout, configurable retry policy, and automatic `RunLedger` recording. Sync and async variants supported. Replaces the removed aggregate `asyncio.wait_for` pattern (which was the root cause of the v0.3.1 bug).
- **`RunLedger` JSONL artifact** -- Written to `output/run_ledger/<run_id>.jsonl` with one entry per stage execution (ticker, stage name, status, duration_ms, error). Survives the process for replayable post-mortem analysis without re-running the flow.
- **`TrustBanner`** -- Four-state (green / amber / red / blocked) banner derived deterministically from `RunLedger` coverage at report time. `blocked` state carries the explicit warning "NE PAS prendre de décisions sur ce rapport" when coverage falls below threshold. No AI involved in banner computation.
- **AST static check** (`scripts/check_stage_contract.py`, `make check-stage-contract`) -- Parses source AST to forbid aggregate `asyncio.wait_for` patterns and flag stages returning bare values instead of `StageResult`. Wired into `make check`.
- **v0.3.0 trust-crisis regression test** -- `tests/regression/test_v030_silent_success.py` pins the silent-success class (0 analyses, fake "completed successfully" banner). Guards against reintroduction.
- **Hypothesis property tests** -- Invariant tests covering `StageResult` variance, `TrustBanner` derivation monotonicity, and `RunLedger` append-only semantics.

### Changed

- **`deep_analysis_pipeline.py` refactored from 1,209 → 99 lines** -- Stage logic extracted into 10 focused modules under `src/finwiz/analysis/stages/` (`collect`, `quantify`, `qualify`, `synthesize`, `emit`, plus private helpers `_ledger`, `_resilience`, `_qualify_fallbacks`, `_synthesize_helpers`, `_synthesize_options`). The pipeline file is now a thin orchestrator.
- **`qualify` emits DEGRADED on Python fallback** -- Previously, when the AI crew returned `None`, qualify silently substituted Python-derived values and emitted status `OK`. Now it emits `StageResult.DEGRADED`. This fixes the "Python fallback masquerading as AI insight" class from v0.3.0. Confidence propagates as `'low'` through synthesize → emit → HTML amber badge.
- **Orchestrator uses `RunLedger` view** -- The `DeepAnalysisOrchestrator` derives coverage counts and failure tracking from `RunLedger` data, replacing the manual `_failed_holdings` list. Single source of truth for what ran.
- **Phase 4 Investment Discovery runs unconditionally (PR #23)** -- The `INVESTMENT_DISCOVERY_ENABLED` kill switch has been removed. Discovery always runs because it is a core deliverable; opt-out via kill switch created the same class of silent-omission trust bug as the v0.3.0 `DEEP_PORTFOLIO_ANALYSIS` switch.

### Fixed

- **Any-stage FAILED short-circuits to AnalysePending** -- Previously a holding could pass through a FAILED stage and continue to emit a synthetic result. Now the first FAILED stage aborts the holding's pipeline and marks it `AnalysePending` in the report (amber, not a fabricated grade).
- **Per-unit timeouts only; aggregate `wait_for` banned** -- The `@stage` decorator applies timeouts at individual stage scope. The AST static check enforces this at CI time. Total runtime now scales naturally with N holdings (same fix as v0.3.1, now enforced structurally rather than just by removal).
- **`confidence='low'` propagates end-to-end** -- When qualify emits DEGRADED, `confidence='low'` flows through synthesize, through emit, and into the HTML renderer which shows the amber "Insight IA indisponible" badge. No code path was passing `None`-qualified data through as full-confidence output.

### Removed

- **`INVESTMENT_DISCOVERY_ENABLED` env var kill switch** -- Setting this variable is now a no-op. Discovery runs as part of every standard flow execution. `app_initializer.py` no longer reads or forwards this variable.

## [0.3.1] - 2026-04-27

### Fixed

- **Phase 3 lost successfully-completed work** -- The 1800s aggregate timeout
  (`GLOBAL_PHASE_TIMEOUT` / `FINWIZ_PHASE_TIMEOUT` env var) was wrapping the
  per-holding `asyncio.gather` and discarding every already-completed future
  when it fired. A run on 2026-04-27 had XRP-USD finish cleanly at 09:00:12
  (grade=D, rec=SELL, 92.3s) but its result was thrown away when the
  aggregate timeout fired 4½ minutes later. With 60+ holdings, an outer cap
  is the wrong abstraction — it punishes work that already succeeded when
  one slow ticker pushes total runtime over. **The aggregate timeout has
  been removed entirely.** `PER_HOLDING_TIMEOUT` (600s default,
  `FINWIZ_HOLDING_TIMEOUT`) remains the only safety cap; total runtime now
  scales naturally with N. The gather now uses `return_exceptions=True` so
  one holding's exception doesn't poison siblings.
- **Phase 3 runner crashes were silent** -- Codex P1 catch on PR #22:
  `run_deep_analysis_concurrent` exceptions (executor init, asyncio loop,
  config errors) used to be caught, logged, and the orchestrator returned
  `{"error": ...}` — letting the flow continue and report success. Now the
  orchestrator updates state then re-raises so the failure can never go
  silent. The `flows/orchestrator.py` try/except wrapper still ensures
  cost/cache summaries fire on the failure path.
- **Single source of truth for Phase 3 fail-loud** -- Removed the duplicate
  fail-loud check in `flows/orchestrator.py:run_sequential_workflow` (the
  v0.3.0 location wasn't on every flow code path). The orchestrator now
  raises `RuntimeError` directly on 0 results — independent of which flow
  path called it.

## [0.3.0] - 2026-04-27

### Fixed

- **Deep analysis silent-failure → trust crisis (DELL B+ → D panic)** -- A portfolio kickoff produced 0 deep analyses for 62 of 63 holdings yet reported `"✅ FinWiz analysis workflow completed successfully"`. The hidden `DEEP_PORTFOLIO_ANALYSIS` env-var kill switch defaulted to `"false"` and silently no-op'd Phase 3, then the placeholder `grade="D"` / `composite_score=0.6` from `decisions.py` rendered as a real verdict in the report. Three layers of fixes: (1) DELETED the kill switch — deep analysis ALWAYS runs because financial trust requires it; (2) honest success accounting via `_failed_holdings` tracker + `deep_analysis_coverage` tuple on `FinwizState`, plus flow-level `RuntimeError` when 0 analyses produced for N>0 holdings; (3) reporting layer truthfully renders unanalyzed holdings as `⏳ Analyse en attente` (new `Grade="N/A"` literal) with `composite_score` reset to 0.0 so downstream consumers don't see fabricated 0.6.
- **Coverage banner on the executive summary** -- New green/amber/red banner showing actual `analyzed/total` ratio. Red includes the explicit warning **"NE PAS prendre de décisions sur ce rapport"** when 0 holdings analyzed. Average portfolio score now ignores N/A holdings so a 1/63 kickoff can't fabricate a portfolio-wide score from placeholder noise.
- **Date-anchored AI prompts** -- Every AI prompt (CrewAI deep_qualitative_analysis_task + the four Perplexity strategic prompts in `analysis/strategic_research.py`) now opens with the current date in long French form (e.g. `26 avril 2026`). The model is explicitly told that its training data may be outdated for corporate structure (acquisitions, divestitures, partnerships) and that "récent" means the 12 months preceding `{current_date}`. Resolves the DELL-still-owns-VMware class of hallucination (Dell sold VMware in November 2021).
- **OpenRouter mid-stream drops** -- Set `litellm.num_retries=3` at module import time in `config/llm/llm_config.py`. CrewAI's `LLM(...)` constructor doesn't expose num_retries (verified), so the litellm module-level global is the only working hook. Catches `httpcore.RemoteProtocolError` / "incomplete chunked read" / `APIError` 502/503/504 with built-in exponential backoff. Tunable via `LLM_NUM_RETRIES` env var (default: 3, with defensive parse for empty/garbage values).

### Changed

- **Qualitative crew now has bounded Perplexity access** -- `asset_analyst` in `crews/deep_analysis/` was running in zero-tool mode, which left it relying on training memory for corporate facts (cause of the DELL/VMware hallucination). Added `PerplexitySearchTool` with strict in-prompt caps: max 2 calls per holding, reserved for material facts (current corporate structure, recent leadership changes, major events in last 12 months), forbidden for already-provided Python data (scores/metrics). Web search wins over model memory whenever they conflict. Token-overflow risk mitigated by the call cap.

### Removed

- **Dependency cleanup** -- Dropped 16 unused runtime packages and 2 redundant wrappers from `pyproject.toml`. Removed: `firecrawl-py`, `serpapi`, `tavily-python` (no tool actually imported them), `supabase`, `asyncpg` (no persistence layer wired), `qdrant-client`, `faiss-cpu`, `sec-edgar-downloader`, `eod`, `perplexityai`, `quandl`, `statsmodels`, `trio`, `rumdl`. Redundant wrappers: `dotenv` (duplicate of `python-dotenv`), `bs4` (duplicate of `beautifulsoup4`). `uv.lock` shrank by ~250 lines / 35 packages including transitive trees.
- **`FIRECRAWL_API_KEY` env var** -- The `Firecrawl` `APIKeyConfig` entry, validation rule, and sanitizer entry were removed alongside the `firecrawl-py` package. Setting the env var is now a no-op. Documentation updated in `USER_GUIDE.md`, `setup_environment.md`, `tutorials/USER_GUIDE.md`, and `tutorials/getting_started.md`.

### Changed

- **Dev/docs dependency reorganization** -- Moved `ruff`, `pytest-asyncio`, and the five `mkdocs*` packages out of `[project.dependencies]` into the `[dependency-groups]` `dev` and `docs` blocks where they belong. Runtime `uv sync` no longer installs lint/test/docs tooling.

### Added

- **Options-implied scenario probabilities** -- Scenario probability bars (bull/base/bear) are now derived from market-implied data via Black-Scholes N(d₂) applied to yfinance options chains. Picks the expiry closest to 90 days, interpolates IV at +20% (bull) and -15% (bear) strikes. Fallback chain: options-implied → AI-provided → Python composite-score formula. Crypto and niche ETFs without liquid options use the Python fallback. Configurable via `RISK_FREE_RATE` env var (default: 0.045).
- **Recommendation conflict notice** -- When Python quantitative score and AI qualitative recommendation disagree, an amber warning box is shown in the HTML report (Python still wins; conflict is surfaced for transparency).
- **Python-computed scenario probabilities fallback** -- When AI omits `scenario_probabilities`, Python derives them from `composite_score` and `risk_score` (deterministic, $0), preventing "non disponible" display in scenario cards.

### Changed

- **Token optimization (ADR-007)** -- Pruned ~10K tokens of YAML boilerplate across all 7 crews: removed 33 redundant JSON OUTPUT blocks, 11 ANTI-HALLUCINATION blocks, 8 "Read schema" instructions, and compressed 25+ agent backstories to ~15 words each
- **LLM max_tokens caps** -- Added response length limits per model type (standard: 2048, mini: 1024, manager: 1024, planning: 2048, baseline: 4096) to prevent unbounded output; configurable via `LLM_MAX_TOKENS` env var
- **Deep analysis max_tokens** -- Increased to 4096 to accommodate structured JSON output requiring 1500-2000 words; further raised to 6144 to reduce token-pressure truncation of `investment_synthesis` prose
- **QualitativeInsights field ordering** -- `investment_synthesis` moved to first position in schema so LLM fills the most user-visible section before token budget runs out (zero-cost change, transparent to all callers)

### Fixed

- **risk_factors schema** -- Added field_validator to `SecAnalysisInsights` to coerce LLM dict responses (`{'risk': '...', 'severity': '...'}`) to plain strings, preventing Pydantic validation failures
- **LLM cache key** -- Include `max_tokens` in cache key to prevent callers with different token limits from receiving the wrong cached instance

### Added

- **Pre-call token guard** -- LiteLLM callback now logs error when estimated prompt tokens exceed configurable `MAX_PROMPT_TOKENS` threshold (default: 100K)
- **CrewAI usage_metrics logging** -- Token consumption per crew logged after each execution for cost visibility
- **ADR-007** -- Token Consumption Optimization architecture decision record

## [0.2.0] - 2026-03-29

### Added

- **MacroScorer**: New component scorer wiring macro-economic data into the composite scoring pipeline (40% fundamental, 30% technical, 30% risk)
- **Sentiment & Macro report sections**: Wire sentiment summary, macro dashboard, and economic calendar sections into the per-holding enriched analysis report
- **EconomicCalendar schemas**: New `EconomicCalendar` Pydantic models and adapter with feature-flag guard
- **Report enrichment pipeline**: Persist `sentiment_summary` in enriched JSON; add macro overlay and calendar section generators
- **Per-holding sentiment rendering**: Dedicated sentiment section in deep analysis HTML report
- Comprehensive CLAUDE.md documentation for all 12 major subfolders (crews, flows, tools, schemas, quantitative, orchestrators, reporting, utils, data, integration, scoring, validation)

### Changed

- **Major Refactoring** — Split 13 large files (600–1682 lines) into 40+ focused modules
  - `deep_analysis_orchestrator.py` (1,682 → 4 modules): data_collector, executor, processor
  - `deep_analysis_scorer.py` (1,178 → 3 modules): score_result_builder, crew_export_generator
  - `hybrid_analysis_flow.py` (1,042 → 3 modules): data_collector, synthesizer
  - `quantitative_analysis_tool.py` (649 → 5 modules): technical, backtesting, performance analyzers
  - `report_consolidator.py` (646 → 3 modules): export_loaders, html_collector
  - `schemas/quantitative/models.py` (643 → 7 domain files): backtesting, data, enums, portfolio, risk, screening, technical
  - `supabase/client.py` (641 → 6 modules): config, health, metrics, operations, pool
  - `registry_manager.py` (624 → 5 modules): models, data_retrieval, execution, storage
  - `flow_state.py` (620 → 4 modules): models, analysis, utils
- Applied functional programming patterns (list comprehensions, itertools, operator module)
- Centralized exception hierarchy in `exceptions/` module
- Circuit breaker now configurable via `ResilienceConfig`
- Holding analysis timeout increased to 600 s to accommodate deep analysis workloads
- Upgraded all dependencies (`uv.lock`)

### Fixed

- **CI: memory constraint test** — Mock `peak_memory` so `test_should_validate_memory_constraints_when_within_limit` is deterministic and no longer fails on loaded CI runners (#11)
- **CI: notification quiet-hours test** — Mock quiet-hours logic to prevent timezone-dependent failures in CI (#10)
- Force-exit after flow completion to prevent thread-pool hang on process exit
- ROE validation relaxed; `beta=1.0` accepted; NaN guarded in backtesting calculations
- `data_extractor.py`: Fallback to `final_grade`/`final_score` when AI crews emit those keys instead of `grade`/`composite_score`
- `python_report_generator.py`: Handle `None` grade to prevent `'NoneType' has no attribute 'lower'` error
- Dead code: Prefixed 8 unused parameters with underscore (vulture 100% confidence)
- Security: `MD5` hash flagged with `usedforsecurity=False` (bandit high-severity)
- Lint: 10 ruff issues resolved (unused imports, unsorted imports)

## [0.1.0] - 2025-12-07

### Added

- Initial FinWiz platform release
- CrewAI-based multi-agent financial analysis system
- Stock, ETF, and cryptocurrency analysis crews
- Portfolio review and rebalancing functionality
- A+ investment discovery system
- Deep per-holding analysis with Python scoring
- Hybrid Python/AI analysis architecture
- Quantitative analysis with Backtrader, TA-Lib, QuantLib, PyPortfolioOpt
- Batch processing for high-performance portfolio analysis (10-20x speedup)
- HTML report generation with Jinja2 templates
- RAG (Retrieval-Augmented Generation) integration
- Multi-source data fetching with fallback strategies

### Core Crews

- `StockCrew` - Stock fundamental and technical analysis
- `EtfCrew` - ETF factsheet and holdings analysis
- `CryptoCrew` - Cryptocurrency on-chain metrics
- `DeepAnalysisCrew` - Per-holding comprehensive analysis
- `InvestmentDiscoveryCrew` - A+ opportunity discovery
- `PortfolioRebalancingCrew` - Portfolio optimization
- `ReportCrew` - Final consolidated report generation

### AI Minimalism Implementation

- Python-based scoring engine (100% cost reduction vs AI)
- Jinja2 template-based report generation
- Deterministic calculations for reproducibility
- AI reserved for analysis requiring reasoning

### Testing

- pytest with pytest-mock (no unittest.mock)
- Faker for test data generation
- 65% minimum coverage requirement
- Type checking with mypy

---

## Changelog Maintenance

Claude should maintain this changelog by:

1. **Adding entries** when implementing new features or fixing bugs
2. **Categorizing changes** under appropriate headers:
   - `Added` - New features
   - `Changed` - Changes in existing functionality
   - `Deprecated` - Soon-to-be removed features
   - `Removed` - Removed features
   - `Fixed` - Bug fixes
   - `Security` - Security-related changes
3. **Including context** - Brief description of what changed and why
4. **Referencing issues/PRs** when applicable

### Example Entry

```markdown
### Fixed
- Resolved JSON serialization error in crew exports by adding `default=str` to all `json.dumps()` calls
- Fixed mock path errors in tests by patching at import location rather than definition
```
