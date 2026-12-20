"""Positions table of the decision page: gaps to thresholds, held lines, sort and copy."""

from datetime import UTC, datetime

from finwiz.reporting.sections.decision_summary import decision_page
from finwiz.schemas.decisions import BenchmarkGap, DecisionInputs
from finwiz.schemas.portfolio_review import PortfolioReview, PriceTargets

_RISK = {"score": 0.3, "level": "Low"}
_START = "Voir les"


def _holding(ticker: str, quantity: float | None, eur_value: float | None, targets: PriceTargets | None = None) -> dict:
    return {
        "asset_class": "stock",
        "name": ticker,
        "ticker": ticker,
        "currency": "USD",
        "decision": "KEEP",
        "composite_score": 0.5,
        "grade": "B",
        "grade_description": "x",
        "recommended_action": "x",
        "risk": _RISK,
        "quantity": quantity,
        "eur_value": eur_value,
        "price_targets": targets,
    }


def _targets(price: float, up: float, down: float, day: int = 18) -> PriceTargets:
    return PriceTargets(
        current_price=price,
        currency="USD",
        buy_target_primary=up,
        sell_target_primary=down,
        buy_rationale="Scenario",
        sell_rationale="Protection",
        data_as_of=datetime(2026, 12, day, tzinfo=UTC),
    )


def _review(*holdings: dict) -> PortfolioReview:
    return PortfolioReview(as_of=datetime(2026, 12, 18, tzinfo=UTC), holdings=list(holdings))


def _table(html: str) -> str:
    return html.split(_START)[1].split("</details>")[0]


def test_gaps_to_target_and_protection_in_percent_of_price() -> None:
    table = _table(decision_page(_review(_holding("AAA", 10, 1000.0, _targets(100, 104.5, 99.2)))))
    assert "<th>Devise</th><th>Cours</th><th>Objectif</th><th>Δ Objectif</th><th>Protection</th><th>Δ Protection</th>" in table
    assert '<td>USD</td><td data-v="100.0">100,0000</td><td data-v="104.5">104,5000</td>' in table
    assert '<td data-v="4.5" class="up">+4,50 %</td>' in table
    assert '<td data-v="-0.8" class="down">−0,80 %</td>' in table


def test_missing_threshold_has_no_gap() -> None:
    targets = _targets(100, 104.5, 99.2)
    targets.sell_target_primary = None
    table = _table(decision_page(_review(_holding("AAA", 10, 1000.0, targets))))
    assert "+4,50 %" in table and table.count("<td>—</td>") == 2


def test_held_lines_are_marked_and_watched_values_are_not() -> None:
    review = _review(_holding("HELD", 10, 1000.0), _holding("SEEN", None, None))
    html = decision_page(review, DecisionInputs(benchmark_gaps=[BenchmarkGap(ticker="HELD", benchmark="VWRA.L", gaps={1: 0.01, 3: 0.02, 5: None})]))
    assert html.count('<tr class="own"><td><a href="stock/HELD_report.html">HELD</a><a class="yf"') == 2
    assert '<tr><td><a href="stock/SEEN_report.html">SEEN</a><a class="yf"' in _table(html)
    assert "1 lignes détenues" not in html and "1 ligne détenue" in html


def test_single_reference_date_moves_out_of_the_table() -> None:
    table = _table(decision_page(_review(_holding("AAA", 10, 1000.0, _targets(100, 104, 99)))))
    assert "Cours de référence au 18.12.2026." in table and "<th>Date</th>" not in table


def test_date_range_when_quotes_differ() -> None:
    review = _review(_holding("AAA", 10, 1000.0, _targets(100, 104, 99, day=17)), _holding("BBB", 10, 900.0, _targets(50, 52, 49)))
    assert "Cours de référence du 17.12.2026 au 18.12.2026." in _table(decision_page(review))


def test_tables_are_sortable_and_copyable_and_open() -> None:
    html = decision_page(_review(_holding("AAA", 10, 1000.0, _targets(100, 104, 99))))
    assert html.count("<script>") == 1 and "Copier le tableau" in html and "aria-sort" in html
    assert "<details open>" in html


def test_graded_tickers_link_to_their_detailed_report_and_pending_ones_do_not() -> None:
    pending = _holding("WAIT", 10, 500.0)
    pending["grade"] = "N/A"
    review = _review(_holding("AAA", 10, 1000.0), pending)
    html = decision_page(review, DecisionInputs(benchmark_gaps=[BenchmarkGap(ticker="AAA", benchmark="VWRA.L", gaps={1: 0.01, 3: 0.02, 5: None})]))
    assert html.count('<td><a href="stock/AAA_report.html">AAA</a><a class="yf"') == 2
    assert '<td>WAIT<a class="yf"' in _table(html) and "WAIT_report" not in html


def test_every_ticker_links_to_yahoo_finance_without_changing_copied_text() -> None:
    pending = _holding("^GSPC", 10, 500.0)
    pending["grade"] = "N/A"
    table = _table(decision_page(_review(_holding("AAA", 10, 1000.0), pending)))
    assert '<a class="yf" href="https://finance.yahoo.com/quote/AAA" target="_blank" rel="noopener" title="AAA sur Yahoo Finance" aria-label="AAA sur Yahoo Finance"></a>' in table
    assert 'href="https://finance.yahoo.com/quote/%5EGSPC"' in table
