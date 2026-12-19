"""Synthetic portfolio decisions. No live account data or market access."""

from datetime import date

import pytest

from finwiz.quantitative.decisions import allocate, compare_history, exposure, fair_values
from finwiz.schemas.decisions import CashFlow, Mandate, Valuation


def test_contribution_deficit_and_budget():
    mandate = Mandate(contribution_eur=500, reserve_eur=0, fee_eur=0, targets={"A": 0.6, "B": 0.4}, sleeves={"AAA": "A", "BBB": "B"})
    amounts, fees, cash = allocate({"A": 6100, "B": 3900}, mandate)
    assert amounts == {"A": 200, "B": 300}
    assert fees == cash == 0
    for budget, fee in [(0, 0), (1, 3), (10, 0.33), (200, 1)]:
        amounts, fees, cash = allocate({"A": 6100, "B": 3900}, mandate.model_copy(update={"contribution_eur": budget, "fee_eur": fee}))
        assert sum(amounts.values()) + fees + cash == pytest.approx(budget)
        assert cash >= 0


def test_lookthrough_keeps_unknown_separate():
    weights, unknown = exposure({"AAA": 0.05, "ETF": 0.2, "ETF2": 0.75}, {"ETF": {"AAA": 0.1}}, {"ETF", "ETF2"})
    assert weights["AAA"] == pytest.approx(0.07)
    assert unknown == pytest.approx(0.93)


def test_fcff_limit_and_invalid_terminal_growth():
    args = dict(
        ticker="AAA",
        currency="EUR",
        price=95,
        next_fcff=10,
        net_debt=0,
        diluted_shares=1,
        discount_rate=0.1,
        margin=0.2,
        terminal_growth=[0, 0.01, 0.02],
        as_of=date(2026, 1, 1),
        source="Synthetic",
        review_if="Cash flow falls",
    )
    assert fair_values(Valuation(**args)) == pytest.approx((80, 100, 111.111111, 125))
    with pytest.raises(ValueError):
        Valuation(**{**args, "terminal_growth": [0, 0.01, 0.1]})


def test_end_of_period_deposit_is_not_gain():
    points = [CashFlow(date="2026-01-01", value=100, index_level=100), CashFlow(date="2026-02-01", value=160, index_level=105, flow=50)]
    result = compare_history(points)
    assert result["return"] == pytest.approx(0.1)
    assert result["index_return"] == pytest.approx(0.05)
    assert result["index_value"] == pytest.approx(155)


def test_bad_allocation_or_history_is_rejected():
    from finwiz.schemas.decisions import DecisionInputs

    with pytest.raises(ValueError, match="sum"):
        Mandate(contribution_eur=100, reserve_eur=0, fee_eur=0, targets={"A": 0.7}, sleeves={})
    point = dict(date="2026-01-01", value=100, index_level=100)
    with pytest.raises(ValueError, match="increasing"):
        DecisionInputs(history=dict(kind="observed", source="local", benchmark="TEST", currency="EUR", points=[point, point]))


def test_documented_scenario_reproduces_amounts():
    from pathlib import Path

    from finwiz.reporting.sections.decision_summary import decision_page
    from finwiz.schemas.decisions import DecisionInputs
    from finwiz.schemas.portfolio_review import PortfolioReview

    source = Path(__file__).resolve().parents[3] / "docs/tutorials/portfolio_analysis.md"
    inputs = DecisionInputs.model_validate_json(source.read_text().split("```json\n")[1].split("```")[0])
    html = decision_page(PortfolioReview(as_of="2026-02-01T12:00:00Z"), inputs)
    assert "80.00" in html and "155.00" in html and "10.00%" in html
    assert "Performance simulée" in html and "XX0000000000" in html


def test_unavailable_and_duplicate_index_funds_are_filtered():
    from finwiz.reporting.sections.decision_summary import decision_page
    from finwiz.schemas.decisions import DecisionInputs, FundOption
    from finwiz.schemas.portfolio_review import PortfolioReview

    mandate = Mandate(contribution_eur=0, reserve_eur=0, fee_eur=0, targets={"A": 1}, sleeves={}, benchmark="Synthetic")
    fund = FundOption(
        isin="XX0000000000",
        benchmark="Synthetic",
        source="Example",
        as_of="2025-01-01",
        domicile="EX",
        replication="physical",
        currency="EUR",
        fee_rate=0.002,
        tracking_difference=-0.001,
        spread=0.002,
        available=True,
    )
    other = fund.model_copy(update={"isin": "XX0000000001", "tracking_difference": -0.005})
    unavailable = fund.model_copy(update={"isin": "XX0000000002", "available": False, "tracking_difference": 0.0})
    html = decision_page(PortfolioReview(as_of="2026-01-01"), DecisionInputs(mandate=mandate, options=[other, unavailable, fund]))
    assert fund.isin in html and other.isin not in html and unavailable.isin not in html


def test_history_withdrawal_costs_and_drawdown():
    points = [
        CashFlow(date="2026-01-01", value=100, index_level=100),
        CashFlow(date="2026-02-01", value=70, flow=-10, index_level=90, fees=2, traded=45),
        CashFlow(date="2026-03-01", value=100, flow=30, index_level=90),
    ]
    result = compare_history(points)
    assert result["return"] == pytest.approx(-0.2)
    assert result["drawdown"] == pytest.approx(-0.2)
    assert result["index_value"] == pytest.approx(110)
    assert result["fees"] == 2 and result["turnover"] == 0.5


def test_no_lookahead_for_fund_constituents():
    from finwiz.reporting.sections.decision_summary import decision_page
    from finwiz.schemas.decisions import DecisionInputs, Fund
    from finwiz.schemas.portfolio_review import PortfolioReview

    inputs = DecisionInputs(funds={"ETF": Fund(as_of="2026-02-01", source="Synthetic", weights={"AAA": 1.0})})
    with pytest.raises(ValueError, match="portfolio date"):
        decision_page(PortfolioReview(as_of="2026-01-01"), inputs)
