"""Holdings analysis table and strategic recommendations sections."""

from __future__ import annotations

from html import escape
from typing import Any

from finwiz.reporting.sections.common import AssetGroup, group_by_asset_class, plural
from finwiz.reporting.sections.factpack import _fact_pack_provenance_footer
from finwiz.reporting.sections.portfolio_summary import _fmt_eur
from finwiz.schemas.portfolio_review import HoldingDecision


def _weight_cell(holding: HoldingDecision) -> str:
    """Render the 'Poids' cell: a compact weight-bar + percent, or '—' when unknown."""
    weight = holding.weight
    if weight is None:
        return '<td class="muted">—</td>'
    pct = weight * 100
    return f'<td class="num"><div class="weight-bar weight-bar-sm"><div class="weight-bar-fill" style="width: {pct:.1f}%"></div></div><small>{pct:.1f}%</small></td>'


def _recommendation_for(grade: str, recommended_action: str | None) -> str:
    """``"BUY"`` / ``"HOLD"`` / ``"SELL"``: the stated decision first, else the grade.

    The deep-analysis merge writes the decision as the action's first word. A
    letter is a rank within the asset class, so a D is not a SELL by itself.
    """
    decision = (recommended_action or "").split(" ", 1)[0]
    if decision in ("BUY", "HOLD", "SELL"):
        return decision
    if grade in ["A+", "A"]:
        return "BUY"
    if grade in ["D", "F"]:
        return "SELL"
    if grade in ["B+", "B", "C+", "C"]:
        return "HOLD"

    # Fallback to recommended_action
    if recommended_action and "BUY" in recommended_action:
        return "BUY"
    if recommended_action and "SELL" in recommended_action:
        return "SELL"
    return "HOLD"


def _get_recommendation_badge(grade: str, recommended_action: str | None) -> str:
    """Get recommendation badge HTML based on grade."""
    if grade == "N/A":
        return "—"
    rec = _recommendation_for(grade, recommended_action)
    return f'<span class="badge badge-{rec.lower()}">{rec}</span>'


def _get_deep_analysis_link(ticker: str, asset_class: str) -> str:
    """Generate relative link to deep analysis report if available.

    Args:
        ticker: The ticker symbol
        asset_class: The asset class (stock, etf, crypto)

    Returns:
        Relative path to deep analysis HTML file

    Note:
        Reports are now stored in unified structure: output/{asset_class}/{ticker}_report.html
        Generated on-the-fly by DeepAnalysisOrchestrator._store_enriched_analysis()
    """
    asset_class_lower = asset_class.lower()
    # Unified output structure: output/stock/, output/etf/, output/crypto/
    return f"{asset_class_lower}/{ticker}_report.html"


def _format_target_cell(price_targets: Any, kind: str) -> str:
    """Render one of the two ADR-011 compact columns ('target' or 'sell').

    Returns ``<td class="muted">—</td>`` when there is no usable price_targets.
    Otherwise produces ``<td>$X.XX<br><small>±Y.Y%</small></td>`` with HTML
    escaping for safety. The ± delta is computed against ``price_targets.current_price``.
    """
    if price_targets is None:
        return '<td class="muted">—</td>'
    current = getattr(price_targets, "current_price", None)
    if current is None or current <= 0:
        return '<td class="muted">—</td>'
    value = price_targets.buy_target_primary if kind == "target" else price_targets.sell_target_primary
    if value is None:
        return '<td class="muted">—</td>'
    delta_pct = (value - current) / current * 100
    sign = "+" if delta_pct >= 0 else "−"  # use Unicode minus for tasteful negatives
    abs_pct = abs(delta_pct)
    # f-string formatted floats — no operator-supplied content, but escape for defense in depth.
    currency = escape(str(price_targets.currency))
    return f"<td>{value:,.2f} {currency}<br><small>{sign}{abs_pct:.1f}%</small></td>"


def _confidence_badge(holding: HoldingDecision) -> str:
    """Render the amber 'Insight IA indisponible' badge when confidence is low.

    Returns empty string when confidence is high (no badge needed).
    """
    if getattr(holding, "confidence", "high") == "low":
        return '<span class="badge-amber" title="Insight IA indisponible — proxy quantitatif Python affiché">⚠️ Insight IA indisponible</span>'
    return ""


def _render_holding_row(holding: HoldingDecision) -> str:
    """Render a single holding as an HTML table row.

    Pending holdings (grade N/A) get the 'Analyse en attente' placeholder.
    Analyzed holdings with low confidence get an amber badge next to the grade.
    """
    grade = holding.grade or "N/A"
    ticker = holding.ticker or "N/A"
    name = holding.name or "Unknown"
    asset_class = (holding.asset_class or "unknown").upper()
    is_pending = grade == "N/A"

    # Escape user-derived strings before HTML interpolation. `name` is free-form
    # operator input; `ticker` is schema-validated to [A-Z0-9:.\-^=] but we
    # escape anyway as defense in depth at the render boundary.
    ticker_safe = escape(ticker)
    name_safe = escape(name)

    if is_pending:
        # Don't link pending tickers to {ticker}_report.html — that file
        # was never generated by _store_enriched_analysis (no analysis
        # ran). Plain text avoids the broken-link 404.
        ticker_plain_html = f"<strong>{ticker_safe}</strong>"
        # Surface the *specific* upstream rationale (e.g. "Analyse interrompue :
        # crew dépassé 900s — voir logs", "Analyse interrompue : circuit
        # breaker ouvert ...") so users can tell apart timeout vs breaker vs
        # missing-volatility vs generic-failure rows. Falls back to the
        # original generic text only when no rationale was produced.
        pending_msg = holding.rationale_bullets[0] if holding.rationale_bullets else "Analyse approfondie non disponible — relancer l'analyse pour obtenir un verdict."
        pending_msg_safe = escape(pending_msg)
        return f"""
        <tr class="row-pending">
          <td>{ticker_plain_html}<br><small>{name_safe}</small></td>
          <td>{asset_class}</td>
          <td class="grade-na" title="Deep analysis did not run for this holding"><strong>⏳ Analyse en attente</strong></td>
          {_weight_cell(holding)}
          <td class="num muted">{_fmt_eur(holding.eur_value)}</td>
          <td class="muted">—</td>
          <td class="muted">—</td>
          <td><small class="muted">{pending_msg_safe}</small></td>
          <td class="muted">—</td>
          <td class="muted">—</td>
        </tr>"""

    deep_analysis_link = _get_deep_analysis_link(ticker, holding.asset_class or "stock")
    deep_analysis_link_safe = escape(deep_analysis_link, quote=True)
    ticker_html = f'<a href="{deep_analysis_link_safe}" class="ticker-link" title="View detailed analysis for {ticker_safe}">{ticker_safe}</a>'
    grade_class = f"grade-{grade.lower().replace('+', '-plus')}"
    rec_badge = _get_recommendation_badge(grade, holding.recommended_action)
    composite_score = holding.composite_score if holding.composite_score is not None else 0.0
    rationale = holding.rationale_bullets[0] if holding.rationale_bullets else "Python analysis"
    rationale_safe = escape(rationale)
    badge = _confidence_badge(holding)
    # Render fact pack provenance footer if the holding carries one (v5.2+)
    fp = getattr(holding, "fact_pack", None)
    fact_pack_footer = _fact_pack_provenance_footer(fp) if fp is not None else ""
    # ADR-011: compact target/sell columns
    if holding.has_currency_conflict:
        target_cell, sell_cell = "<td>Devise à vérifier</td>", "<td>—</td>"
    else:
        target_cell = _format_target_cell(holding.price_targets, kind="target")
        sell_cell = _format_target_cell(holding.price_targets, kind="sell")
    return f"""
        <tr>
          <td><strong>{ticker_html}</strong><br><small>{name_safe}</small></td>
          <td>{asset_class}</td>
          <td class="{grade_class}"><strong>{grade}</strong>{badge}</td>
          {_weight_cell(holding)}
          <td class="num">{_fmt_eur(holding.eur_value)}</td>
          <td>{composite_score:.3f}</td>
          <td>{rec_badge}</td>
          <td><small>{rationale_safe}</small>{fact_pack_footer}</td>
          {target_cell}
          {sell_cell}
        </tr>"""


_HOLDINGS_TABLE_HEAD = """
    <table>
      <thead>
        <tr>
          <th>Ticker / Name</th>
          <th>Class</th>
          <th>Grade</th>
          <th>Poids</th>
          <th>Valeur (€)</th>
          <th>Score</th>
          <th>Signal de note</th>
          <th>Rationale</th>
          <th>Objectif technique (3–6 mois)</th>
          <th>Seuil de protection</th>
        </tr>
      </thead>
      <tbody>"""

_HOLDINGS_TABLE_TAIL = """
      </tbody>
    </table>"""


def _holdings_table(holdings: list[HoldingDecision]) -> str:
    """The holdings table body, sorted by grade then score desc."""
    sorted_holdings = sorted(holdings, key=lambda h: (h.grade or "Z", -(h.composite_score or 0)))
    rows = "".join(_render_holding_row(h) for h in sorted_holdings)
    return f"{_HOLDINGS_TABLE_HEAD}{rows}{_HOLDINGS_TABLE_TAIL}"


def recommendation_counts(holdings: list[HoldingDecision]) -> dict[str, int]:
    """Count only decisions that appear in the table."""
    counts = {"SELL": 0, "BUY": 0, "HOLD": 0}
    for holding in holdings:
        if holding.grade and holding.grade != "N/A":
            counts[_recommendation_for(holding.grade, holding.recommended_action)] += 1
    return counts


def _holdings_group(group: AssetGroup) -> str:
    """One closed ``<details class="group">`` per asset class; the summary carries the decision counts."""
    counts = recommendation_counts(group.items)
    summary = (
        f'<summary><span class="group-label">{escape(group.label)}</span>'
        f'<span class="muted">{plural(len(group.items), "position")}</span>'
        f'<span class="badge badge-sell">{counts["SELL"]} SELL</span>'
        f'<span class="badge badge-buy">{counts["BUY"]} BUY</span>'
        f'<span class="badge badge-hold">{counts["HOLD"]} HOLD</span></summary>'
    )
    return f'<details class="group">{summary}<div class="group-body">{_holdings_table(group.items)}</div></details>'


def generate_holdings_analysis(holdings: list[HoldingDecision]) -> str:
    """Generate detailed holdings analysis, one fold per asset class.

    An empty portfolio still renders the (empty) table so the section reads as
    "nothing here" rather than as a missing section.
    """
    if not holdings:
        body = _holdings_table([])
        note = "Aucune position."
    else:
        body = "".join(_holdings_group(g) for g in group_by_asset_class(holdings))
        note = "Positions groupées par classe d'actifs, triées par grade puis score."

    return f"""
  <div class="section">
    <h2>Detailed Holdings Analysis</h2>
    {body}
    <p class="small muted">{note}</p>
  </div>
        """


def generate_recommendations(portfolio_stats: dict[str, Any], discovery_results: dict[str, Any] | None = None) -> str:
    """Generate recommendations section."""
    a_plus_list = ""
    if portfolio_stats.get("a_plus_holdings"):
        a_plus_items = [
            f"<strong>{escape(str(getattr(h, 'ticker', 'N/A')))}</strong> (Grade: {escape(str(getattr(h, 'grade', 'N/A')))}, Score: {getattr(h, 'composite_score', 0):.3f})"
            for h in portfolio_stats["a_plus_holdings"]
        ]
        a_plus_list = f"""
      <p><strong>A+ positions identified ({len(portfolio_stats["a_plus_holdings"])}):</strong></p>
      <ul>
        {"".join(f"<li>{item}</li>" for item in a_plus_items)}
      </ul>"""

    # Count discovered opportunities from either the legacy "opportunities" key or
    # the portfolio-aware cascade's "opportunity_shortlist".
    discovery_count = 0
    if discovery_results:
        discovery_count = len(discovery_results.get("opportunities") or discovery_results.get("opportunity_shortlist") or [])

    return f"""
  <div class="section">
    <h2>Strategic Recommendations</h2>

    <div class="highlight warning">
      <h3>Priority Actions</h3>
      <ul>
        <li>{portfolio_stats["recommendation_counts"]["SELL"]} signaux SELL à examiner avec les frais et la thèse initiale.</li>
        <li>{portfolio_stats["a_plus_count"]} notes A+/A. Vérifier le prix et les expositions avant tout renforcement.</li>
        <li>{discovery_count} pistes à comparer à un indice de référence.</li>
      </ul>
      {a_plus_list}
    </div>
  </div>
        """
