"""Block « Vos lignes face à un ETF monde » of the decision page."""

import re
from datetime import UTC, datetime

from finwiz.reporting.sections.decision_summary import decision_page
from finwiz.schemas.decisions import BenchmarkGap, DecisionInputs
from finwiz.schemas.portfolio_review import PortfolioReview

_RISK = {"score": 0.3, "level": "Low"}
_START = "Vos lignes face à un ETF monde"
_END = "Prix et performance"


def _holding(ticker: str, grade: str = "B") -> dict:
    return {
        "asset_class": "stock",
        "name": ticker,
        "ticker": ticker,
        "currency": "EUR",
        "decision": "KEEP",
        "composite_score": 0.5,
        "grade": grade,
        "grade_description": "x",
        "recommended_action": "x",
        "risk": _RISK,
        "eur_value": 100.0,
    }


def _review(*tickers: str) -> PortfolioReview:
    return PortfolioReview(as_of=datetime(2026, 12, 18, tzinfo=UTC), holdings=[_holding(t, "C") for t in tickers])


def _block(html: str) -> str:
    return html.split(_START)[1].split(_END)[0]


def _page(gaps: list[BenchmarkGap], *tickers: str) -> str:
    return decision_page(_review(*tickers), DecisionInputs(benchmark_gaps=gaps))


GAPS = [
    BenchmarkGap(ticker="AAA", benchmark="VWRA.L", gaps={1: 0.02, 3: 0.06, 5: 0.10}),
    BenchmarkGap(ticker="BBB", benchmark="VWRA.L", gaps={1: -0.01, 3: -0.032, 5: None}),
    BenchmarkGap(ticker="CCC", benchmark="VWRA.L", gaps={1: None, 3: None, 5: None}),
]


def test_block_counts_lines_behind_index() -> None:
    assert "1 ligne sur 2 fait moins bien que l’indice sur 3 ans." in _block(_page(GAPS, "AAA", "BBB", "CCC"))


def test_rows_sorted_worst_first() -> None:
    block = _block(_page(GAPS, "AAA", "BBB", "CCC"))
    assert block.index("BBB") < block.index("AAA") < block.index("CCC")
    assert "+6,0" in block and "−3,2" in block


def test_missing_period_renders_dash() -> None:
    assert "<td>—</td>" in _block(_page(GAPS, "AAA", "BBB", "CCC"))


def test_empty_gaps_says_unavailable() -> None:
    block = _block(_page([], "AAA"))
    assert "Comparaison indisponible." in block
    assert "Une performance passée ne prédit pas la suivante. Un écart négatif déclenche une revue, pas un ordre." in block


def test_rest_of_page_unchanged_by_empty_inputs() -> None:
    review = _review("AAA")
    cut = lambda html: re.sub(r"<article><h2>Vos lignes.*?</article>", "", html, flags=re.DOTALL)  # noqa: E731
    without = decision_page(review, None)
    with_empty = decision_page(review, DecisionInputs(benchmark_gaps=[]))
    assert cut(without) == cut(with_empty) != without


def _head(gaps: list[BenchmarkGap]) -> str:
    return _block(_page(gaps, *[g.ticker for g in gaps])).split("</p>")[0]


def _g(ticker: str, three: float | None) -> BenchmarkGap:
    return BenchmarkGap(ticker=ticker, benchmark="W", gaps={1: None, 3: three, 5: None})


def test_head_when_no_three_year_history() -> None:
    assert "Aucune ligne n’a 3 ans d’historique comparable." in _head([_g("AAA", None)])


def test_head_none_behind() -> None:
    assert "Aucune ligne sur 2 ne fait moins bien que l’indice sur 3 ans." in _head([_g("AAA", 0.01), _g("BBB", 0.02)])


def test_head_plural_behind() -> None:
    gaps = [_g("AAA", -0.01), _g("BBB", -0.02), _g("CCC", 0.02)]
    assert "2 lignes sur 3 font moins bien que l’indice sur 3 ans." in _head(gaps)


def test_gap_rounding_to_zero_has_no_sign() -> None:
    block = _block(_page([_g("AAA", -0.0001), _g("BBB", 0.0001)], "AAA", "BBB"))
    assert "<td>0,0</td>" in block and "−0,0" not in block and "+0,0" not in block


def test_note_column_matches_ticker_case_insensitively() -> None:
    block = _block(_page([_g("aaa", 0.01), _g("ZZZ", 0.02)], "AAA"))
    assert '<td><a href="stock/AAA_report.html">aaa</a></td><td>C</td>' in block
    assert "<td>ZZZ</td><td>—</td>" in block
