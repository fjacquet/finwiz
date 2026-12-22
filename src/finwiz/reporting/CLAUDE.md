# Reporting Module

HTML report generation using Python/Jinja2 templates. All rendering is 100% Python — no AI involved (AI Minimalism).

## Notes

- `section_generators.py` is a facade; the real section generators are in `sections/`.
- The live per-holding HTML producer is `enriched_analysis_report_generator.py`, rendered by
  `DeepAnalysisOrchestrator._store_enriched_analysis()`. Do not add a second render in the reporting phase (#195).
- `assets/report_styles.css` is the live stylesheet, read by `css_styles.py`.
- Per-crew and rebalancing report generators were deleted with the crews (#187).

## Consolidated report layout (`python_report_generator.py`)

`_generate_html_report()` holds a **section registry** — an ordered list of
`(anchor_id, toc_label, html)` — and renders only the entries whose html is
non-blank, so the sticky `<nav class="toc">` never links to a section that
did not render. `_with_anchor()` tags each fragment's first
`<div class="section">` with its `id`; generators do not know their anchor.
Order is decision-first: résumé, allocation, posture, recommandations,
shortlist, discovery, holdings, overview, macro, stress, calendrier,
quintessence, sentiment, then the meta blocks (deep-analysis, performance, coût).

Long per-holding content is folded behind `<details>`:

| Section | Fold | Default |
|---|---|---|
| Allocation (`portfolio_summary.py`) | one `details.group` per asset class, subtotal in the summary | closed |
| Holdings (`holdings.py`) | one `details.group` per asset class, SELL/BUY/HOLD counts in the summary | closed |
| Quintessence (`insights.py`) | one `details.group` per grade, worst first (`common.GRADE_ORDER`) | D±/F open |
| Sentiment (`sentiment.py`) | digest line + table sorted bearish-first; headlines folded per row; 0-article tickers on one line | — |
| Stress (`analysis.py`) | per-holding impact table folded per scenario | closed |

The report carries exactly one `<script>`: the "Tout déplier / Tout replier"
buttons in the TOC, which set `open` on every `<details>`. Print relies on
"Tout déplier" first — `@media print` hides the TOC but cannot open folds.
Shared helpers (`GRADE_ORDER`, `ASSET_CLASS_LABELS`, `group_by_asset_class()`,
`plural()`) live in `sections/common.py`.

## Entry Points

| File | Class/Function | Purpose |
|------|---------------|---------|
| `base_report_generator.py` | `create_report_jinja_env()` | Shared Jinja2 env factory (autoescape on) — use for any new generator |
| `python_report_generator.py` | `PythonReportGenerator` | Main report engine |
| `enriched_analysis_report_generator.py` | `EnrichedAnalysisReportGenerator` | Live per-holding HTML generator |
