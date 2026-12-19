"""Offline replay must select only outputs belonging to the requested portfolio run."""

import json
from datetime import UTC, datetime

from finwiz.schemas.common import RiskAssessmentStandardized
from finwiz.schemas.portfolio_review import HoldingDecision, PortfolioReview
from scripts.replay_decisions import replay


def test_recent_etf_supersedes_old_stock_placeholder(tmp_path):
    stamp = datetime(2026, 12, 18, 12, tzinfo=UTC)
    holding = HoldingDecision(
        ticker="FUND",
        name="Fund",
        asset_class="etf",
        currency="USD",
        grade="D",
        grade_description="old",
        decision="SELL",
        recommended_action="SELL",
        composite_score=0.3,
        risk=RiskAssessmentStandardized(score=2, level="Low"),
    )
    review = PortfolioReview(as_of=stamp, holdings=[holding])
    for folder in ("stock", "etf", "portfolio", "run_ledger"):
        (tmp_path / folder).mkdir()
    (tmp_path / "portfolio/portfolio_review.json").write_text(review.model_dump_json())
    (tmp_path / "run_summary.json").write_text(json.dumps(dict(run_id="one", started_at=stamp, finished_at=stamp, verdict="PASS"), default=str))
    (tmp_path / "run_ledger/one.jsonl").write_text(json.dumps(dict(run_id="one", ticker="FUND", stage="emit", outcome="ok"), default=str))
    targets = dict(
        current_price=100,
        currency="USD",
        buy_target_primary=110,
        sell_target_primary=90,
        buy_rationale="Technical upside scenario",
        sell_rationale="Support protection level",
        data_as_of=stamp,
    )
    data = dict(ticker="FUND", asset_class="etf", final_grade="A", final_score=0.91, final_recommendation="BUY", analysis_date=stamp, quantitative={"price_targets": targets})
    (tmp_path / "stock/FUND_enriched.json").write_text(json.dumps(dict(data, asset_class="stock", final_grade="N/A"), default=str))
    path = tmp_path / "etf/FUND_enriched.json"
    path.write_text(json.dumps(data, default=str))
    result, note = replay(tmp_path)
    assert "sans identifiant" in note
    assert result.holdings[0].grade == "A"
    assert result.holdings[0].price_targets.buy_target_primary == 110
    assert result.holdings[0].price_targets.sell_target_primary == 90
    for override in ({"run_id": "previous"}, {"analysis_date": "2024-01-01"}, {"asset_class": "stock"}):
        path.write_text(json.dumps({**data, **override}, default=str))
        pending = replay(tmp_path)[0].holdings[0]
        assert pending.grade == "N/A" and pending.price_targets is None and pending.decision == "KEEP"
