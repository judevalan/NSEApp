"""Unit tests for StockId value object

Reference: spec.md:3.1 (Stock Aggregate - StockId)
"""

import pytest
from src.stock_context.domain import StockId, Ticker, Exchange

pytestmark = pytest.mark.spec("stock-aggregate")


class TestStockIdConstruction:
    """Test StockId value object construction."""
    
    def test_creates_stock_id_from_ticker_and_exchange(self):
        """Test creating StockId from Ticker and Exchange objects."""
        ticker = Ticker("TCS")
        exchange = Exchange.NSE
        stock_id = StockId(ticker, exchange)
        
        assert stock_id.ticker == ticker
        assert stock_id.exchange == exchange
    
    def test_creates_stock_id_from_strings(self):
        """Test creating StockId from string values."""
        stock_id = StockId("TCS", "NSE")
        assert stock_id.symbol == "TCS"
        assert stock_id.exchange == Exchange.NSE
    
    def test_creates_stock_id_mixed_types(self):
        """Test creating StockId from mixed types."""
        ticker = Ticker("TCS")
        stock_id = StockId(ticker, "NSE")
        assert stock_id.ticker == ticker
        assert stock_id.exchange == Exchange.NSE
    
    def test_invalid_ticker_raises_error(self):
        """Test that invalid ticker raises error."""
        with pytest.raises(ValueError):
            StockId("", "NSE")
    
    def test_invalid_exchange_raises_error(self):
        """Test that invalid exchange raises error."""
        with pytest.raises(ValueError):
            StockId("TCS", "INVALID_EXCHANGE")
    
    def test_wrong_ticker_type_raises_error(self):
        """Test that non-Ticker, non-string ticker raises TypeError."""
        with pytest.raises(TypeError):
            StockId(123, "NSE")
    
    def test_wrong_exchange_type_raises_error(self):
        """Test that non-Exchange, non-string exchange raises TypeError."""
        with pytest.raises(TypeError):
            StockId("TCS", 123)


class TestStockIdEquality:
    """Test StockId equality and uniqueness."""
    
    def test_stock_ids_with_same_components_are_equal(self):
        """Test that StockIds with same ticker and exchange are equal."""
        stock_id1 = StockId("TCS", "NSE")
        stock_id2 = StockId("TCS", "NSE")
        assert stock_id1 == stock_id2
    
    def test_stock_ids_with_different_ticker_not_equal(self):
        """Test that StockIds with different tickers are not equal."""
        stock_id1 = StockId("TCS", "NSE")
        stock_id2 = StockId("INFY", "NSE")
        assert stock_id1 != stock_id2
    
    def test_stock_ids_with_different_exchange_not_equal(self):
        """Test that StockIds with different exchanges are not equal."""
        stock_id1 = StockId("TCS", "NSE")
        stock_id2 = StockId("TCS", "NYSE")
        assert stock_id1 != stock_id2
    
    def test_same_ticker_different_exchanges_represent_different_stocks(self):
        """Test that TCS@NSE and TCS@NYSE are different stocks."""
        tcs_nse = StockId("TCS", "NSE")
        tcs_nyse = StockId("TCS", "NYSE")
        assert tcs_nse != tcs_nyse
        assert str(tcs_nse) != str(tcs_nyse)
    
    def test_stock_id_equals_string_representation(self):
        """Test equality with string representation."""
        stock_id = StockId("TCS", "NSE")
        assert stock_id == "TCS@NSE"
    
    def test_stock_id_not_equal_to_other_types(self):
        """Test inequality with other types."""
        stock_id = StockId("TCS", "NSE")
        assert stock_id != 123
        assert stock_id != None
        assert stock_id != "TCS"  # Just ticker without exchange


class TestStockIdHash:
    """Test StockId hashing for use in sets/dicts."""
    
    def test_equal_stock_ids_have_same_hash(self):
        """Test that equal StockIds have same hash."""
        stock_id1 = StockId("TCS", "NSE")
        stock_id2 = StockId("TCS", "NSE")
        assert hash(stock_id1) == hash(stock_id2)
    
    def test_stock_id_in_set(self):
        """Test using StockId in set."""
        stock_id1 = StockId("TCS", "NSE")
        stock_id2 = StockId("TCS", "NSE")
        stock_id_set = {stock_id1, stock_id2}
        assert len(stock_id_set) == 1
    
    def test_stock_id_as_dict_key(self):
        """Test using StockId as dictionary key."""
        stock_id1 = StockId("TCS", "NSE")
        stock_id2 = StockId("TCS", "NSE")
        stock_dict = {stock_id1: "Tata Consultancy Services"}
        assert stock_dict[stock_id2] == "Tata Consultancy Services"
    
    def test_different_stock_ids_different_hash(self):
        """Test that different StockIds have different hashes (usually)."""
        stock_id1 = StockId("TCS", "NSE")
        stock_id2 = StockId("INFY", "NSE")
        # Note: Hash collisions are theoretically possible but unlikely
        assert hash(stock_id1) != hash(stock_id2)


class TestStockIdComparison:
    """Test StockId sorting and comparison."""
    
    def test_stock_id_less_than(self):
        """Test lexicographic ordering by ticker first."""
        stock_id1 = StockId("INFY", "NSE")
        stock_id2 = StockId("TCS", "NSE")
        assert stock_id1 < stock_id2
    
    def test_stock_id_ordering_by_exchange(self):
        """Test that same ticker sorts by exchange."""
        stock_id1 = StockId("TCS", "BSE")
        stock_id2 = StockId("TCS", "NSE")
        assert stock_id1 < stock_id2
    
    def test_sorted_stock_ids(self):
        """Test sorting list of StockIds."""
        stock_ids = [
            StockId("TCS", "NYSE"),
            StockId("TCS", "NSE"),
            StockId("INFY", "NSE"),
        ]
        sorted_stock_ids = sorted(stock_ids)
        assert [str(s) for s in sorted_stock_ids] == [
            "INFY@NSE",
            "TCS@NSE",
            "TCS@NYSE",  # Sorted by ticker first, then exchange value
        ]


class TestStockIdStringRepresentation:
    """Test StockId string representations."""
    
    def test_str_representation_uses_at_symbol(self):
        """Test __str__ returns 'TICKER@EXCHANGE' format."""
        stock_id = StockId("TCS", "NSE")
        assert str(stock_id) == "TCS@NSE"
    
    def test_repr_representation(self):
        """Test __repr__ method."""
        stock_id = StockId("TCS", "NSE")
        assert repr(stock_id) == "StockId('TCS', 'NSE')"
    
    def test_symbol_property(self):
        """Test symbol property returns ticker symbol as string."""
        stock_id = StockId("TCS", "NSE")
        assert stock_id.symbol == "TCS"


class TestStockIdImmutability:
    """Test that StockId is immutable."""
    
    def test_cannot_modify_ticker(self):
        """Test that ticker cannot be modified."""
        stock_id = StockId("TCS", "NSE")
        with pytest.raises(AttributeError):
            stock_id.ticker = Ticker("INFY")
    
    def test_cannot_modify_exchange(self):
        """Test that exchange cannot be modified."""
        stock_id = StockId("TCS", "NSE")
        with pytest.raises(AttributeError):
            stock_id.exchange = Exchange.BSE
