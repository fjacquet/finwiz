"""Collection of the market mood: VIX, world index, headline sentiment. Never raises."""

from __future__ import annotations

from finwiz.orchestrators.reporting import enrichment
from finwiz.orchestrators.reporting.enrichment import collect_market_mood

SENTIMENT = {"AAA": {"bullish_count": 3, "bearish_count": 1}, "BBB": {"bullish_count": 1, "bearish_count": 1}}


def _patch(mocker, vix, index) -> None:
    mocker.patch.object(enrichment, "_fetch_vix", return_value=vix)
    mocker.patch.object(enrichment, "get_returns", return_value=index)


def test_all_signals_collected(mocker) -> None:
    _patch(mocker, 18.4, {"VWRA.L": [0.001] * 250})
    mood = collect_market_mood(SENTIMENT)
    assert mood is not None
    assert (mood.vix, mood.above_200d, mood.bullish_share) == (18.4, True, 4 / 6)


def test_vix_fetch_failing_gives_vix_none(mocker) -> None:
    _patch(mocker, None, {"VWRA.L": [0.001] * 250})
    mood = collect_market_mood(None)
    assert mood is not None and mood.vix is None and mood.above_200d is True


def test_missing_index_series_gives_none_signals(mocker) -> None:
    _patch(mocker, 18.4, {})
    mood = collect_market_mood(None)
    assert mood is not None and mood.vix == 18.4 and mood.above_200d is None and mood.index_return_3m is None


def test_all_none_gives_none(mocker) -> None:
    _patch(mocker, None, {})
    assert collect_market_mood(None) is None


def test_get_returns_raising_gives_none(mocker) -> None:
    mocker.patch.object(enrichment, "_fetch_vix", return_value=None)
    mocker.patch.object(enrichment, "get_returns", side_effect=RuntimeError("boom"))
    assert collect_market_mood(None) is None


def test_bad_sentiment_entries_count_as_zero(mocker) -> None:
    _patch(mocker, 18.4, {})
    mood = collect_market_mood({"AAA": {"bullish_count": None, "bearish_count": 2}, "BBB": "oops", "CCC": {"bullish_count": 2, "bearish_count": 0}})
    assert mood is not None and mood.bullish_share == 0.5
