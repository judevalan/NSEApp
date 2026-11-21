"""Unit tests for StockFactory

Reference: nseapp-domain-model spec (stock-factory capability)
Reference: tasks.md §Story-1.1 (Stock Domain Model)
"""

import pytest

from src.stock_context.domain import Exchange, Stock
from src.stock_context.domain.exceptions import (
    InvalidExchangeError,
    InvalidTickerError,
    StockDomainError,
)
from src.stock_context.factory import StockFactory

pytestmark = pytest.mark.spec("stock-factory")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def make_stock(**overrides):
    """Build a valid StockFactory.create() call with sensible defaults."""
    defaults = dict(
        ticker="TCS",
        exchange="NSE",
        company_name="Tata Consultancy Services",
        sector="Technology",
        market_cap=900_000_000_000,
    )
    defaults.update(overrides)
    return StockFactory.create(**defaults)


# ---------------------------------------------------------------------------
# Ticker normalisation
# ---------------------------------------------------------------------------


class TestStockFactoryTickerNormalisation:
    """Test that factory normalises ticker input."""

    def test_lowercase_ticker_is_normalised_to_uppercase(self):
        """Lowercase ticker 'sbin' is normalised to 'SBIN'."""
        stock = make_stock(ticker="sbin")
        assert stock.stock_id.ticker.value == "SBIN"

    def test_mixed_case_ticker_is_normalised(self):
        """Mixed-case ticker 'tCs' is normalised to 'TCS'."""
        stock = make_stock(ticker="tCs")
        assert stock.stock_id.ticker.value == "TCS"

    def test_valid_uppercase_ticker_is_accepted_unchanged(self):
        """Valid uppercase ticker 'TCS' is returned unchanged."""
        stock = make_stock(ticker="TCS")
        assert stock.stock_id.ticker.value == "TCS"

    def test_ticker_with_surrounding_whitespace_is_normalised(self):
        """Ticker with whitespace '  TCS  ' is stripped and accepted."""
        stock = make_stock(ticker="  TCS  ")
        assert stock.stock_id.ticker.value == "TCS"


# ---------------------------------------------------------------------------
# Ticker validation failures
# ---------------------------------------------------------------------------


class TestStockFactoryTickerValidation:
    """Test that factory rejects invalid ticker input."""

    def test_ticker_with_hyphen_raises_invalid_ticker_error(self):
        """Ticker 'SB-IN' (contains hyphen) raises InvalidTickerError."""
        with pytest.raises(InvalidTickerError) as exc_info:
            make_stock(ticker="SB-IN")
        assert "SB-IN" in str(exc_info.value)

    def test_ticker_exceeding_10_chars_raises_invalid_ticker_error(self):
        """Ticker 'TOOLONGTICK' (> 10 chars) raises InvalidTickerError."""
        with pytest.raises(InvalidTickerError):
            make_stock(ticker="TOOLONGTICK")

    def test_empty_ticker_raises_invalid_ticker_error(self):
        """Empty ticker '' raises InvalidTickerError."""
        with pytest.raises(InvalidTickerError):
            make_stock(ticker="")

    def test_whitespace_only_ticker_raises_invalid_ticker_error(self):
        """Whitespace-only ticker '   ' raises InvalidTickerError."""
        with pytest.raises(InvalidTickerError):
            make_stock(ticker="   ")

    def test_ticker_with_special_chars_raises_invalid_ticker_error(self):
        """Ticker 'TCS!' raises InvalidTickerError."""
        with pytest.raises(InvalidTickerError):
            make_stock(ticker="TCS!")


# ---------------------------------------------------------------------------
# Exchange normalisation
# ---------------------------------------------------------------------------


class TestStockFactoryExchangeNormalisation:
    """Test that factory normalises exchange input."""

    def test_lowercase_exchange_is_normalised_to_enum(self):
        """Lowercase exchange 'nse' resolves to Exchange.NSE."""
        stock = make_stock(exchange="nse")
        assert stock.stock_id.exchange == Exchange.NSE

    def test_mixed_case_exchange_is_normalised(self):
        """Mixed-case exchange 'NsE' resolves to Exchange.NSE."""
        stock = make_stock(exchange="NsE")
        assert stock.stock_id.exchange == Exchange.NSE

    def test_uppercase_exchange_is_accepted(self):
        """Uppercase exchange 'BSE' resolves to Exchange.BSE."""
        stock = make_stock(exchange="BSE")
        assert stock.stock_id.exchange == Exchange.BSE

    def test_exchange_with_surrounding_whitespace_is_normalised(self):
        """Exchange '  NSE  ' is stripped and accepted."""
        stock = make_stock(exchange="  NSE  ")
        assert stock.stock_id.exchange == Exchange.NSE


# ---------------------------------------------------------------------------
# Exchange validation failures
# ---------------------------------------------------------------------------


class TestStockFactoryExchangeValidation:
    """Test that factory rejects unsupported exchange values."""

    def test_unknown_exchange_raises_invalid_exchange_error(self):
        """Unknown exchange 'UNKNOWN' raises InvalidExchangeError."""
        with pytest.raises(InvalidExchangeError) as exc_info:
            make_stock(exchange="UNKNOWN")
        assert "UNKNOWN" in str(exc_info.value)

    def test_empty_exchange_raises_invalid_exchange_error(self):
        """Empty exchange '' raises InvalidExchangeError."""
        with pytest.raises(InvalidExchangeError):
            make_stock(exchange="")

    def test_whitespace_only_exchange_raises_invalid_exchange_error(self):
        """Whitespace-only exchange '   ' raises InvalidExchangeError."""
        with pytest.raises(InvalidExchangeError):
            make_stock(exchange="   ")


# ---------------------------------------------------------------------------
# Exception hierarchy
# ---------------------------------------------------------------------------


class TestStockFactoryExceptionHierarchy:
    """Test that factory exceptions are catchable as StockDomainError."""

    def test_invalid_ticker_error_is_catchable_as_stock_domain_error(self):
        """InvalidTickerError can be caught with 'except StockDomainError'."""
        with pytest.raises(StockDomainError):
            make_stock(ticker="SB-IN")

    def test_invalid_exchange_error_is_catchable_as_stock_domain_error(self):
        """InvalidExchangeError can be caught with 'except StockDomainError'."""
        with pytest.raises(StockDomainError):
            make_stock(exchange="UNKNOWN")

    def test_invalid_ticker_error_message_contains_ticker_value(self):
        """InvalidTickerError message contains the bad ticker value."""
        with pytest.raises(InvalidTickerError) as exc_info:
            make_stock(ticker="SB-IN")
        error_msg = str(exc_info.value)
        assert "SB-IN" in error_msg

    def test_invalid_exchange_error_message_contains_exchange_value(self):
        """InvalidExchangeError message contains the bad exchange value."""
        with pytest.raises(InvalidExchangeError) as exc_info:
            make_stock(exchange="GARBAGE")
        error_msg = str(exc_info.value)
        assert "GARBAGE" in error_msg

    def test_invalid_ticker_error_attributes(self):
        """InvalidTickerError exposes .ticker and .reason attributes."""
        with pytest.raises(InvalidTickerError) as exc_info:
            make_stock(ticker="TOOLONGTICK")
        assert exc_info.value.ticker == "TOOLONGTICK"
        assert exc_info.value.reason is not None

    def test_invalid_exchange_error_attributes(self):
        """InvalidExchangeError exposes .exchange and .reason attributes."""
        with pytest.raises(InvalidExchangeError) as exc_info:
            make_stock(exchange="BADEX")
        assert exc_info.value.exchange == "BADEX"
        assert exc_info.value.reason is not None


# ---------------------------------------------------------------------------
# Stateless factory
# ---------------------------------------------------------------------------


class TestStockFactoryStateless:
    """Test that StockFactory is callable directly on the class."""

    def test_factory_is_callable_without_instantiation(self):
        """StockFactory.create() works without creating a StockFactory instance."""
        stock = StockFactory.create(
            ticker="INFY",
            exchange="NSE",
            company_name="Infosys",
            sector="Technology",
            market_cap=600_000_000_000,
        )
        assert isinstance(stock, Stock)
        assert stock.stock_id.ticker.value == "INFY"

    def test_factory_returns_stock_instance(self):
        """StockFactory.create() always returns a Stock instance."""
        stock = make_stock()
        assert isinstance(stock, Stock)

    def test_factory_all_supported_exchanges(self):
        """StockFactory.create() accepts all five supported exchanges."""
        for exchange_code in ("NSE", "BSE", "NYSE", "NASDAQ", "LSE"):
            stock = make_stock(exchange=exchange_code)
            assert stock.stock_id.exchange == Exchange(exchange_code)
