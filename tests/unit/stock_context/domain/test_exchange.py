"""Unit tests for Exchange enumeration

Reference: spec.md:3.1 (Stock Aggregate - Exchange enum)
"""

import pytest
from src.stock_context.domain import Exchange

pytestmark = pytest.mark.spec("stock-aggregate")


class TestExchangeEnum:
    """Test Exchange enumeration."""
    
    def test_nse_exchange(self):
        """Test NSE exchange exists."""
        assert Exchange.NSE.value == "NSE"
        assert str(Exchange.NSE) == "NSE"
    
    def test_bse_exchange(self):
        """Test BSE exchange exists."""
        assert Exchange.BSE.value == "BSE"
    
    def test_nyse_exchange(self):
        """Test NYSE exchange exists."""
        assert Exchange.NYSE.value == "NYSE"
    
    def test_nasdaq_exchange(self):
        """Test NASDAQ exchange exists."""
        assert Exchange.NASDAQ.value == "NASDAQ"
    
    def test_all_exchanges(self):
        """Test all supported exchanges."""
        exchanges = [Exchange.NSE, Exchange.BSE, Exchange.NYSE, Exchange.NASDAQ]
        assert len(exchanges) == 4


class TestExchangeConstruction:
    """Test creating Exchange instances."""
    
    def test_create_exchange_from_value(self):
        """Test creating Exchange from string value."""
        exchange = Exchange("NSE")
        assert exchange == Exchange.NSE
    
    def test_invalid_exchange_raises_error(self):
        """Test that invalid exchange code raises ValueError."""
        with pytest.raises(ValueError):
            Exchange("INVALID")


class TestExchangeValidation:
    """Test Exchange validation."""
    
    def test_is_valid_returns_true_for_valid(self):
        """Test is_valid returns True for valid exchanges."""
        assert Exchange.is_valid("NSE") is True
        assert Exchange.is_valid("BSE") is True
        assert Exchange.is_valid("NYSE") is True
    
    def test_is_valid_returns_false_for_invalid(self):
        """Test is_valid returns False for invalid exchanges."""
        assert Exchange.is_valid("INVALID") is False
        assert Exchange.is_valid("xyz") is False
    
    def test_is_valid_case_sensitive(self):
        """Test that is_valid is case-sensitive (all uppercase required)."""
        assert Exchange.is_valid("NSE") is True
        assert Exchange.is_valid("nse") is False
        assert Exchange.is_valid("Nse") is False


class TestExchangeEquality:
    """Test Exchange equality."""
    
    def test_exchanges_equal(self):
        """Test that same exchange values are equal."""
        assert Exchange.NSE == Exchange.NSE
        assert Exchange("NSE") == Exchange.NSE
    
    def test_exchanges_not_equal(self):
        """Test that different exchanges not equal."""
        assert Exchange.NSE != Exchange.BSE
        assert Exchange("NYSE") != Exchange.NASDAQ


class TestExchangeStringRepresentation:
    """Test Exchange string representation."""
    
    def test_str_representation(self):
        """Test __str__ method."""
        assert str(Exchange.NSE) == "NSE"
        assert str(Exchange.NYSE) == "NYSE"
    
    def test_value_property(self):
        """Test .value property."""
        assert Exchange.NSE.value == "NSE"
        assert Exchange.BSE.value == "BSE"
