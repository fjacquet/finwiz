"""Unit tests for AlternativesMatchingOrchestrator."""

import functools
import json
import os
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from finwiz.flow_state import DeepAnalysisResult, FinwizState
from finwiz.orchestrators.alternatives_matching_orchestrator import (
    AlternativesMatchingOrchestrator,
    _extract_expense_ratio,
    _extract_sector,
)
from finwiz.schemas.hybrid_analysis.fact_pack import EquityFacts, FactPack
from finwiz.tools.alternative_finder_tool import AlternativeFinder


class TestAlternativesMatchingOrchestrator:
    """Test suite for AlternativesMatchingOrchestrator."""

    @pytest.fixture
    def state(self):
        """Create test state."""
        return FinwizState(
            session_id="test_session",
            current_day=17,
            current_month=11,
            current_year=2025,
            current_date="2025-11-17",
            full_date="November 17, 2025",
            timestamp="2025-11-17T10:00:00",
            report_language="en",
        )

    @pytest.fixture
    def orchestrator(self, state):
        """Create orchestrator instance."""
        return AlternativesMatchingOrchestrator(state)

    def test_rerank_by_slot_fit_prefers_gap_filling_sector(self, orchestrator, mocker):
        """Slot re-rank reorders alternatives by portfolio fit when flag is on."""
        mocker.patch(
            "finwiz.config.features.flags.is_feature_enabled",
            side_effect=lambda name, *a, **k: name == "portfolio_aware_discovery",
        )
        # Portfolio is all-Technology; the underperformer slot JNJ is Healthcare.
        orchestrator.state.portfolio_gap_profile = {
            "sector_weights": {"Technology": 1.0},
            "underweight_sectors": ["Healthcare"],
            "underperformer_slots": [{"ticker": "JNJ", "asset_class": "stock", "grade": "D", "sector": "Healthcare"}],
            "holding_returns": {},
            "is_empty": False,
        }
        alts = [
            {"ticker": "TECHX", "sector": "Technology"},  # over-held -> low fit
            {"ticker": "HEALX", "sector": "Healthcare"},  # gap + same slot -> high fit
        ]
        reranked = orchestrator._rerank_by_slot_fit("JNJ", alts)
        assert reranked[0]["ticker"] == "HEALX"

    def test_rerank_is_noop_when_flag_off(self, orchestrator, mocker):
        """Re-rank preserves order when portfolio_aware_discovery is disabled."""
        mocker.patch(
            "finwiz.config.features.flags.is_feature_enabled",
            side_effect=lambda name, *a, **k: name != "portfolio_aware_discovery",
        )
        alts = [{"ticker": "A", "sector": "X"}, {"ticker": "B", "sector": "Y"}]
        assert orchestrator._rerank_by_slot_fit("JNJ", alts) == alts

    def test_should_return_empty_dict_when_disabled(self, orchestrator, mocker):
        """The after-discovery entry point owns the PORTFOLIO_ENABLE_ALTERNATIVES switch."""
        # Arrange
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "false"})
        orchestrator.state.deep_analysis_results = {
            "IBM": DeepAnalysisResult(
                ticker="IBM",
                asset_class="stock",
                grade="D",
                composite_score=0.55,
                fundamental_score=0.5,
                technical_score=0.6,
                risk_score=0.9,
                recommendation="SELL",
                rationale="Underperforming",
                data_freshness_hours=24,
                confidence_level=0.8,
                crew_name="TestCrew",
                cached=False,
            )
        }
        spy = mocker.spy(orchestrator, "match_alternatives_for_holdings")

        # Act
        result = orchestrator.match_alternatives_after_discovery({})

        # Assert
        assert result == {}
        spy.assert_not_called()

    def test_review_holding_gets_same_sector_alternative(self, orchestrator, tmp_path, mocker):
        """A D holding reaches the finder and gets a same-sector swap (case/space-insensitive)."""
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})
        discovery_dir = tmp_path / "discovery"
        discovery_dir.mkdir()
        (discovery_dir / "consolidated_discovery.json").write_text(
            json.dumps({"opportunities": [{"ticker": "PSX", "asset_class": "stock", "grade": "B", "composite_score": 0.75, "sector": "energy ", "name": "Phillips 66"}]})
        )
        mocker.patch("finwiz.tools.alternative_finder_tool.AlternativeFinder", functools.partial(AlternativeFinder, output_dir=tmp_path))
        holding = {"ticker": "SLB", "grade": "D", "composite_score": 0.71, "risk_score": 0.5, "asset_class": "stock", "sector": "Energy", "name": "SLB"}

        result = orchestrator.match_alternatives_for_holdings([holding], {})

        assert [a["ticker"] for a in result["SLB"]] == ["PSX"]

    def test_should_return_empty_dict_when_no_holdings(self, orchestrator, mocker):
        """Test alternative matching with no holdings."""
        # Arrange
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})

        # Act
        result = orchestrator.match_alternatives_for_holdings([], {})

        # Assert
        assert result == {}

    def test_should_find_alternatives_for_underperforming_holdings(self, orchestrator, mocker):
        """Test alternative matching for underperforming holdings (grade C, D, F)."""
        # Arrange
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})

        # Mock AlternativeFinder at the source import location
        mock_alternative = mocker.Mock()
        mock_alternative.model_dump.return_value = {
            "ticker": "MSFT",
            "name": "Microsoft",
            "asset_class": "stock",
            "grade": "A+",
            "composite_score": 0.95,
        }

        mock_finder = mocker.patch("finwiz.tools.alternative_finder_tool.AlternativeFinder")
        mock_finder_instance = mock_finder.return_value
        mock_finder_instance.find_alternatives.return_value = [mock_alternative]

        holdings = [
            {
                "ticker": "IBM",
                "grade": "D",
                "composite_score": 0.55,
                "risk": {"score": 4.5},  # Nested structure - must be <= 5.0
                "name": "IBM Corp",
                "asset_class": "stock",
            }
        ]

        # Act
        result = orchestrator.match_alternatives_for_holdings(holdings, {})

        # Assert
        assert "IBM" in result
        assert len(result["IBM"]) == 1
        assert result["IBM"][0]["ticker"] == "MSFT"
        assert result["IBM"][0]["grade"] == "A+"

    def test_should_skip_high_grade_holdings(self, orchestrator, tmp_path, mocker):
        """Test that high-grade holdings (A+, A, B) are skipped."""
        # Arrange
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})

        # Real finder: the B-and-above rule lives there, not in the orchestrator
        mocker.patch("finwiz.tools.alternative_finder_tool.AlternativeFinder", functools.partial(AlternativeFinder, output_dir=tmp_path))

        holdings = [
            {
                "ticker": "AAPL",
                "grade": "A+",
                "composite_score": 0.95,
                "risk_score": 2.0,
                "name": "Apple Inc",
                "asset_class": "stock",
            },
            {
                "ticker": "GOOGL",
                "grade": "A",
                "composite_score": 0.88,
                "risk_score": 3.0,
                "name": "Alphabet Inc",
                "asset_class": "stock",
            },
            {
                "ticker": "MSFT",
                "grade": "B",
                "composite_score": 0.75,
                "risk_score": 4.0,
                "name": "Microsoft",
                "asset_class": "stock",
            },
        ]

        # Act
        result = orchestrator.match_alternatives_for_holdings(holdings, {})

        # Assert
        assert result == {}

    def test_should_validate_alternative_structure(self, orchestrator, mocker):
        """Test that alternatives have proper structure (ticker, asset_class, grade)."""
        # Arrange
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})

        # Mock AlternativeFinder with complete structure
        mock_alternative = mocker.Mock()
        mock_alternative.model_dump.return_value = {
            "ticker": "MSFT",
            "name": "Microsoft",
            "asset_class": "stock",
            "grade": "A+",
            "composite_score": 0.95,
            "risk_score": 2.5,
        }

        mock_finder = mocker.patch("finwiz.tools.alternative_finder_tool.AlternativeFinder")
        mock_finder_instance = mock_finder.return_value
        mock_finder_instance.find_alternatives.return_value = [mock_alternative]

        holdings = [
            {
                "ticker": "IBM",
                "grade": "C",
                "composite_score": 0.65,
                "risk": {"score": 4.8},  # Nested structure - must be <= 5.0
                "name": "IBM Corp",
                "asset_class": "stock",
            }
        ]

        # Act
        result = orchestrator.match_alternatives_for_holdings(holdings, {})

        # Assert
        assert "IBM" in result
        alternative = result["IBM"][0]
        assert "ticker" in alternative
        assert "asset_class" in alternative
        assert "grade" in alternative
        assert alternative["ticker"] == "MSFT"
        assert alternative["asset_class"] == "stock"
        assert alternative["grade"] == "A+"

    def test_should_handle_missing_risk_score(self, orchestrator, mocker):
        """Test that missing risk_score is logged and skipped."""
        # Arrange
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})

        holdings = [
            {
                "ticker": "IBM",
                "grade": "D",
                "composite_score": 0.55,
                "risk_score": None,  # Missing
                "name": "IBM Corp",
                "asset_class": "stock",
            }
        ]

        # Act - should not raise, but log error and continue
        result = orchestrator.match_alternatives_for_holdings(holdings, {})

        # Assert - no alternatives found due to error
        assert result == {}

    def test_should_skip_pending_placeholder_without_error_log(self, orchestrator, mocker, caplog):
        """A pending placeholder (grade N/A, risk_score None) is skipped quietly, not logged as CRITICAL."""
        from finwiz.analysis.stages.emit import _emit_pending

        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})
        pending = _emit_pending(SimpleNamespace(ticker="PEND", extras={})).model_dump()

        with caplog.at_level("DEBUG"):
            result = orchestrator.match_alternatives_for_holdings([pending], {})

        assert "PEND" not in result
        assert not [r for r in caplog.records if r.levelname == "ERROR"]

    def test_should_handle_missing_composite_score(self, orchestrator, mocker):
        """Test that missing composite_score is logged and skipped."""
        # Arrange
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})

        holdings = [
            {
                "ticker": "IBM",
                "grade": "D",
                "composite_score": None,  # Missing
                "risk_score": 7.0,
                "name": "IBM Corp",
                "asset_class": "stock",
            }
        ]

        # Act - should not raise, but log error and continue
        result = orchestrator.match_alternatives_for_holdings(holdings, {})

        # Assert - no alternatives found due to error
        assert result == {}

    def test_should_update_state_after_discovery(self, orchestrator, mocker):
        """Test match_alternatives_after_discovery updates state correctly."""
        # Arrange
        mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})

        # Create deep analysis result with all required fields
        deep_result = DeepAnalysisResult(
            ticker="IBM",
            asset_class="stock",
            grade="D",
            composite_score=0.55,
            fundamental_score=0.5,
            technical_score=0.6,
            risk_score=0.9,  # Must be <= 1
            recommendation="SELL",
            rationale="Underperforming",
            data_freshness_hours=24,
            confidence_level=0.8,
            crew_name="TestCrew",
            cached=False,
        )
        orchestrator.state.deep_analysis_results = {"IBM": deep_result}

        # Mock AlternativeFinder
        mock_alternative = mocker.Mock()
        mock_alternative.model_dump.return_value = {
            "ticker": "MSFT",
            "name": "Microsoft",
            "asset_class": "stock",
            "grade": "A+",
            "composite_score": 0.95,
        }

        mock_finder = mocker.patch("finwiz.tools.alternative_finder_tool.AlternativeFinder")
        mock_finder_instance = mock_finder.return_value
        mock_finder_instance.find_alternatives.return_value = [mock_alternative]

        # Act
        result = orchestrator.match_alternatives_after_discovery({})

        # Assert
        assert orchestrator.state.alternatives_success is True
        assert orchestrator.state.alternatives_count == 1
        assert "IBM" in orchestrator.state.portfolio_alternatives
        assert result == orchestrator.state.portfolio_alternatives


# Property-Based Tests


@settings(max_examples=100, deadline=None)
@given(
    grade=st.sampled_from(["A+", "A", "B+", "B", "C+", "C", "D", "F", "N/A"]),
    composite_score=st.floats(min_value=0.0, max_value=1.0),
    risk_score=st.floats(min_value=0.0, max_value=1.0),
)
def test_property_alternative_matching_conditional(grade, composite_score, risk_score):
    """
    Property test: Alternative Matching Conditional.

    **Feature: flow-orchestrator-refactoring, Property 11: Alternative Matching Conditional**

    For any holding with grade >= B, the AlternativesMatchingOrchestrator
    should not find alternatives.

    **Validates: Requirements 4.1**
    """
    # Arrange
    import os

    os.environ["PORTFOLIO_ENABLE_ALTERNATIVES"] = "true"

    state = FinwizState(
        session_id="test_session",
        current_day=17,
        current_month=11,
        current_year=2025,
        current_date="2025-11-17",
        full_date="November 17, 2025",
        timestamp="2025-11-17T10:00:00",
        report_language="en",
    )
    orchestrator = AlternativesMatchingOrchestrator(state)

    holding = {
        "ticker": "TEST",
        "grade": grade,
        "composite_score": composite_score,
        "risk_score": risk_score,
        "name": "Test Corp",
        "asset_class": "stock",
    }

    # Act
    result = orchestrator.match_alternatives_for_holdings([holding], {})

    # Assert
    if grade in ["A+", "A", "B+", "B", "N/A"]:
        # High-grade (and ungraded) holdings should not have alternatives
        assert "TEST" not in result or len(result.get("TEST", [])) == 0
    # For grades C, D, F, alternatives may or may not be found (depends on AlternativeFinder)


def test_property_alternative_structure_validation_with_mocker(mocker):
    """
    Property test: Alternative Structure Validation.

    **Feature: flow-orchestrator-refactoring, Property 12: Alternative Structure Validation**

    For any matched alternative, it should contain ticker, asset_class, and grade fields.

    **Validates: Requirements 4.3**

    Note: This is a parameterized test using pytest-mock instead of hypothesis
    to comply with unit test mock ban.
    """
    import os

    mocker.patch.dict(os.environ, {"PORTFOLIO_ENABLE_ALTERNATIVES": "true"})

    # Test with multiple parameter combinations
    test_cases = [
        ("AAPL", "C", 0.65, 0.4),
        ("IBM", "D", 0.55, 0.3),
        ("TSLA", "F", 0.45, 0.2),
        ("MSFT", "C", 0.70, 0.45),
        ("GOOGL", "D", 0.50, 0.35),
    ]

    for ticker, grade, composite_score, risk_score in test_cases:
        # Arrange
        state = FinwizState(
            session_id="test_session",
            current_day=17,
            current_month=11,
            current_year=2025,
            current_date="2025-11-17",
            full_date="November 17, 2025",
            timestamp="2025-11-17T10:00:00",
            report_language="en",
        )
        orchestrator = AlternativesMatchingOrchestrator(state)

        # Mock AlternativeFinder to return an alternative
        mock_alternative = mocker.Mock()
        mock_alternative.model_dump.return_value = {
            "ticker": "ALT",
            "name": "Alternative Corp",
            "asset_class": "stock",
            "grade": "A+",
            "composite_score": 0.95,
            "risk_score": 2.0,
        }

        mock_finder = mocker.patch("finwiz.tools.alternative_finder_tool.AlternativeFinder")
        mock_finder_instance = mock_finder.return_value
        mock_finder_instance.find_alternatives.return_value = [mock_alternative]

        holding = {
            "ticker": ticker,
            "grade": grade,
            "composite_score": composite_score,
            "risk_score": risk_score,
            "name": f"{ticker} Corp",
            "asset_class": "stock",
        }

        # Act
        result = orchestrator.match_alternatives_for_holdings([holding], {})

        # Assert
        assert ticker in result and len(result[ticker]) > 0, f"{ticker} (grade {grade}) must reach the finder"
        for alternative in result[ticker]:
            assert "ticker" in alternative, f"Alternative for {ticker} must have ticker field"
            assert "asset_class" in alternative, f"Alternative for {ticker} must have asset_class field"
            assert "grade" in alternative, f"Alternative for {ticker} must have grade field"
            assert isinstance(alternative["ticker"], str)
            assert isinstance(alternative["asset_class"], str)
            assert isinstance(alternative["grade"], str)

        # Reset mock for next iteration
        mocker.stop(mock_finder)


class TestHoldingProfileEnrichment:
    """Sector and expense-ratio extraction feeding the sector/cost searches."""

    def _analysis(self, details=None, fundamentals=None):
        return SimpleNamespace(fact_pack={"details": details or {}}, fundamental_details=fundamentals or {})

    def test_should_read_equity_sector_directly(self):
        assert _extract_sector(self._analysis({"sector": " Healthcare "})) == "Healthcare"

    def test_should_read_sector_from_a_real_equity_fact_pack(self):
        """At runtime fact_pack is a live FactPack model, not a dict."""
        fetched = datetime.now(UTC)
        pack = FactPack(
            asset_class="stock",
            details=EquityFacts(business_summary="x", leadership="y", sector="Energy"),
            fetched_at=fetched,
            freshness=FactPack.derive_freshness(fetched),
            confidence=0.5,
        )
        assert _extract_sector(SimpleNamespace(fact_pack=pack)) == "Energy"

    def test_should_use_dominant_sector_for_a_concentrated_fund(self):
        analysis = self._analysis({"sector_weights": {"technology": 0.62, "financial_services": 0.20, "realestate": 0.18}})
        assert _extract_sector(analysis) == "technology"

    def test_should_refuse_a_single_label_for_a_diversified_fund(self):
        """A world index peaking at 24% Technology is not a technology fund."""
        analysis = self._analysis({"sector_weights": {"technology": 0.24, "financial_services": 0.18, "healthcare": 0.15, "industrials": 0.14}})
        assert _extract_sector(analysis) is None

    def test_should_return_none_without_a_fact_pack(self):
        assert _extract_sector(SimpleNamespace(fact_pack=None)) is None

    def test_should_read_expense_ratio_from_fact_pack(self):
        assert _extract_expense_ratio(self._analysis({"expense_ratio": 0.0015})) == 0.0015

    def test_should_fall_back_to_fundamental_details(self):
        assert _extract_expense_ratio(self._analysis({}, {"expense_ratio": 0.0022})) == 0.0022

    def test_should_reject_percent_scaled_expense_ratio(self):
        """0.15 meaning 15% would invert every cost comparison against fractions."""
        assert _extract_expense_ratio(self._analysis({"expense_ratio": 1.5})) is None

    def test_should_return_none_when_expense_ratio_absent(self):
        assert _extract_expense_ratio(self._analysis({})) is None
