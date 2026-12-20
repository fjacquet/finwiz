"""Replacement leads under « À revoir en priorité » of the decision page."""

from datetime import UTC, datetime

from finwiz.reporting.sections.decision_summary import decision_page
from finwiz.schemas.portfolio_review import PortfolioReview

_START = "À revoir en priorité"
_END = "Où se concentre le risque"
CAVEAT = "Une piste est un point de départ pour une revue, pas un ordre d’arbitrage."


def _alt(ticker: str, score: float) -> dict:
    return {
        "ticker": ticker,
        "name": ticker,
        "asset_class": "stock",
        "composite_score": score,
        "grade": "A",
        "grade_description": "x",
        "recommended_action": "x",
        "risk_score_standardized": 1.0,
    }


def _holding(ticker: str, grade: str, value: float, score: float = 0.3, alts: tuple[dict, ...] = (), confidence: str = "high") -> dict:
    return {
        "asset_class": "stock",
        "name": ticker,
        "ticker": ticker,
        "currency": "EUR",
        "decision": "SELL",
        "composite_score": score,
        "grade": grade,
        "grade_description": "x",
        "recommended_action": "x",
        "risk": {"score": 0.3, "level": "Low"},
        "eur_value": value,
        "confidence": confidence,
        "alternatives": list(alts),
    }


def _section(*holdings: dict) -> str:
    review = PortfolioReview(as_of=datetime(2026, 12, 18, tzinfo=UTC), holdings=list(holdings))
    return decision_page(review).split(_START)[1].split(_END)[0]


def test_alternative_shown_under_weak_holding() -> None:
    html = _section(_holding("WEAK", "D", 500.0, 0.3, (_alt("LOW", 0.5), _alt("BEST", 0.8123))))
    assert "Piste de remplacement : BEST (score de découverte 0,81)." in html
    assert "contre" not in html
    assert "LOW (" not in html
    assert CAVEAT in html
    assert "sans piste de remplacement" not in html


def test_weak_holdings_without_alternative_are_named() -> None:
    html = _section(
        _holding("AAA", "F", 900.0, 0.2, (_alt("REP", 0.7),)),
        _holding("BBB", "D", 800.0),
        _holding("CCC", "D", 700.0),
        _holding("DDD", "F", 600.0),
        _holding("EEE", "D", 100.0),
    )
    assert "4 lignes faibles sans piste de remplacement : BBB, CCC, DDD, EEE." in html
    assert "<b>EEE</b>" in html  # no cap at three lines


def test_single_weak_line_without_alternative_is_singular_and_has_no_caveat() -> None:
    html = _section(_holding("AAA", "D", 900.0))
    assert "1 ligne faible sans piste de remplacement : AAA." in html
    assert CAVEAT not in html


def test_hold_grade_holding_shows_no_alternative() -> None:
    html = _section(_holding("KEEPER", "B", 900.0, 0.7, (_alt("REP", 0.9),)))
    assert "Piste de remplacement" not in html
    assert "sans piste de remplacement" not in html
    assert CAVEAT not in html


def test_low_confidence_weak_lines_are_named_not_listed() -> None:
    html = _section(
        _holding("AAA", "D", 900.0),
        _holding("LOW1", "F", 800.0, confidence="low"),
        _holding("LOW2", "D", 700.0, confidence="low"),
    )
    assert "<b>LOW1</b>" not in html
    assert "1 ligne faible sans piste de remplacement : AAA." in html
    assert "2 lignes faibles à confiance faible, non listées : LOW1, LOW2." in html


def test_single_low_confidence_line_is_singular() -> None:
    html = _section(_holding("LOW1", "F", 800.0, confidence="low"))
    assert "1 ligne faible à confiance faible, non listée : LOW1." in html
    assert "sans piste de remplacement" not in html


def test_header_says_d_or_f() -> None:
    assert "positions notées D ou F" in _section(_holding("AAA", "D", 900.0))
