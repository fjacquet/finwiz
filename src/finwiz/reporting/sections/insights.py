"""Per-holding "quintessence" insight cards + LLM cost summary for the consolidated report.

These two sections surface the most expensive AI research — distilled per-holding
investment synthesis, SEC moat/risks, fundamentals, contextual risks and verified
fact-pack facts — into the single consolidated report, plus the real LLM spend.

AI Minimalism: pure-Python rendering. Every input is HTML-escaped at the boundary
and every sub-block is omitted (never errors) when its data is absent.
"""

from __future__ import annotations

from html import escape
from typing import Any

from finwiz.reporting.sections.common import OPEN_BY_DEFAULT_GRADES, grade_css_class, grade_sort_key, plural
from finwiz.reporting.sections.factpack import _is_safe_url

_REC_BADGE: dict[str, str] = {
    "BUY": '<span class="badge badge-buy">BUY</span>',
    "SELL": '<span class="badge badge-sell">SELL</span>',
    "HOLD": '<span class="badge badge-hold">HOLD</span>',
}


def _truncate(text: str, limit: int) -> str:
    """Trim whitespace and cap at ``limit`` chars with an ellipsis."""
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _rec_badge(recommendation: str) -> str:
    """Recommendation badge, defaulting to a neutral HOLD pill."""
    return _REC_BADGE.get(str(recommendation).upper(), _REC_BADGE["HOLD"])


def _scenario_bar(probs: dict[str, Any] | None) -> str:
    """Render a bull/base/bear stacked mini-bar from probabilities (0..1 each).

    Returns "" when probabilities are missing or unparseable.
    """
    if not isinstance(probs, dict):
        return ""
    try:
        bull = max(0.0, float(probs.get("bull", 0.0)))
        base = max(0.0, float(probs.get("base", 0.0)))
        bear = max(0.0, float(probs.get("bear", 0.0)))
    except (TypeError, ValueError):
        return ""
    total = bull + base + bear
    if total <= 0:
        return ""
    bull_pct, base_pct, bear_pct = (100 * bull / total, 100 * base / total, 100 * bear / total)
    return (
        '<div style="display:flex;height:14px;border-radius:7px;overflow:hidden;'
        'margin:6px 0;font-size:0;width:100%">'
        f'<div title="Haussier {bull_pct:.0f}%" style="width:{bull_pct:.1f}%;background:#22c55e"></div>'
        f'<div title="Neutre {base_pct:.0f}%" style="width:{base_pct:.1f}%;background:#9ca3af"></div>'
        f'<div title="Baissier {bear_pct:.0f}%" style="width:{bear_pct:.1f}%;background:#ef4444"></div>'
        "</div>"
        '<div class="small muted">'
        f"Haussier (+20 %) {bull_pct:.0f}% · Neutre {base_pct:.0f}% · Baissier (−15 %) {bear_pct:.0f}% "
        "— cotes implicites des options à environ 3 mois, pas une prévision"
        "</div>"
    )


def _prose_block(label: str, value: str, limit: int) -> str:
    """Render a labeled prose paragraph, or "" when empty."""
    text = _truncate(str(value or ""), limit)
    if not text:
        return ""
    return f"<p><strong>{escape(label)} :</strong> {escape(text)}</p>"


def _list_block(label: str, items: list[Any] | None, limit: int) -> str:
    """Render a labeled <ul> from a list of strings, or "" when empty."""
    if not items:
        return ""
    li = [f"<li>{escape(_truncate(str(it), limit))}</li>" for it in items if str(it).strip()]
    if not li:
        return ""
    return f"<p><strong>{escape(label)} :</strong></p><ul>{''.join(li)}</ul>"


def _fact_pack_block(fact_pack: dict[str, Any] | None) -> str:
    """Render distilled fact-pack rows generically: this reconstructs no schema.

    ``fact_pack["rows"]`` is the ``to_rows()`` output for the holding's asset
    class (equity/fund/crypto), already labeled by
    :mod:`finwiz.analysis.fact_pack.render` — the single place labels are
    defined (spec decision D5). This block only escapes and lays them out; it
    never imports a schema or knows what "Structure" vs. "Émetteur" means.
    """
    if not isinstance(fact_pack, dict):
        return ""
    rows = fact_pack.get("rows")
    if not isinstance(rows, list) or not rows:
        return ""
    parts: list[str] = []
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            continue
        label, value = row
        # to_rows() (current shape) returns a real list for a genuinely
        # list-shaped value (holdings, recent events, allocation buckets)
        # and a plain string for prose. A cached *_enriched.json written
        # before this contract still carries the old shape -- a single
        # newline-joined string with a "- " marker per item -- which lands
        # here as a str and renders as one prose paragraph rather than a
        # <ul>: not the ideal rendering for old data, but the block still
        # renders (no crash, nothing lost), which is the whole point of
        # dispatching on the real type instead of sniffing for "\n".
        if isinstance(value, list):
            items = [str(v) for v in value]
            parts.append(_list_block(str(label), items, 240))
        else:
            parts.append(_prose_block(str(label), str(value), 400))
    body = "".join(p for p in parts if p)
    if not body:
        return ""

    freshness = str(fact_pack.get("freshness", "")).strip()
    fresh_note = f'<div class="small muted">Faits structurés — fraîcheur : {escape(freshness)}.</div>' if freshness else ""

    safe = [u for u in (fact_pack.get("source_citations") or []) if _is_safe_url(str(u))][:5]
    citations = ""
    if safe:
        links = " ".join(f'<a href="{escape(str(u), quote=True)}" rel="noopener" target="_blank">[{i + 1}]</a>' for i, u in enumerate(safe))
        citations = f'<div class="small muted">Sources : {links}</div>'

    return f"<h4>Faits vérifiés</h4>{body}{fresh_note}{citations}"


def _render_card(ticker: str, grade: str, data: dict[str, Any], report_link: str | None) -> str:
    """Render one collapsible <details> quintessence card for a holding."""
    rec = str(data.get("final_recommendation", "HOLD"))
    confidence = str(data.get("recommendation_confidence", "")).strip()
    conf_note = f" · Confiance {escape(confidence)}" if confidence else ""
    grade_safe = escape(str(grade or "?"))
    grade_class = grade_css_class(grade)

    summary = f'<summary><strong>{escape(ticker)}</strong> <span class="{grade_class}">{grade_safe}</span> {_rec_badge(rec)}{conf_note}</summary>'

    parts: list[str] = [_scenario_bar(data.get("scenario_probabilities"))]
    parts.append(_prose_block("Thèse d'investissement", data.get("thesis", ""), 600))
    parts.append(_prose_block("Scénario haussier", data.get("bull_case", ""), 400))
    parts.append(_prose_block("Scénario baissier", data.get("bear_case", ""), 400))
    parts.append(_prose_block("Avantage concurrentiel (moat)", data.get("moat", ""), 300))
    parts.append(_prose_block("Risque SEC principal", data.get("top_sec_risk", ""), 300))
    parts.append(_list_block("Moteurs de croissance", (data.get("growth_drivers") or [])[:2], 240))
    parts.append(_prose_block("Positionnement concurrentiel", data.get("competitive_positioning", ""), 300))
    parts.append(_list_block("Risques clés", (data.get("key_risks") or [])[:3], 240))
    parts.append(_prose_block("Justification de l'objectif de cours", data.get("price_target_rationale", ""), 300))
    parts.append(_list_block("Actions immédiates", (data.get("immediate_actions") or [])[:2], 240))
    parts.append(_fact_pack_block(data.get("fact_pack")))

    if report_link:
        parts.append(f'<p><a class="ticker-link" href="{escape(report_link, quote=True)}">Analyse complète →</a></p>')

    body = "".join(p for p in parts if p)
    return f'<details class="highlight">{summary}{body}</details>'


def generate_holdings_insight_cards(insights: dict[str, dict] | None, holdings: list[Any] | None) -> str:
    """Render distilled per-holding "quintessence" cards for the consolidated report.

    Args:
        insights: ticker -> distilled insight dict (from ReportEnrichmentMixin
            ._extract_holdings_insights). Tickers without qualitative data are absent.
        holdings: portfolio holdings (HoldingDecision-like) used for authoritative
            per-ticker grade. Optional; falls back to the grade carried in ``insights``.

    Returns:
        HTML for the section, or "" when there are no insights to render.
    """
    if not insights:
        return ""

    grade_by_ticker: dict[str, str] = {}
    for h in holdings or []:
        t = getattr(h, "ticker", None)
        if t:
            grade_by_ticker[str(t)] = str(getattr(h, "grade", "") or "")

    # Bucket by grade, worst first, so the reader meets the problem positions
    # before the compounders; only the D/F buckets start expanded.
    buckets: dict[str, list[str]] = {}
    for ticker, data in insights.items():
        if not isinstance(data, dict):
            continue
        grade = grade_by_ticker.get(ticker) or str(data.get("grade", "") or "") or "N/A"
        report_link = data.get("report_link")
        buckets.setdefault(grade, []).append(_render_card(ticker, grade, data, report_link if isinstance(report_link, str) else None))

    if not buckets:
        return ""

    groups: list[str] = []
    for grade in sorted(buckets, key=grade_sort_key):
        cards = buckets[grade]
        open_attr = " open" if grade in OPEN_BY_DEFAULT_GRADES else ""
        summary = f"<summary>Grade {escape(grade)} · {plural(len(cards), 'position')}</summary>"
        groups.append(f'<details class="group"{open_attr}>{summary}<div class="group-body">{"".join(cards)}</div></details>')

    return f"""
  <div class="section">
    <h2>Quintessence par position</h2>
    <p class="muted">Synthèse distillée de la recherche IA approfondie (thèse, scénarios, moat, risques, faits vérifiés), groupée par grade — les moins bons d'abord. Cliquez pour déplier ; l'analyse complète reste dans le rapport détaillé de chaque position.</p>
    {"".join(groups)}
  </div>
    """


def cost_total_and_calls(cost_summary: dict[str, Any] | None) -> tuple[float, int] | None:
    """Best-effort ``(total_cost, call_count)`` from a token-monitor summary, or ``None``.

    Single source of truth for parsing ``get_token_monitor().get_cost_summary()`` —
    shared by :func:`generate_cost_summary_section` and the report header/footer.
    Derives the call count from per-crew calls when the top-level count is absent.
    Returns ``None`` when no usable cost data is present.
    """
    if not isinstance(cost_summary, dict):
        return None
    try:
        total = float(cost_summary.get("total_cost", 0.0) or 0.0)
    except (TypeError, ValueError):
        total = 0.0
    try:
        calls = int(cost_summary.get("call_count", 0) or 0)
    except (TypeError, ValueError):
        calls = 0
    if calls <= 0:
        per_crew = cost_summary.get("per_crew")
        if isinstance(per_crew, dict):
            calls = sum(int(d.get("calls", 0) or 0) for d in per_crew.values() if isinstance(d, dict))
    if total <= 0 and calls <= 0:
        return None
    return total, calls


def partial_cost(summary: dict[str, Any] | None) -> bool:
    """Flag charges that omit at least one model without a price."""
    crews = (summary or {}).get("per_crew") or {}
    return isinstance(crews, dict) and any(isinstance(data, dict) and data.get("cost_known") is False for data in crews.values())


def generate_cost_summary_section(cost_summary: dict[str, Any] | None) -> str:
    """Render the real LLM cost summary (total, calls, per-crew breakdown).

    Args:
        cost_summary: output of ``get_token_monitor().get_cost_summary()`` —
            ``{"total_cost": float, "call_count": int, "per_crew": {...}}``.

    Returns:
        HTML for the section, or "" when no usable cost data is available.
    """
    parsed = cost_total_and_calls(cost_summary)
    if parsed is None or not isinstance(cost_summary, dict):
        return ""
    total_cost, call_count = parsed

    rows: list[str] = []
    per_crew = cost_summary.get("per_crew")
    if isinstance(per_crew, dict):
        ordered = sorted(per_crew.items(), key=lambda kv: float(kv[1].get("cost", 0.0) or 0.0) if isinstance(kv[1], dict) else 0.0, reverse=True)
        for crew_name, data in ordered:
            if not isinstance(data, dict):
                continue
            try:
                cost = float(data.get("cost", 0.0) or 0.0)
                calls = int(data.get("calls", 0) or 0)
            except (TypeError, ValueError):
                continue
            tokens = data.get("tokens") or {}
            total_tokens = int(tokens.get("prompt", 0) or 0) + int(tokens.get("completion", 0) or 0) if isinstance(tokens, dict) else 0
            rows.append(f"<tr><td>{escape(str(crew_name))}</td><td>${cost:.4f}</td><td>{calls}</td><td>{total_tokens:,}</td></tr>")

    table = ""
    if rows:
        table = f"""
    <table>
      <thead>
        <tr><th>Crew</th><th>Coût</th><th>Appels</th><th>Tokens</th></tr>
      </thead>
      <tbody>
        {"".join(rows)}
      </tbody>
    </table>"""

    return f"""
  <div class="section">
    <h2>{"Coût partiel de l'analyse IA — certains appels sans tarif" if partial_cost(cost_summary) else "Coût réel de l'analyse IA"}</h2>
    <div class="highlight">
      <p>L'analyse qualitative approfondie a engagé <strong>${total_cost:.2f}</strong> de coûts LLM sur <strong>{call_count}</strong> appels. Le scoring quantitatif et le rendu des rapports restent 100% Python ($0).</p>
    </div>{table}
  </div>
    """
