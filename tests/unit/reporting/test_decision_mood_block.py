"""Block « Humeur du marché » of the decision page."""

from datetime import UTC, datetime

from finwiz.reporting.sections.decision_summary import decision_page
from finwiz.schemas.decisions import DecisionInputs, MarketMood
from finwiz.schemas.portfolio_review import PortfolioReview

_RISK = {"score": 0.3, "level": "Low"}
_HEADING = "Humeur du marché"
_HOLDING = {
    "asset_class": "stock",
    "name": "AAA",
    "ticker": "AAA",
    "currency": "EUR",
    "decision": "KEEP",
    "composite_score": 0.5,
    "grade": "C",
    "grade_description": "x",
    "recommended_action": "x",
    "risk": _RISK,
    "eur_value": 100.0,
}


def _page(market: MarketMood | None) -> str:
    review = PortfolioReview(as_of=datetime(2026, 12, 18, tzinfo=UTC), holdings=[_HOLDING])
    return decision_page(review, DecisionInputs(market=market))


def _block(html: str) -> str:
    return html.split(_HEADING)[1].split("</article>")[0]


FULL = MarketMood(vix=18.4, vix_label="normal", above_200d=True, index_return_3m=0.042, bullish_share=0.62)


def test_full_block_has_three_lines_and_caveat_first_on_page() -> None:
    html = _page(FULL)
    block = _block(html)
    assert "VIX à 18,4 : marché normal." in block
    assert "L’indice monde est au-dessus de sa moyenne 200 jours (+4,2 % sur 3 mois)." in block
    assert "Presse sur vos valeurs : 62 % de titres positifs parmi les titres tranchés (neutres exclus)." in block
    assert "Indicateurs de contexte, pas un signal d’achat ou de vente." in block
    assert html.index(_HEADING) < html.index("Où affecter le prochain versement")


def test_block_omits_missing_signals() -> None:
    block = _block(_page(MarketMood(vix=None, vix_label=None, above_200d=False, index_return_3m=None, bullish_share=None)))
    assert "L’indice monde est en dessous de sa moyenne 200 jours." in block
    assert "VIX" not in block and "Presse" not in block


def test_block_absent_when_mood_is_none_or_empty() -> None:
    assert _HEADING not in _page(None)
    assert _HEADING not in _page(MarketMood(vix=None, vix_label=None, above_200d=None, index_return_3m=3.0, bullish_share=None))


def test_stress_wording_others_unchanged() -> None:
    assert "VIX à 38,0 : marché en stress." in _block(_page(MarketMood(vix=38.0, vix_label="stress")))
    assert "VIX à 12,0 : marché calme." in _block(_page(MarketMood(vix=12.0, vix_label="calme")))


def test_vix_line_needs_label() -> None:
    block = _block(_page(MarketMood(vix=18.0, above_200d=True)))
    assert "VIX" not in block and "None" not in block
