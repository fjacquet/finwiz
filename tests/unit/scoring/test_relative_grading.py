"""Relative grading: letters by rank within an asset class, rare and reasoned SELL."""

from finwiz.scoring.grading_system import letter_to_grade_info, score_to_grade
from finwiz.scoring.relative_grading import GradeInput, grade_portfolio


def _items(scores, asset_class="stock", ai=None):
    return [GradeInput(f"T{i}", asset_class, s, score_to_grade(s).grade, ai) for i, s in enumerate(scores)]


def _twenty(last=0.61):
    scores = [0.80 - 0.01 * i for i in range(19)] + [last]
    return scores


def test_twenty_ranked_holdings_spread_over_letters():
    out = grade_portfolio(_items([0.80 - 0.01 * i for i in range(20)]))
    assert out["T0"].grade == "A+"
    assert out["T1"].grade == out["T2"].grade == "A"
    assert out["T19"].grade == "F"
    assert {o.basis for o in out.values()} == {"relative"}


def test_nine_holdings_keep_absolute_letters():
    items = _items([0.80 - 0.03 * i for i in range(9)])
    out = grade_portfolio(items)
    assert all(out[i.ticker].grade == i.absolute_grade for i in items)
    assert {o.basis for o in out.values()} == {"absolute"}


def test_ten_holdings_are_ranked():
    out = grade_portfolio(_items([0.80 - 0.01 * i for i in range(10)]))
    assert {o.basis for o in out.values()} == {"relative"}


def test_ties_share_a_letter():
    out = grade_portfolio(_items([0.80, 0.80] + [0.70 - 0.01 * i for i in range(10)]))
    assert out["T0"].grade == out["T1"].grade


def test_sell_needs_bottom_decile_and_a_reason():
    out = grade_portfolio(_items(_twenty(last=0.45)))
    assert out["T19"].recommendation == "SELL"
    assert out["T19"].reason == "score absolu < 0,50"

    items = _items(_twenty(last=0.60))
    items[-1] = GradeInput("T19", "stock", 0.60, "D", "SELL")
    out = grade_portfolio(items)
    assert out["T19"].recommendation == "SELL"
    assert out["T19"].reason == "analyse IA : vendre"

    out = grade_portfolio(_items(_twenty(last=0.60)))
    assert out["T19"].recommendation == "HOLD"
    assert out["T19"].reason is None


def test_both_sell_reasons_are_joined():
    items = _items(_twenty(last=0.45))
    items[-1] = GradeInput("T19", "stock", 0.45, "F", "SELL")
    assert grade_portfolio(items)["T19"].reason == "score absolu < 0,50 ; analyse IA : vendre"


def test_ai_sell_mid_class_stays_hold():
    items = _items([0.80 - 0.01 * i for i in range(20)])
    items[10] = GradeInput("T10", "stock", items[10].composite_score, items[10].absolute_grade, "SELL")
    assert grade_portfolio(items)["T10"].recommendation == "HOLD"


def test_buy_needs_top_and_absolute_strength():
    assert grade_portfolio(_items([0.80 - 0.01 * i for i in range(20)]))["T0"].recommendation == "BUY"
    assert grade_portfolio(_items([0.70 - 0.01 * i for i in range(20)]))["T0"].recommendation == "HOLD"


def test_pending_is_not_ranked():
    items = _items([0.80 - 0.01 * i for i in range(20)])
    before = {t: o.grade for t, o in grade_portfolio(items).items()}
    out = grade_portfolio([*items, GradeInput("PEND", "stock", 0.0, "N/A", None)])
    assert "PEND" not in out
    assert {t: o.grade for t, o in out.items()} == before


def test_absolute_group_sells_below_half():
    out = grade_portfolio(_items([0.80, 0.70, 0.66, 0.55, 0.45], asset_class="crypto"))
    assert out["T4"].recommendation == "SELL"
    assert out["T4"].reason == "score absolu < 0,50"
    assert out["T3"].recommendation == "HOLD"
    assert out["T0"].recommendation == "HOLD"


def test_letter_to_grade_info_matches_score_table():
    assert letter_to_grade_info("B").description == score_to_grade(0.75).description
    assert letter_to_grade_info("F").grade == "F"
