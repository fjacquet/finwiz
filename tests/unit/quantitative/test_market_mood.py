"""Market mood: VIX label, index versus its 200-day mean, share of positive headlines."""

import pytest

from finwiz.quantitative.decisions import market_mood


@pytest.mark.parametrize(("vix", "label"), [(14.9, "calme"), (15, "normal"), (24.9, "normal"), (25, "tendu"), (35, "stress")])
def test_vix_labels_at_boundaries(vix: float, label: str) -> None:
    assert market_mood(vix, [], 0, 0).vix_label == label


def test_above_200d_none_under_200_points() -> None:
    assert market_mood(None, [0.001] * 199, 0, 0).above_200d is None


def test_above_200d_follows_trend() -> None:
    assert market_mood(None, [0.001] * 200, 0, 0).above_200d is True
    assert market_mood(None, [-0.001] * 200, 0, 0).above_200d is False


def test_return_3m_is_last_63_days_compounded() -> None:
    mood = market_mood(None, [0.5] * 10 + [0.001] * 63, 0, 0)
    assert mood.index_return_3m == pytest.approx(1.001**63 - 1)
    assert market_mood(None, [0.001] * 62, 0, 0).index_return_3m is None


def test_bullish_share_none_without_articles() -> None:
    assert market_mood(None, [], 0, 0).bullish_share is None
    assert market_mood(None, [], 3, 1).bullish_share == 0.75


def test_non_finite_inputs_become_none() -> None:
    mood = market_mood(float("nan"), [float("nan")] * 200, 0, 0)
    assert (mood.vix, mood.vix_label, mood.above_200d, mood.index_return_3m) == (None, None, None, None)


def test_negative_count_gives_no_share() -> None:
    assert market_mood(None, [], 3, -1).bullish_share is None
    assert market_mood(None, [], -1, 3).bullish_share is None
