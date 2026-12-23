"""Unit tests for StockAnalyzer."""

import pytest
from pytest import approx

from finwiz.scoring.asset_analyzers.stock_analyzer import StockAnalyzer


class TestStockAnalyzer:
    """Test suite for StockAnalyzer."""

    @pytest.fixture
    def analyzer(self):
        """Create StockAnalyzer instance."""
        return StockAnalyzer()

    @pytest.fixture
    def excellent_stock_data(self):
        """Create data for an excellent stock."""
        return {
            "roe": 0.25,  # 25% ROE (excellent)
            "debt_to_equity": 0.2,  # Low debt
            "revenue_growth": 0.30,  # 30% growth
            "profit_margin": 0.25,  # 25% margin
        }

    @pytest.fixture
    def poor_stock_data(self):
        """Create data for a poor stock."""
        return {
            "roe": 0.02,  # 2% ROE (poor)
            "debt_to_equity": 3.0,  # High debt
            "revenue_growth": -0.05,  # Negative growth
            "profit_margin": 0.02,  # 2% margin
        }

    def test_calculate_fundamental_score_excellent_stock(self, analyzer, excellent_stock_data):
        """Test scoring for excellent stock."""
        score, details = analyzer.calculate_fundamental_score(excellent_stock_data)

        # Should get high score
        assert score >= 0.9
        assert details["fundamental_score"] == score
        assert details["roe_score"] == approx(1.0)
        assert details["debt_score"] == approx(1.0)
        assert details["growth_score"] == approx(1.0)
        assert details["margin_score"] == approx(1.0)

    def test_calculate_fundamental_score_poor_stock(self, analyzer, poor_stock_data):
        """Test scoring for poor stock."""
        score, details = analyzer.calculate_fundamental_score(poor_stock_data)

        # Should get low score
        assert score <= 0.3
        assert details["fundamental_score"] == score
        assert details["roe_score"] == approx(0.2)
        assert details["debt_score"] == approx(0.2)

    def test_score_roe_thresholds(self, analyzer):
        """Test ROE scoring thresholds."""
        assert analyzer._score_roe(0.25) == approx(1.0)  # Excellent
        assert analyzer._score_roe(0.18) == approx(0.8)  # Very good
        assert analyzer._score_roe(0.12) == approx(0.6)  # Good
        assert analyzer._score_roe(0.07) == approx(0.4)  # Acceptable
        assert analyzer._score_roe(0.02) == approx(0.2)  # Poor

    def test_score_debt_to_equity_thresholds(self, analyzer):
        """Test debt-to-equity scoring thresholds."""
        assert analyzer._score_debt_to_equity(0.2) == approx(1.0)  # Very low
        assert analyzer._score_debt_to_equity(0.4) == approx(0.8)  # Low
        assert analyzer._score_debt_to_equity(0.8) == approx(0.6)  # Moderate
        assert analyzer._score_debt_to_equity(1.5) == approx(0.4)  # High
        assert analyzer._score_debt_to_equity(3.0) == approx(0.2)  # Very high

    def test_missing_figures_are_left_out_and_weights_rescaled(self, analyzer):
        score, details = analyzer.calculate_fundamental_score({"roe": None, "revenue_growth": 0.30, "profit_margin": 0.02})

        assert score == approx((0.20 * 1.0 + 0.10 * 0.2) / 0.30)
        assert details["excluded_components"] == ["roe", "debt_to_equity"]

    def test_no_company_figure_at_all_is_not_a_score(self, analyzer):
        with pytest.raises(ValueError, match="at least one company figure"):
            analyzer.calculate_fundamental_score({"roe": None})
