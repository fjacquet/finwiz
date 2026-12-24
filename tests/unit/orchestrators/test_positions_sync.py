"""The shared positions table replaces the CSV files, or leaves them alone."""

import httpx
import pytest

from finwiz.orchestrators import positions_sync
from finwiz.orchestrators.portfolio_holdings_processor import PortfolioHoldingsProcessor, PortfolioInputError
from finwiz.orchestrators.positions_sync import sync_positions

ROWS = [
    {"name": "Apple, Inc", "ticker": "AAPL", "type": "stock", "currency": "USD", "active": True, "quantity": "1.5", "search": "Apple"},
    {"name": "World", "ticker": "IWDA.AS", "type": "etf", "currency": "EUR", "active": None, "quantity": None, "search": None},
    {"name": "Old", "ticker": "OLD", "type": "etf", "currency": "EUR", "active": False, "quantity": "", "search": ""},
    {"name": "Bitcoin", "ticker": "BTC", "type": "crypto", "currency": "", "active": True, "quantity": "", "search": ""},
]


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    for name in ("STOCK", "ETF", "CRYPTO"):
        monkeypatch.delenv(f"PORTFOLIO_{name}_CSV", raising=False)
        (tmp_path / f"{name.lower()}.csv").write_text("Name,Ticker\nprevious,PREV\n", encoding="utf-8")
    monkeypatch.setenv("POSITIONS_URL", "https://n8n.test/webhook/positions")
    monkeypatch.setenv("POSITIONS_TOKEN", "secret")
    return tmp_path


@pytest.fixture
def answer(mocker):
    def _answer(status=200, **kwargs):
        response = httpx.Response(status, request=httpx.Request("GET", "https://n8n.test"), **kwargs)
        return mocker.patch.object(positions_sync.httpx, "get", return_value=response)

    return _answer


def _untouched(data_dir):
    return all((data_dir / f"{n}.csv").read_text(encoding="utf-8").endswith("PREV\n") for n in ("stock", "etf", "crypto")) and not list(data_dir.glob("*.bak"))


def test_table_replaces_the_files_the_loader_reads(data_dir, answer):
    get = answer(json=ROWS)
    sync_positions(data_dir)

    holdings = PortfolioHoldingsProcessor().load_all_holdings(data_dir / "stock.csv", data_dir / "etf.csv", data_dir / "crypto.csv")
    assert [(h.name, h.ticker, h.asset_class, h.currency, h.quantity) for h in holdings] == [
        ("Apple, Inc", "AAPL", "stock", "USD", 1.5),
        ("World", "IWDA.AS", "etf", "EUR", None),
        ("Bitcoin", "BTC-USD", "crypto", "USD", None),
    ]
    assert get.call_args.kwargs["headers"] == {"X-Positions-Token": "secret"}
    assert "PREV" in (data_dir / "stock.csv.bak").read_text(encoding="utf-8")


def test_unchanged_table_keeps_the_last_different_backup(data_dir, answer):
    answer(json=ROWS)
    sync_positions(data_dir)
    sync_positions(data_dir)
    assert "PREV" in (data_dir / "stock.csv.bak").read_text(encoding="utf-8")


def test_no_crypto_leaves_a_header_only_file(data_dir, answer):
    answer(json=ROWS[:2])
    sync_positions(data_dir)
    assert len((data_dir / "crypto.csv").read_text(encoding="utf-8").splitlines()) == 1


@pytest.mark.parametrize("failure", [httpx.ConnectError("down"), 503])
def test_unreachable_keeps_the_files_and_says_so(data_dir, answer, mocker, caplog, failure):
    if isinstance(failure, int):
        answer(failure)
    else:
        mocker.patch.object(positions_sync.httpx, "get", side_effect=failure)
    with caplog.at_level("WARNING", logger=positions_sync.logger.name):
        sync_positions(data_dir)
    assert _untouched(data_dir)
    assert "last updated" in caplog.text


@pytest.mark.parametrize(
    ("status", "kwargs", "message"),
    [
        (403, {}, "403"),
        (200, {"text": "<html>"}, "not a list"),
        (200, {"json": {"message": "started"}}, "not a list"),
        (200, {"json": []}, "empty"),
        (200, {"json": [{**ROWS[0], "type": "bond"}]}, "AAPL"),
        (200, {"json": [ROWS[0], {**ROWS[1], "ticker": " "}]}, "World"),
    ],
)
def test_refused_or_bad_table_stops_and_writes_nothing(data_dir, answer, status, kwargs, message):
    answer(status, **kwargs)
    with pytest.raises(PortfolioInputError, match=message):
        sync_positions(data_dir)
    assert _untouched(data_dir)


@pytest.mark.parametrize("env", [("POSITIONS_URL", ""), ("PORTFOLIO_STOCK_CSV", "mini.csv")])
def test_skipped_without_url_or_with_custom_files(data_dir, answer, monkeypatch, env):
    get = answer(json=ROWS)
    monkeypatch.setenv(*env)
    sync_positions(data_dir)
    get.assert_not_called()
    assert _untouched(data_dir)
