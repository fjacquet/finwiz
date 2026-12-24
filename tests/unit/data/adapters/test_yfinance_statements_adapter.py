"""Ratios computed from the published annual accounts, for companies Yahoo gives no ready-made ratio for."""

import asyncio
from datetime import datetime, timedelta

import pandas as pd
import pytest

from finwiz.data.adapters.base_adapter import DataAcquisitionError
from finwiz.data.adapters.yfinance_adapter import YFinanceStatementsAdapter
from finwiz.data.data_source_orchestrator import DataSourceOrchestrator


def _frame(rows: dict[str, list[float | None]], age_days: int = 200) -> pd.DataFrame:
    """Annual statement as yfinance returns it: one row per line item, latest year first."""
    latest = datetime.now() - timedelta(days=age_days)
    years = [pd.Timestamp(latest - timedelta(days=365 * i)) for i in range(2)]
    return pd.DataFrame.from_dict(rows, orient="index", columns=years, dtype=float)


INCOME = {"Total Revenue": [26_000.0, 27_000.0], "Net Income": [1_665.0, 1_884.0]}
BALANCE = {"Stockholders Equity": [18_000.0, 18_600.0], "Total Debt": [6_600.0, 7_400.0]}


@pytest.fixture
def accounts(mocker):
    """Serve the given statements; the info endpoint knows the symbol but holds no ratio."""

    def serve(income=None, balance=None, age_days=200):
        ticker = mocker.patch("finwiz.data.adapters.yfinance_adapter.yf.Ticker").return_value
        ticker.info = {"symbol": "ABC.PA"}
        ticker.income_stmt = _frame(INCOME if income is None else income, age_days)
        ticker.balance_sheet = _frame(BALANCE if balance is None else balance, age_days)

    return serve


def _fetch():
    return asyncio.run(YFinanceStatementsAdapter().get_fundamental_data("ABC.PA"))


def test_ratios_come_from_the_latest_annual_accounts(accounts):
    accounts()
    data = _fetch()
    assert data.return_on_equity == pytest.approx(1_665 / 18_000)
    assert data.debt_to_equity == pytest.approx(6_600 / 18_000)
    assert data.revenue_growth == pytest.approx(26_000 / 27_000 - 1)
    assert data.profit_margin == pytest.approx(1_665 / 26_000)


def test_missing_line_leaves_only_its_ratios_empty(accounts):
    accounts(balance={"Stockholders Equity": [18_000.0, 18_600.0]})
    data = _fetch()
    assert data.debt_to_equity is None
    assert data.return_on_equity is not None


def test_blank_latest_year_is_not_replaced_by_the_previous_one(accounts):
    accounts(income={"Total Revenue": [None, 27_000.0], "Net Income": [None, 1_884.0]})
    assert _fetch().get_available_fields() == ["debt_to_equity"]


def test_negative_equity_gives_no_equity_ratio(accounts):
    """A loss divided by negative equity would read as a healthy return."""
    accounts(income={"Total Revenue": [100.0, 90.0], "Net Income": [-10.0, 5.0]}, balance={"Stockholders Equity": [-50.0, 10.0], "Total Debt": [80.0, 70.0]})
    data = _fetch()
    assert data.return_on_equity is None
    assert data.debt_to_equity is None
    assert data.profit_margin == pytest.approx(-0.1)


def test_accounts_older_than_eighteen_months_are_refused(accounts):
    accounts(age_days=600)
    with pytest.raises(DataAcquisitionError):
        _fetch()


def test_no_accounts_is_a_failure_not_a_zero(accounts, mocker):
    accounts()
    ticker = mocker.patch("finwiz.data.adapters.yfinance_adapter.yf.Ticker").return_value
    ticker.income_stmt = ticker.balance_sheet = pd.DataFrame()
    with pytest.raises(DataAcquisitionError):
        _fetch()


def _only_yahoo(mocker) -> DataSourceOrchestrator:
    orchestrator = DataSourceOrchestrator()
    for adapter in orchestrator.adapters:
        if not adapter.source_name.startswith("yfinance"):
            mocker.patch.object(adapter, "is_available", return_value=False)
    return orchestrator


def test_orchestrator_uses_the_accounts_when_no_source_has_the_ratios(accounts, mocker):
    accounts()
    result = asyncio.run(_only_yahoo(mocker).get_fundamental_data("ABC.PA"))
    assert result.is_complete()
    assert result.lineage.return_on_equity_source == "YFinance annual accounts"


def test_ready_made_ratio_wins_over_the_accounts(accounts, mocker):
    accounts()
    mocker.patch("finwiz.data.adapters.yfinance_adapter.yf.Ticker").return_value.configure_mock(
        info={"symbol": "ABC.PA", "returnOnEquity": 0.2}, income_stmt=_frame(INCOME), balance_sheet=_frame(BALANCE)
    )
    result = asyncio.run(_only_yahoo(mocker).get_fundamental_data("ABC.PA"))
    assert result.return_on_equity == 0.2
    assert result.lineage.return_on_equity_source == "YFinance"
    assert result.lineage.profit_margin_source == "YFinance annual accounts"
