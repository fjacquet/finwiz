"""Regression tests for the portfolio report's file-based replay."""

import json
import logging
import os
from types import SimpleNamespace

from finwiz.orchestrators.reporting.data_loading import ReportDataLoadingMixin


def test_recent_etf_supersedes_old_stock_placeholder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    reader = ReportDataLoadingMixin()
    reader.logger = logging.getLogger(__name__)
    reader.state = SimpleNamespace(session_id="default", total_holdings=1)
    targets = dict(
        current_price=100,
        currency="USD",
        buy_target_primary=110,
        sell_target_primary=90,
        stop_loss_level=90,
        buy_rationale="Technical upside scenario",
        sell_rationale="Support protection level",
        confidence_level=0.8,
        calculation_method="technical analysis",
        data_sources=["price_history"],
        data_as_of="2026-12-18T12:00:00Z",
    )
    for kind, grade, timestamp in [("stock", "N/A", 100), ("etf", "A", 200)]:
        path = tmp_path / "output" / kind / "FUND_enriched.json"
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps(
                dict(
                    ticker="FUND", asset_class=kind, final_grade=grade, final_score=0.91 if kind == "etf" else 0, quantitative={"price_targets": targets} if kind == "etf" else None
                )
            )
        )
        os.utime(path, (timestamp, timestamp))
    holding = SimpleNamespace(ticker="FUND", asset_class="etf", price_targets=None)
    reader._merge_deep_analysis_into_portfolio(SimpleNamespace(holdings=[holding]), reader._read_deep_analysis_from_files())
    assert holding.grade == "A"
    assert holding.price_targets.buy_target_primary == 110
    assert holding.price_targets.sell_target_primary == 90
