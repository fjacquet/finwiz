"""Collection of per-holding gaps versus a world ETF in the holding's own currency."""

from __future__ import annotations

from finwiz.orchestrators.reporting import enrichment
from finwiz.orchestrators.reporting.enrichment import WORLD_ETF_BY_CURRENCY, collect_benchmark_gaps
from finwiz.schemas.portfolio_review import PortfolioReview

_RISK = {"score": 0.3, "level": "Low"}


def _series(daily: float, n: int = 1400) -> list[float]:
    return [daily] * n


def _holding(ticker: str, currency: str | None = "USD", grade: str = "B", asset_class: str = "stock") -> dict:
    return {
        "asset_class": asset_class,
        "name": ticker,
        "ticker": ticker,
        "currency": "EUR",
        "decision": "KEEP",
        "composite_score": 0.5,
        "grade": grade,
        "grade_description": "x",
        "recommended_action": "x",
        "risk": _RISK,
        "native_currency": currency,
        "quantity": 10.0,
    }


def _review(*holdings: dict) -> PortfolioReview:
    return PortfolioReview.model_construct(holdings=[enrichment.HoldingDecision.model_validate(h) for h in holdings])


def _fake_get_returns(available: dict[str, list[float]]):
    def fake(tickers, asset_class="stock", period="6mo"):
        assert period == "5y"
        return {t.upper(): available[t.upper()] for t in tickers if t.upper() in available}

    return fake


def test_line_compared_in_its_own_currency(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"NESN.SW": _series(0.001), "VWRL.SW": _series(0.0005)}))
    gaps = collect_benchmark_gaps(_review(_holding("NESN.SW", "CHF")))
    assert [(g.ticker, g.benchmark) for g in gaps] == [("NESN.SW", "VWRL.SW")]
    assert gaps[0].gaps[1] is not None and gaps[0].gaps[1] > 0


def test_gbp_pence_uses_gbp_listing(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"SHEL.L": _series(0.001), "VWRP.L": _series(0.0005)}))
    gaps = collect_benchmark_gaps(_review(_holding("SHEL.L", "GBp")))
    assert [g.benchmark for g in gaps] == [WORLD_ETF_BY_CURRENCY["GBP"]]


def test_falls_back_to_price_target_currency(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"AAA": _series(0.001), "VWRA.L": _series(0.0005)}))
    h = _holding("AAA", None)
    h["price_targets"] = {"currency": "USD", "current_price": 1.0, "data_as_of": "2026-12-01T00:00:00"}
    assert len(collect_benchmark_gaps(_review(h))) == 1


def test_unknown_currency_skipped(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"X": _series(0.001), "VWRA.L": _series(0.0005)}))
    assert collect_benchmark_gaps(_review(_holding("X", "JPY"))) == []


def test_pending_holding_skipped(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"X": _series(0.001), "VWRA.L": _series(0.0005)}))
    assert collect_benchmark_gaps(_review(_holding("X", "USD", grade="N/A"))) == []


def test_index_download_failure_returns_empty_list(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"X": _series(0.001)}))
    assert collect_benchmark_gaps(_review(_holding("X", "USD"))) == []


def test_missing_own_series_skipped(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"VWRA.L": _series(0.0005)}))
    assert collect_benchmark_gaps(_review(_holding("X", "USD"))) == []


def test_crypto_uses_365_days(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"BTC-USD": _series(0.001), "VWRA.L": _series(0.0005)}))
    spy = mocker.patch.object(enrichment, "benchmark_gap", wraps=enrichment.benchmark_gap)
    collect_benchmark_gaps(_review(_holding("BTC-USD", "USD", asset_class="crypto")))
    assert spy.call_args.args[-1] == 365


def test_missing_index_skips_only_that_currency(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"AAA": _series(0.001), "BBB": _series(0.001), "VWRA.L": _series(0.0005)}))
    gaps = collect_benchmark_gaps(_review(_holding("AAA", "USD"), _holding("BBB", "CHF")))
    assert [g.ticker for g in gaps] == ["AAA"]


def test_watched_value_skipped(mocker) -> None:
    mocker.patch.object(enrichment, "get_returns", side_effect=_fake_get_returns({"X": _series(0.001), "VWRA.L": _series(0.0005)}))
    watched = _holding("X", "USD")
    watched["quantity"] = None
    assert collect_benchmark_gaps(_review(watched)) == []
