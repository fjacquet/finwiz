"""Unit tests for base adapter and FundamentalData."""

from datetime import datetime

import pytest

from finwiz.data.adapters.base_adapter import (
    DataAcquisitionError,
    FundamentalData,
    InvalidDataError,
    TimeoutError,
)


class TestFundamentalData:
    """Test FundamentalData validation and methods."""

    def test_should_create_valid_fundamental_data(self):
        """Test creating valid FundamentalData object."""
        data = FundamentalData(
            ticker="AAPL",
            source="TestSource",
            timestamp=datetime.now(),
            confidence=0.9,
            return_on_equity=0.25,
            debt_to_equity=0.5,
            revenue_growth=0.15,
            profit_margin=0.20,
        )

        assert data.ticker == "AAPL"
        assert data.source == "TestSource"
        assert data.confidence == 0.9
        assert data.return_on_equity == 0.25

    def test_should_reject_invalid_confidence(self):
        """Test that invalid confidence raises error."""
        with pytest.raises(InvalidDataError, match="Confidence must be between"):
            FundamentalData(
                ticker="AAPL",
                source="TestSource",
                timestamp=datetime.now(),
                confidence=1.5,  # Invalid: > 1.0
            )

    def test_one_implausible_field_does_not_discard_the_others(self):
        data = FundamentalData("X", "Test", datetime.now(), 0.9, return_on_equity=6.0, debt_to_equity=0.5, revenue_growth=float("nan"), profit_margin=0.2)

        assert data.discard_implausible() == ["return_on_equity", "revenue_growth"]
        assert (data.return_on_equity, data.debt_to_equity, data.revenue_growth, data.profit_margin) == (None, 0.5, None, 0.2)

    @pytest.mark.parametrize(
        ("field", "real"),
        [
            ("return_on_equity", 2.31),  # Mastercard, Dec 2026
            ("debt_to_equity", 12.06),  # Colgate, Dec 2026
            ("revenue_growth", 7.0),  # a small company after its first big contract
            ("profit_margin", -30.0),  # a biotech with almost no sales
        ],
    )
    def test_extreme_but_real_values_are_kept(self, field, real):
        data = FundamentalData("X", "Test", datetime.now(), 0.9, **{field: real})
        assert data.discard_implausible() == []
        assert getattr(data, field) == real

    @pytest.mark.parametrize(("field", "wrong"), [("debt_to_equity", -0.1), ("debt_to_equity", 450.0), ("profit_margin", 1.5), ("revenue_growth", -1.2)])
    def test_impossible_values_are_discarded(self, field, wrong):
        data = FundamentalData("X", "Test", datetime.now(), 0.9, **{field: wrong})
        assert data.discard_implausible() == [field]

    def test_should_get_available_fields(self):
        """Test getting list of populated fields."""
        data = FundamentalData(
            ticker="AAPL",
            source="Test",
            timestamp=datetime.now(),
            confidence=0.9,
            return_on_equity=0.25,
            profit_margin=0.20,
            # debt_to_equity and revenue_growth are None
        )

        fields = data.get_available_fields()
        assert "return_on_equity" in fields
        assert "profit_margin" in fields
        assert "debt_to_equity" not in fields
        assert "revenue_growth" not in fields

    def test_should_initialize_warnings_list(self):
        """Test that warnings list is initialized."""
        data = FundamentalData(
            ticker="AAPL",
            source="Test",
            timestamp=datetime.now(),
            confidence=0.9,
        )

        assert data.warnings is not None
        assert isinstance(data.warnings, list)
        assert len(data.warnings) == 0


class TestExceptions:
    """Test custom exception classes."""

    def test_should_raise_data_acquisition_error(self):
        """Test DataAcquisitionError can be raised."""
        with pytest.raises(DataAcquisitionError, match="Test error"):
            raise DataAcquisitionError("Test error")

    def test_should_raise_invalid_data_error(self):
        """Test InvalidDataError can be raised."""
        with pytest.raises(InvalidDataError, match="Invalid data"):
            raise InvalidDataError("Invalid data")

    def test_should_raise_timeout_error(self):
        """Test TimeoutError can be raised."""
        with pytest.raises(TimeoutError, match="Timeout"):
            raise TimeoutError("Timeout")

    def test_should_inherit_from_data_acquisition_error(self):
        """Test that InvalidDataError and TimeoutError inherit from DataAcquisitionError."""
        assert issubclass(InvalidDataError, DataAcquisitionError)
        assert issubclass(TimeoutError, DataAcquisitionError)
