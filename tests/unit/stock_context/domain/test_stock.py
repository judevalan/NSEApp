"""Unit tests for Stock aggregate

Reference: spec.md:3.1 (Stock Aggregate)
"""

from datetime import datetime, timedelta, UTC
from decimal import Decimal

import pytest

from src.stock_context.domain import Exchange, Stock, Ticker

pytestmark = pytest.mark.spec("stock-aggregate")


class TestStockConstruction:
    """Test Stock aggregate construction."""

    def test_creates_stock_with_valid_data(self):
        """Test creating a Stock with valid data."""
        ticker = Ticker("TCS")
        exchange = Exchange.NSE
        stock = Stock(
            ticker=ticker,
            exchange=exchange,
            company_name="Tata Consultancy Services",
            sector="Information Technology",
            market_cap=Decimal("2800000000000"),
        )

        assert stock.ticker == ticker
        assert stock.exchange == exchange
        assert stock.company_name == "Tata Consultancy Services"
        assert stock.sector == "Information Technology"
        assert stock.market_cap == Decimal("2800000000000")

    def test_company_name_is_stripped(self):
        """Test that company name is stripped of whitespace."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="  Tata Consultancy Services  ",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        assert stock.company_name == "Tata Consultancy Services"

    def test_sector_is_stripped(self):
        """Test that sector is stripped of whitespace."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="  IT  ",
            market_cap=Decimal("1000000000"),
        )
        assert stock.sector == "IT"

    def test_default_last_update_is_now(self):
        """Test that last_update defaults to current time."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        now = datetime.now(UTC)
        assert (now - stock.last_update).total_seconds() < 1

    def test_accepts_custom_last_update(self):
        """Test that custom last_update is accepted."""
        timestamp = datetime(2025, 5, 1, 10, 30, 0)
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
            last_update=timestamp,
        )
        assert stock.last_update == timestamp

    def test_market_cap_accepts_integer(self):
        """Test that market_cap accepts integer."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=1000000000,
        )
        assert stock.market_cap == Decimal("1000000000")

    def test_market_cap_accepts_float(self):
        """Test that market_cap accepts float."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=1000000000.5,
        )
        assert stock.market_cap == Decimal("1000000000.5")


class TestStockValidation:
    """Test Stock invariant validation."""

    def test_invalid_ticker_type_raises_error(self):
        """Test that non-Ticker ticker raises TypeError."""
        with pytest.raises(TypeError):
            Stock(
                ticker="TCS",
                exchange=Exchange.NSE,
                company_name="TCS",
                sector="IT",
                market_cap=Decimal("1000000000"),
            )

    def test_invalid_exchange_type_raises_error(self):
        """Test that non-Exchange exchange raises TypeError."""
        with pytest.raises(TypeError):
            Stock(
                ticker=Ticker("TCS"),
                exchange="NSE",
                company_name="TCS",
                sector="IT",
                market_cap=Decimal("1000000000"),
            )

    def test_empty_company_name_raises_error(self):
        """Test that empty company name raises ValueError."""
        with pytest.raises(ValueError, match="non-empty"):
            Stock(
                ticker=Ticker("TCS"),
                exchange=Exchange.NSE,
                company_name="",
                sector="IT",
                market_cap=Decimal("1000000000"),
            )

    def test_whitespace_only_company_name_raises_error(self):
        """Test that whitespace-only company name raises ValueError."""
        with pytest.raises(ValueError, match="non-empty"):
            Stock(
                ticker=Ticker("TCS"),
                exchange=Exchange.NSE,
                company_name="   ",
                sector="IT",
                market_cap=Decimal("1000000000"),
            )

    def test_empty_sector_raises_error(self):
        """Test that empty sector raises ValueError."""
        with pytest.raises(ValueError, match="non-empty"):
            Stock(
                ticker=Ticker("TCS"),
                exchange=Exchange.NSE,
                company_name="TCS",
                sector="",
                market_cap=Decimal("1000000000"),
            )

    def test_zero_market_cap_is_allowed(self):
        """Test that zero market_cap is accepted (non-negative)."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=0,
        )
        assert stock.market_cap == 0

    def test_negative_market_cap_raises_error(self):
        """Test that negative market_cap raises ValueError."""
        with pytest.raises(ValueError, match="non-negative"):
            Stock(
                ticker=Ticker("TCS"),
                exchange=Exchange.NSE,
                company_name="TCS",
                sector="IT",
                market_cap=-1000000000,
            )

    def test_invalid_market_cap_type_raises_error(self):
        """Test that non-numeric market_cap raises TypeError."""
        with pytest.raises(TypeError):
            Stock(
                ticker=Ticker("TCS"),
                exchange=Exchange.NSE,
                company_name="TCS",
                sector="IT",
                market_cap="not_a_number",
            )


class TestStockProperties:
    """Test Stock aggregate properties."""

    def test_stock_id_property(self):
        """Test stock_id property combines ticker and exchange."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        assert str(stock.stock_id) == "TCS@NSE"

    def test_properties_are_read_only(self):
        """Test that properties cannot be modified."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )

        # Attempt to modify should raise AttributeError
        with pytest.raises(AttributeError):
            stock.company_name = "New Name"


class TestStockMetricsFreshness:
    """Test stock metrics freshness checking."""

    def test_metrics_fresh_within_5_minutes(self):
        """Test that metrics < 5 min old are considered fresh."""
        now = datetime.now(UTC)
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
            last_update=now - timedelta(seconds=100),
        )
        assert stock.is_metrics_fresh() is True

    def test_metrics_stale_after_5_minutes(self):
        """Test that metrics > 5 min old are considered stale."""
        now = datetime.now(UTC)
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
            last_update=now - timedelta(seconds=301),
        )
        assert stock.is_metrics_fresh() is False

    def test_metrics_freshness_with_custom_max_age(self):
        """Test metrics freshness with custom max_age_seconds."""
        now = datetime.now(UTC)
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
            last_update=now - timedelta(seconds=50),
        )
        assert stock.is_metrics_fresh(max_age_seconds=100) is True
        assert stock.is_metrics_fresh(max_age_seconds=30) is False

    def test_mark_metrics_updated_with_timestamp(self):
        """Test updating last_update with custom timestamp."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
            last_update=datetime(2025, 1, 1, 0, 0, 0),
        )

        new_timestamp = datetime(2025, 5, 3, 14, 30, 0)
        stock.mark_metrics_updated(new_timestamp)
        assert stock.last_update == new_timestamp

    def test_mark_metrics_updated_defaults_to_now(self):
        """Test updating last_update with default (now)."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
            last_update=datetime(2025, 1, 1, 0, 0, 0),
        )

        now = datetime.now(UTC)
        stock.mark_metrics_updated()
        assert (now - stock.last_update).total_seconds() < 1


class TestStockEquality:
    """Test Stock equality based on stock_id."""

    def test_stocks_with_same_id_are_equal(self):
        """Test that stocks with same ticker and exchange are equal."""
        stock1 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Tata Consultancy Services",
            sector="IT",
            market_cap=Decimal("2800000000000"),
        )
        stock2 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Different Name",  # Different name but same stock_id
            sector="Different Sector",
            market_cap=Decimal("1000000000"),
        )
        # Equality based on stock_id, not on other attributes
        assert stock1 == stock2

    def test_stocks_with_different_ticker_not_equal(self):
        """Test stocks with different tickers are not equal."""
        stock1 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        stock2 = Stock(
            ticker=Ticker("INFY"),
            exchange=Exchange.NSE,
            company_name="Infosys",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        assert stock1 != stock2

    def test_stocks_with_different_exchange_not_equal(self):
        """Test stocks with different exchanges are not equal."""
        stock1 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        stock2 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NYSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        assert stock1 != stock2


class TestStockHash:
    """Test Stock hashing for use in sets/dicts."""

    def test_equal_stocks_have_same_hash(self):
        """Test that equal stocks have same hash."""
        stock1 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        stock2 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Different Name",
            sector="Different Sector",
            market_cap=Decimal("2000000000"),
        )
        assert hash(stock1) == hash(stock2)

    def test_stock_in_set(self):
        """Test using Stock in set."""
        stock1 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        stock2 = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Different Name",
            sector="Different Sector",
            market_cap=Decimal("2000000000"),
        )
        stock_set = {stock1, stock2}
        assert len(stock_set) == 1


class TestStockSerialization:
    """Test Stock serialization to dictionary."""

    def test_to_dict_includes_all_fields(self):
        """Test that to_dict includes all required fields."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Tata Consultancy Services",
            sector="Information Technology",
            market_cap=Decimal("2800000000000"),
        )

        stock_dict = stock.to_dict()

        assert stock_dict["ticker"] == "TCS"
        assert stock_dict["exchange"] == "NSE"
        assert stock_dict["stock_id"] == "TCS@NSE"
        assert stock_dict["company_name"] == "Tata Consultancy Services"
        assert stock_dict["sector"] == "Information Technology"
        assert stock_dict["market_cap"] == 2800000000000.0
        assert "last_update" in stock_dict

    def test_to_dict_serializable(self):
        """Test that to_dict output is JSON-serializable."""
        import json

        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )

        stock_dict = stock.to_dict()
        json_str = json.dumps(stock_dict)
        assert json_str is not None


class TestStockStringRepresentation:
    """Test Stock string representations."""

    def test_str_representation(self):
        """Test __str__ method."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Tata Consultancy Services",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        assert str(stock) == "Stock(TCS@NSE, Tata Consultancy Services)"

    def test_repr_representation(self):
        """Test __repr__ method."""
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Tata Consultancy Services",
            sector="IT",
            market_cap=Decimal("1000000000"),
        )
        assert "Stock(" in repr(stock)
        assert "TCS" in repr(stock)
        assert "NSE" in repr(stock)
