"""StockFactory for validated construction of Stock aggregates

Reference: spec.md:3.1 (Stock Aggregate)
Reference: plan.md:2.1 (Factory Pattern)
Reference: nseapp-domain-model spec (stock-factory capability)
"""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from .domain.exceptions import InvalidExchangeError, InvalidTickerError
from .domain.exchange import Exchange
from .domain.stock import Stock
from .domain.stock_id import StockId
from .domain.ticker import Ticker


class StockFactory:
    """Factory for constructing valid Stock aggregates from raw input.

    StockFactory.create() is the sole authorised path for constructing Stock
    objects from external or user-supplied input. It normalises raw strings,
    enforces all business invariants, and raises domain-specific exceptions
    on failure.

    This class is stateless — use StockFactory.create(...) directly without
    instantiating the class.

    Example:
        stock = StockFactory.create(
            ticker="sbin",
            exchange="nse",
            company_name="State Bank of India",
            sector="Finance",
            market_cap=50_000_000_000,
        )
        assert stock.stock_id.ticker.value == "SBIN"
        assert stock.stock_id.exchange == Exchange.NSE
    """

    @staticmethod
    def create(
        ticker: str,
        exchange: str,
        company_name: str,
        sector: str,
        market_cap: float,
        last_update: Optional[datetime] = None,
    ) -> Stock:
        """Construct a validated Stock aggregate from raw input.

        Args:
            ticker: Stock ticker symbol (case-insensitive; normalised to uppercase)
            exchange: Exchange code (case-insensitive; normalised to uppercase)
            company_name: Legal company name (non-empty)
            sector: Industry sector (non-empty)
            market_cap: Market capitalisation (non-negative float)
            last_update: Timestamp of last metrics update (defaults to now)

        Returns:
            A fully validated Stock aggregate

        Raises:
            InvalidTickerError: If ticker is empty, too long, or contains non-alphanumeric characters
            InvalidExchangeError: If exchange is empty or not a supported exchange code
            ValueError: If company_name or sector is empty, or market_cap is negative
        """
        # Normalise inputs
        normalised_ticker = ticker.strip().upper()
        normalised_exchange = exchange.strip().upper()

        # Validate and construct Ticker value object
        try:
            ticker_vo = Ticker(normalised_ticker)
        except ValueError as e:
            raise InvalidTickerError(ticker, str(e)) from e

        # Validate and construct Exchange enum
        try:
            exchange_vo = Exchange(normalised_exchange)
        except ValueError:
            supported = ", ".join(e.value for e in Exchange)
            raise InvalidExchangeError(
                exchange,
                f"not a supported exchange. Supported exchanges: {supported}",
            )

        # Construct and return the Stock aggregate
        return Stock(
            ticker=ticker_vo,
            exchange=exchange_vo,
            company_name=company_name,
            sector=sector,
            market_cap=Decimal(str(market_cap)),
            last_update=last_update,
        )
