"""Standalone French decision brief. All financial inputs come from the caller."""

from html import escape
from urllib.parse import quote

from finwiz.quantitative.decisions import allocate, compare_history, exposure, fair_values
from finwiz.reporting.sections.holdings import _get_deep_analysis_link
from finwiz.reporting.sections.portfolio_summary import _fmt_eur
from finwiz.schemas.decisions import BenchmarkGap, DecisionInputs, MarketMood
from finwiz.schemas.portfolio_review import HoldingDecision, PortfolioReview
from finwiz.scoring.grading_system import REVIEW_GRADES


def _watched(h: HoldingDecision) -> bool:
    """A CSV line without ``Quantity``: graded, but not a position (same rule as the run gate)."""
    return h.quantity is None and h.eur_value is None


def _allocation(review: PortfolioReview, inputs: DecisionInputs, concentration: float) -> str:
    mandate = inputs.mandate
    if not mandate:
        return "Montant à affecter indéterminé. Préciser le versement, la réserve, les frais et les poids cibles avant de choisir un support."
    held = [h for h in review.holdings if not _watched(h)]
    if not held or any(h.eur_value is None or h.eur_value <= 0 or h.ticker not in mandate.sleeves for h in held):
        return "Simulation suspendue. Vérifier les cours, les changes et la poche de chaque position."
    values = dict.fromkeys(mandate.targets, 0.0)
    for h in held:
        values[mandate.sleeves[h.ticker]] += h.eur_value or 0.0
    orders, fees, cash = allocate(values, mandate)
    before = sum(values.values())
    after = before + sum(orders.values())
    # A sleeve does not specify individual orders. Bound the result even if all
    # new money were to land on the largest existing exposure.
    if mandate.max_exposure is not None and (concentration * before + sum(orders.values())) / after > mandate.max_exposure:
        return "Simulation suspendue. Un dépassement du plafond de concentration ne peut pas être exclu. Vérifier les sous-jacents."
    rows = ""
    for name, target in mandate.targets.items():
        value, order = values[name], orders.get(name, 0.0)
        rows += f"<tr><td>{escape(name)}</td><td>{value / before:.1%}</td><td>{target:.1%}</td><td>{order:,.2f} €</td><td>{(value + order) / after:.1%}</td></tr>"
    missing = [
        name
        for name, val in (
            ("horizon", mandate.horizon_years),
            ("devise de consommation", mandate.consumption_currency),
            ("fiscalité", mandate.tax_constraints),
            ("plafond de concentration", mandate.max_exposure),
        )
        if val is None
    ]
    warning = f"À préciser avant toute opération — {', '.join(missing)}." if missing else f"Fiscalité à vérifier — {escape(mandate.tax_constraints or '')}."
    return f"""Simulation par poche sur {mandate.contribution_eur:,.2f} €. {warning}
    <table><thead><tr><th>Poche</th><th>Avant</th><th>Cible</th><th>Apport</th><th>Après</th></tr></thead><tbody>{rows}</tbody></table>
    Frais {fees:.2f} € · Liquidités conservées {cash:.2f} € dont réserve {mandate.reserve_eur:.2f} €.
    Poids hors liquidités. Alternative possible — conserver le versement jusqu’à la prochaine revue."""


def _exposures(review: PortfolioReview, inputs: DecisionInputs) -> tuple[str, float]:
    priced = {h.ticker: h.eur_value for h in review.holdings if h.eur_value is not None}
    total = sum(priced.values())
    if total <= 0:
        return "Aucune valorisation exploitable.", 1.0
    etfs = {h.ticker for h in review.holdings if h.asset_class == "etf"}
    known, unknown = exposure({k: v / total for k, v in priced.items()}, {k: f.weights for k, f in inputs.funds.items()}, etfs)
    top = sorted(known.items(), key=lambda item: -item[1])[:3]
    cap = inputs.mandate.max_exposure if inputs.mandate else None
    leaders = " · ".join(f"{escape(k)} {w:.1%}" + (" (plafond dépassé)" if cap is not None and w > cap else "") for k, w in top)
    sources = " · ".join(f"{escape(k)} au {f.as_of} ({escape(f.source)})" for k, f in inputs.funds.items() if k in etfs)
    concentration = max(known.values(), default=0.0) + unknown
    return (
        f"""<strong>{leaders}</strong><p>Principales expositions connues en part du sous-total valorisé.
    Constituants de fonds non identifiés — {unknown:.1%}. Une exposition réelle peut donc être supérieure.</p>{sources}""",
        concentration,
    )


def _fund_options(inputs: DecisionInputs) -> str:
    """Compare at most one new instrument with an existing fund and waiting."""
    benchmark = inputs.mandate.benchmark if inputs.mandate else None
    if not benchmark:
        return ""
    matches = [f for f in inputs.options if f.available and f.benchmark == benchmark]
    if not matches:
        return "<p>Aucun support accessible documenté pour cette référence.</p>"
    fund = min(matches, key=lambda f: (abs(f.tracking_difference), f.spread, f.fee_rate))
    return f"""<p>Support à étudier — {escape(fund.isin)} ({escape(fund.domicile)}, {escape(fund.currency)}, {escape(fund.replication)}).
    Écart de suivi {fund.tracking_difference:+.2%} · Fourchette {fund.spread:.2%} · Frais annuels {fund.fee_rate:.2%}.
    {escape(fund.source)}, {fund.as_of}. Comparer au renforcement de l’existant et à l’attente avant d’ajouter une ligne.</p>"""


def _metrics(inputs: DecisionInputs) -> str:
    parts = []
    for v in inputs.valuations:
        limit, low, central, high = fair_values(v)
        comparison = f"Valeur par multiples {v.comparable_value:.2f}." if v.comparable_value is not None else "Comparables indisponibles."
        horizon = inputs.mandate.horizon_years if inputs.mandate else None
        if horizon and v.benchmark_return_net is not None:
            annual = (central * (1 - v.trading_cost_rate) / v.price) ** (1 / horizon) - 1
            comparison += f" Si le cours rejoint la valeur centrale dans {horizon:g} ans, variation annualisée après frais hors dividendes {annual:+.2%}, hypothèse indicielle nette {v.benchmark_return_net:+.2%}."
        parts.append(f"""<h3>{escape(v.ticker)} · {escape(v.currency)} · {v.as_of}</h3>
        <p>Cours {v.price:.2f} · Limite d’étude {limit:.2f} (marge {v.margin:.0%}) · Scénarios {low:.2f} / {central:.2f} / {high:.2f}.
        Au-delà du scénario haut, revoir la thèse avant d’alléger. {comparison}</p>
        <p>Flux disponible futur {v.next_fcff:g} · Dette nette {v.net_debt:g} · Titres dilués {v.diluted_shares:g} · Actualisation {v.discount_rate:.2%}
        · Croissance perpétuelle {" / ".join(f"{g:.2%}" for g in v.terminal_growth)}. Source — {escape(v.source)}. Réexaminer si {escape(v.review_if)}.</p>""")
    if not parts:
        parts.append("<p>Prix d’entrée et prise de bénéfice non estimables sans flux futurs, dette, dilution et hypothèses de valorisation par action.</p>")
    history = inputs.history
    if not history:
        parts.append("<p>Performance non calculée. Il manque les valeurs datées, les apports et retraits, et un indice dividendes réinvestis dans la même devise.</p>")
    else:
        m = compare_history(history.points)
        parts.append(f"""<h3>Performance {"simulée" if history.kind == "simulated" else "observée"} · {history.points[0].date} – {history.points[-1].date}</h3>
        <p>Rendement net pondéré dans le temps {m["return"]:.2%} · {escape(history.benchmark)} {m["index_return"]:.2%}.
        Baisse maximale {m["drawdown"]:.2%} · Rotation brute {m["turnover"]:.2%} · Frais inclus {m["fees"]:.2f} {escape(history.currency)}.</p>
        <p>Valeur finale à flux identiques — portefeuille {history.points[-1].value:.2f}, indice {m["index_value"]:.2f} {escape(history.currency)}.
        Source — {escape(history.source)}.</p>""")
    return "".join(parts)


def _pts(gap: float | None) -> str:
    if gap is None:
        return "—"
    points = round(gap * 100, 1) + 0.0  # round first: a value that rounds to zero carries no sign
    return (f"{points:+.1f}" if points else "0.0").replace("-", "−").replace(".", ",")


def _mood_block(market: MarketMood | None) -> str:
    """Context lines, each omitted when its signal is missing; nothing when no line remains."""
    if market is None:
        return ""
    lines = []
    if market.vix is not None and market.vix_label is not None:
        lines.append(f"VIX à {market.vix:.1f}".replace(".", ",") + f" : marché {'en stress' if market.vix_label == 'stress' else market.vix_label}.")
    if market.above_200d is not None:
        trend = f" ({_pts(market.index_return_3m)} % sur 3 mois)" if market.index_return_3m is not None else ""
        lines.append(f"L’indice monde est {'au-dessus de' if market.above_200d else 'en dessous de'} sa moyenne 200 jours{trend}.")
    if market.bullish_share is not None:
        lines.append(f"Presse sur vos valeurs : {round(market.bullish_share * 100)} % de titres positifs parmi les titres tranchés (neutres exclus).")
    if not lines:
        return ""
    body = "".join(f"<p>{line}</p>" for line in lines)
    return f"<article><h2>Humeur du marché</h2>{body}<p><small>Indicateurs de contexte, pas un signal d’achat ou de vente.</small></p></article>"


def _benchmark_block(review: PortfolioReview, gaps: list[BenchmarkGap]) -> str:
    """Holdings versus a world ETF: worst 3-year gap first, rows without one last."""
    note = "<p><small>Écarts en points de rendement cumulé. Une performance passée ne prédit pas la suivante. Un écart négatif déclenche une revue, pas un ordre.</small></p>"
    if not gaps:
        return f"<p>Comparaison indisponible.</p>{note}"
    grades = {h.ticker.upper(): h.grade for h in review.holdings}
    held = {h.ticker.upper() for h in review.holdings if h.quantity is not None}
    by_ticker = {h.ticker.upper(): h for h in review.holdings}
    ranked = sorted(gaps, key=lambda g: (g.gaps.get(3) is None, g.gaps.get(3) or 0.0))
    known = [g.gaps[3] for g in ranked if g.gaps.get(3) is not None]
    behind = sum(v < 0 for v in known)
    rows = "".join(
        f"<tr{_own(g.ticker.upper() in held)}><td>{_ticker(by_ticker.get(g.ticker.upper()), g.ticker)}</td><td>{escape(grades.get(g.ticker.upper(), '—'))}</td><td>{escape(g.benchmark)}</td>"
        + "".join(f"<td>{_pts(g.gaps.get(y))}</td>" for y in (1, 3, 5))
        + "</tr>"
        for g in ranked
    )
    if not known:
        head = "Aucune ligne n’a 3 ans d’historique comparable."
    elif behind == 0:
        head = f"Aucune ligne sur {len(known)} ne fait moins bien que l’indice sur 3 ans."
    elif behind == 1:
        head = f"1 ligne sur {len(known)} fait moins bien que l’indice sur 3 ans."
    else:
        head = f"{behind} lignes sur {len(known)} font moins bien que l’indice sur 3 ans."
    return f"""<p>{head}</p>
    <table><thead><tr><th>Titre</th><th>Note</th><th>Indice</th><th>Écart 1 an</th><th>3 ans</th><th>5 ans</th></tr></thead><tbody>{rows}</tbody></table>{note}"""


def _ticker(h: HoldingDecision | None, ticker: str) -> str:
    """Link a graded line to its detailed report (a pending line has none), and every line to Yahoo Finance."""
    label = escape(f"{ticker} sur Yahoo Finance")
    # The arrow comes from CSS, so sorting and "Copier le tableau" still read the bare ticker.
    yahoo = f'<a class="yf" href="https://finance.yahoo.com/quote/{quote(ticker, safe="")}" target="_blank" rel="noopener" title="{label}" aria-label="{label}"></a>'
    if h is None or h.grade == "N/A":
        return escape(ticker) + yahoo
    return f'<a href="{escape(_get_deep_analysis_link(h.ticker, h.asset_class))}">{escape(ticker)}</a>{yahoo}'


def _own(held: bool) -> str:
    return ' class="own"' if held else ""


def _fr(value: float) -> str:
    return f"{value:,.4f}".replace(",", "\u202f").replace(".", ",")


def _gap(target: float | None, price: float | None) -> str:
    """Distance from the price to a threshold, in percent of the price."""
    if target is None or not price:
        return "<td>—</td>"
    gap = round((target - price) / price * 100, 4)
    shown = f"{abs(gap):.2f}".replace(".", ",")
    return f'<td data-v="{gap}" class="{"up" if gap > 0 else "down"}">{"+" if gap > 0 else "−"}{shown} %</td>'


def _shown_targets(h: HoldingDecision) -> bool:
    return bool(h.price_targets and h.grade != "N/A" and not h.has_currency_conflict)


def _price_row(h: HoldingDecision) -> str:
    targets = h.price_targets
    cells = "<td>—</td>" * 6
    if h.has_currency_conflict:
        cells = '<td colspan="6">Devise à vérifier</td>'
    elif targets and _shown_targets(h):
        price = targets.current_price
        cells = f"<td>{escape(str(targets.currency))}</td>"
        for value in (price, targets.buy_target_primary):
            cells += f'<td data-v="{value}">{_fr(value)}</td>' if value is not None else "<td>—</td>"
        cells += _gap(targets.buy_target_primary, price)
        value = targets.sell_target_primary
        cells += (f'<td data-v="{value}">{_fr(value)}</td>' if value is not None else "<td>—</td>") + _gap(value, price)
    grade = escape(h.grade) if h.grade != "N/A" else "En attente"
    value = f'<td data-v="{h.eur_value}">{_fmt_eur(h.eur_value)}</td>' if h.eur_value is not None else "<td>—</td>"
    return f"<tr{_own(h.quantity is not None)}><td>{_ticker(h, h.ticker)}</td><td>{escape(h.asset_class)}</td><td>{grade}</td>{value}{cells}</tr>"


def _positions_intro(holdings: list[HoldingDecision]) -> str:
    """One quote date (or range) for the whole table, and the held-line convention."""
    held = sum(h.quantity is not None for h in holdings)
    lead = f"<b>En gras</b> — {held} {'ligne détenue' if held == 1 else 'lignes détenues'} ; les autres sont suivies sans quantité. " if held else ""
    dates = sorted({h.price_targets.data_as_of.date() for h in holdings if h.price_targets and _shown_targets(h)})
    if not dates:
        when = ""
    elif len(dates) == 1:
        when = f"Cours de référence au {dates[0]:%d.%m.%Y}. "
    else:
        when = f"Cours de référence du {dates[0]:%d.%m.%Y} au {dates[-1]:%d.%m.%Y}. "
    return f"<p>{lead}{when}Δ = écart au cours en % du cours. L’objectif est un scénario à 3–6 mois. La protection déclenche une revue. Aucun des deux ne constitue un ordre.</p>"


def _priority_items(priorities: list[HoldingDecision], low_confidence: list[HoldingDecision]) -> str:
    """Weak lines with their best replacement lead, then the lines that have none or are left out."""
    items = ""
    bare: list[str] = []
    for h in priorities:
        trigger = "confirmer la devise du cours" if h.has_currency_conflict else "vérifier la thèse à la prochaine publication"
        lead = ""
        if h.alternatives:
            best = max(h.alternatives, key=lambda a: a.composite_score)
            score = f"{best.composite_score:.2f}".replace(".", ",")  # discovery score: not comparable to the holding's grade
            lead = f"<br><small>Piste de remplacement : {escape(best.ticker)} (score de découverte {score}).</small>"
        else:
            bare.append(h.ticker)
        items += f"<li><b>{escape(h.ticker)}</b> · {_fmt_eur(h.eur_value)} exposés · note {escape(h.grade)}<br><small>Avant tout allègement, {trigger}.</small>{lead}</li>"
    after_list = ""
    if bare:
        after_list += f"<p>{len(bare)} {'ligne faible sans piste' if len(bare) == 1 else 'lignes faibles sans piste'} de remplacement : {escape(', '.join(bare))}.</p>"
    if low_confidence:
        n = len(low_confidence)
        names = escape(", ".join(h.ticker for h in low_confidence))
        after_list += f"<p>{n} {'ligne faible à confiance faible, non listée' if n == 1 else 'lignes faibles à confiance faible, non listées'} : {names}.</p>"
    if len(bare) < len(priorities):
        after_list += "<p><small>Une piste est un point de départ pour une revue, pas un ordre d’arbitrage.</small></p>"
    return ("<ul>" + items + "</ul>" if items else "Aucune position prioritaire identifiée.") + after_list


# Sort any table by a header click (numbers by data-v when present), copy it as tab-separated text
# with an ASCII minus (not U+2212), so a spreadsheet reads a negative gap as a number.
_TABLE_SCRIPT = """<script>
document.querySelectorAll("table").forEach(t => {
  const head = t.tHead.rows[0], body = t.tBodies[0];
  const key = c => {
    if (c.dataset.v !== undefined) return +c.dataset.v;
    const n = c.textContent.replace(/[\\s\u202f€%]/g, "").replace("−", "-").replace(",", ".");
    return n !== "" && !isNaN(n) ? +n : c.textContent.trim();
  };
  [...head.cells].forEach((th, i) => th.addEventListener("click", () => {
    const dir = th.getAttribute("aria-sort") === "ascending" ? -1 : 1;
    [...head.cells].forEach(h => h.removeAttribute("aria-sort"));
    th.setAttribute("aria-sort", dir > 0 ? "ascending" : "descending");
    [...body.rows].sort((a, b) => {
      const x = a.cells[i] ? key(a.cells[i]) : "", y = b.cells[i] ? key(b.cells[i]) : "";
      if (typeof x === "number" && typeof y === "number") return dir * (x - y);
      if (typeof x === "number") return -1;  // text ("—") always last
      if (typeof y === "number") return 1;
      return dir * String(x).localeCompare(String(y), "fr");
    }).forEach(r => body.appendChild(r));
  }));
  const button = document.createElement("button");
  button.className = "copy";
  button.textContent = "Copier le tableau";
  button.onclick = () => {
    const text = [head, ...body.rows].map(r => [...r.cells].map(c => c.textContent.trim().replaceAll("−", "-")).join("\\t")).join("\\n");
    navigator.clipboard.writeText(text).then(() => { button.textContent = "Copié ✓"; setTimeout(() => { button.textContent = "Copier le tableau"; }, 1500); });
  };
  t.before(button);
});
</script>"""


def decision_page(review: PortfolioReview, inputs: DecisionInputs | None = None, *, provenance: str = "") -> str:
    """Render a repeatable snapshot with a short digest and expandable evidence."""
    inputs = inputs or DecisionInputs()
    holdings = review.holdings
    if len({h.ticker for h in holdings}) != len(holdings):
        raise ValueError("Consolidate duplicate tickers before simulating allocations")
    dated = [*inputs.valuations, *inputs.funds.values(), *inputs.options]
    if any(record.as_of > review.as_of.date() for record in dated):
        raise ValueError("Use only data available at the portfolio date")
    if inputs.history and inputs.history.points[-1].date > review.as_of.date():
        raise ValueError("Performance period extends beyond the portfolio date")
    exposure_html, concentration = _exposures(review, inputs)
    pending = [h.ticker for h in holdings if h.grade == "N/A"]
    held = [h for h in holdings if not _watched(h)]
    unpriced = [h.ticker for h in held if h.eur_value is None]
    total = sum(h.eur_value or 0 for h in holdings)
    graded = [h for h in holdings if h.grade != "N/A" and h.eur_value is not None]
    covered = sum(h.eur_value or 0 for h in graded)
    score = sum(h.composite_score * (h.eur_value or 0) for h in graded) / covered if covered else None
    score_label = f"{score:.3f} sur {covered / total:.1%} de la valeur connue" if score is not None and total else "indisponible"
    review_count = sum(h.grade in REVIEW_GRADES for h in holdings)
    sell_count = sum(h.decision == "SELL" and h.grade != "N/A" for h in holdings)
    ranked = sorted(holdings, key=lambda h: -(h.eur_value or 0))
    weak = [h for h in ranked if h.grade in {"D", "D+", "D-", "F"} and h.eur_value]
    items = _priority_items([h for h in weak if h.confidence == "high"], [h for h in weak if h.confidence != "high"])
    benchmark = inputs.mandate.benchmark if inputs.mandate else None
    n_watched = len(holdings) - len(held)
    watched = f" ({n_watched} surveillée{'s' if n_watched > 1 else ''} sans quantité, à part)" if n_watched else ""
    missing = ""
    conflicts = sum(h.has_currency_conflict for h in holdings)
    if conflicts:
        missing += f"<p>Seuils masqués pour {conflicts} positions dont les devises de cotation divergent.</p>"
    if pending:
        missing += f"<p>Analyse en attente — {escape(', '.join(pending))}.</p>"
    if unpriced:
        missing += f"<p>Valeurs exclues — {escape(', '.join(unpriced))}. Vérifier les quantités, les cours et le change avant un rééquilibrage.</p>"
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Décisions · FinWiz</title><style>
    body{{font:16px/1.45 system-ui;color:#122d38;background:#f1f5f4;max-width:1060px;margin:2rem auto;padding:0 1rem}}
    header,article,details{{background:white;border-radius:12px;padding:1.1rem;margin-bottom:1rem;overflow:auto}}
    header{{background:#123746;color:white}}h1,h2,p{{margin:.4em 0}}h1{{font-size:2rem}}h2{{font-size:1.15rem;color:#006857}}
    main{{display:grid;grid-template-columns:1fr 1fr;gap:1rem}}small{{font-size:.9rem}}summary{{cursor:pointer;font-weight:650}}
    table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:.85rem}}td,th{{padding:.35rem .3rem;text-align:right;border-bottom:1px solid #d6e2df}}
    td{{white-space:nowrap}}th{{cursor:pointer;user-select:none;vertical-align:bottom}}th[aria-sort=ascending]::after{{content:" ▲"}}th[aria-sort=descending]::after{{content:" ▼"}}
    tr.own td{{font-weight:700}}a.yf{{text-decoration:none;margin-left:.25em;font-weight:400}}a.yf::after{{content:"↗"}}td.up{{color:#0a7a4a}}td.down{{color:#b3261e}}
    .copy{{float:right;font:inherit;font-size:.85rem;padding:.2rem .6rem;border:1px solid #9bb;border-radius:6px;background:#f6faf9;cursor:pointer}}
    td:first-child,th:first-child{{text-align:left}}@media(max-width:760px){{main{{display:block}}}}@media print{{article{{break-inside:avoid}}}}
    </style><header>FINWIZ &nbsp; / &nbsp; {review.as_of:%d.%m.%Y} &nbsp; / &nbsp; Valorisation en EUR · Devise du portefeuille {escape(review.base_currency)}
    <h1>{_fmt_eur(total if len(held) > len(unpriced) else None)} · {"sous-total valorisé" if unpriced else "portefeuille"}</h1>
    {len(held) - len(unpriced)}/{len(held)} valorisées{watched} · {len(holdings) - len(pending)}/{len(holdings)} notées · Score pondéré des positions notées et valorisées — {score_label}
    {missing}</header>
    {_mood_block(inputs.market)}
    <article><h2>Où affecter le prochain versement ?</h2>{_allocation(review, inputs, concentration)}</article>
    <main><article><h2>À revoir en priorité</h2>
    <p>{review_count} positions notées D ou F. Le modèle émet {sell_count} signaux de vente sur le portefeuille.</p>
    {items}
    <p>Comparer le maintien au produit net d’un allègement. Aucun montant de vente établi sans valorisation et poids cible.
    Une note faible ne mesure pas une perte.</p></article>
    <article><h2>Où se concentre le risque ?</h2>{exposure_html}</article></main>
    <article><h2>Quel indice comparer ?</h2>{"Référence choisie — " + escape(benchmark) + "." if benchmark else "Référence à choisir selon le mandat."}
    <p>Actions mondiales avec émergents — MSCI ACWI ou FTSE All-World. Marchés développés — MSCI World. Actions américaines — S&amp;P 500.</p>
    Pour un portefeuille mixte, pondérer les références par poche. Avant d’ajouter un ETF, comparer les doublons, les frais et l’écart de suivi avec le fonds déjà détenu.{_fund_options(inputs)}</article>
    <article><h2>Vos lignes face à un ETF monde</h2>{_benchmark_block(review, inputs.benchmark_gaps)}</article>
    <article><h2>Prix et performance</h2>{_metrics(inputs)}</article>
    <details open><summary>Voir les {len(holdings)} positions et leurs seuils techniques</summary>
    {_positions_intro(holdings)}
    <table><thead><tr><th>Titre</th><th>Classe</th><th>Note</th><th>Valeur</th><th>Devise</th><th>Cours</th><th>Objectif</th><th>Δ Objectif</th><th>Protection</th><th>Δ Protection</th></tr></thead>
    <tbody>{"".join(_price_row(h) for h in ranked)}</tbody></table></details><footer><small>{escape(provenance)}</small></footer>{_TABLE_SCRIPT}</html>"""
