"""Unit tests for Ticker value object

Reference: spec.md:3.1 (Stock Aggregate - Ticker value object)
"""

import pytest

from src.stock_context.domain import Ticker

pytestmark = pytest.mark.spec("stock-aggregate")


class TestTickerConstruction:
    """Test Ticker value object construction and validation."""

    def test_creates_valid_ticker(self):
        """Test creating a valid ticker."""
        ticker = Ticker("TCS")
        assert ticker.symbol == "TCS"

    def test_converts_lowercase_to_uppercase(self):
        """Test that lowercase ticker is converted to uppercase."""
        ticker = Ticker("tcs")
        assert ticker.symbol == "TCS"

    def test_accepts_mixed_case(self):
        """Test that mixed case is converted to uppercase."""
        ticker = Ticker("TcS")
        assert ticker.symbol == "TCS"

    def test_single_char_ticker(self):
        """Test single character ticker."""
        ticker = Ticker("F")
        assert ticker.symbol == "F"

    def test_five_char_ticker(self):
        """Test five character ticker."""
        ticker = Ticker("BNPQZ")
        assert ticker.symbol == "BNPQZ"

    def test_ticker_with_hyphen_raises_error(self):
        """Test that hyphens are rejected (strict alphanumeric only)."""
        with pytest.raises(ValueError, match="alphanumeric"):
            Ticker("BRK-B")

    def test_empty_string_raises_error(self):
        """Test that empty string raises ValueError."""
        with pytest.raises(ValueError, match="cannot be empty"):
            Ticker("")

    def test_whitespace_only_raises_error(self):
        """Test that whitespace-only string is treated as empty."""
        with pytest.raises(ValueError, match="cannot be empty"):
            Ticker("   ")

    def test_too_long_raises_error(self):
        """Test that ticker > 10 chars raises ValueError."""
        with pytest.raises(ValueError, match="1-10 characters"):
            Ticker("TOOLONGTICK")

    def test_special_characters_raise_error(self):
        """Test that special characters raise ValueError."""
        with pytest.raises(ValueError, match="alphanumeric"):
            Ticker("TCS!")

    def test_spaces_raise_error(self):
        """Test that spaces raise ValueError."""
        with pytest.raises(ValueError, match="alphanumeric"):
            Ticker("TCS T")

    def test_copy_from_ticker_object(self):
        """Test creating Ticker from existing Ticker."""
        ticker1 = Ticker("TCS")
        ticker2 = Ticker(ticker1)
        assert ticker2.symbol == "TCS"

    def test_ticker_from_non_string_raises_error(self):
        """Test that non-string input raises TypeError."""
        with pytest.raises(TypeError):
            Ticker(123)


class TestTickerEquality:
    """Test Ticker equality and comparison."""

    def test_tickers_with_same_symbol_are_equal(self):
        """Test equality of tickers with same symbol."""
        ticker1 = Ticker("TCS")
        ticker2 = Ticker("TCS")
        assert ticker1 == ticker2

    def test_tickers_with_different_symbols_not_equal(self):
        """Test inequality of tickers with different symbols."""
        ticker1 = Ticker("TCS")
        ticker2 = Ticker("INFY")
        assert ticker1 != ticker2

    def test_ticker_equals_string(self):
        """Test equality with string representation."""
        ticker = Ticker("tcs")
        assert ticker == "TCS"

    def test_ticker_hash_consistent(self):
        """Test that equal tickers have same hash."""
        ticker1 = Ticker("TCS")
        ticker2 = Ticker("TCS")
        assert hash(ticker1) == hash(ticker2)

    def test_ticker_in_set(self):
        """Test using Ticker in set."""
        ticker1 = Ticker("TCS")
        ticker2 = Ticker("TCS")
        ticker_set = {ticker1, ticker2}
        assert len(ticker_set) == 1

    def test_ticker_in_dict(self):
        """Test using Ticker as dict key."""
        ticker1 = Ticker("TCS")
        ticker2 = Ticker("TCS")
        ticker_dict = {ticker1: "Tata Consultancy Services"}
        assert ticker_dict[ticker2] == "Tata Consultancy Services"


class TestTickerComparison:
    """Test Ticker sorting and comparison."""

    def test_ticker_less_than(self):
        """Test lexicographic ordering."""
        ticker1 = Ticker("INFY")
        ticker2 = Ticker("TCS")
        assert ticker1 < ticker2

    def test_sorted_tickers(self):
        """Test sorting list of tickers."""
        tickers = [Ticker("TCS"), Ticker("INFY"), Ticker("SBIN")]
        sorted_tickers = sorted(tickers)
        assert [str(t) for t in sorted_tickers] == ["INFY", "SBIN", "TCS"]


class TestTickerStringRepresentation:
    """Test Ticker string representations."""

    def test_str_representation(self):
        """Test __str__ method."""
        ticker = Ticker("TCS")
        assert str(ticker) == "TCS"

    def test_repr_representation(self):
        """Test __repr__ method."""
        ticker = Ticker("TCS")
        assert repr(ticker) == "Ticker('TCS')"


class TestTickerImmutability:
    """Test that Ticker is immutable."""

    def test_cannot_modify_symbol(self):
        """Test that symbol cannot be modified after construction."""
        ticker = Ticker("TCS")
        with pytest.raises(AttributeError):
            ticker.symbol = "INFY"

    def test_cannot_set_internal_state(self):
        """Test that internal state cannot be modified."""
        ticker = Ticker("TCS")
        with pytest.raises(AttributeError):
            ticker._symbol = "INFY"
