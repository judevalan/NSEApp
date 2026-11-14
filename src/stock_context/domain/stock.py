"""Stock aggregate root

Reference: spec.md:3.1 (Stock Aggregate)
"""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Optional

from .exchange import Exchange
from .stock_id import StockId
from .ticker import Ticker


class Stock:
    """Aggregate root representing a publicly traded company's equity.

    The Stock aggregate is the primary domain model in the Stock Information context.
    It represents a stock with core identity and metadata.

    Business rules (from spec.md:3.1):
    - Every Stock must have a valid Ticker and Exchange
    - StockId is immutable throughout Stock's lifecycle
    - A Stock can only be queried if current metrics exist (< 5 min old)

    Reference: spec.md:3.1 (Stock Aggregate)
    """

    def __init__(
        self,
        ticker: Ticker,
        exchange: Exchange,
        company_name: str,
        sector: str,
        market_cap: Decimal,
        last_update: Optional[datetime] = None,
    ) -> None:
        """Construct a Stock aggregate.

        Args:
            ticker: Stock ticker symbol (Ticker value object)
            exchange: Stock exchange (Exchange enum)
            company_name: Legal company name (non-empty string)
            sector: Industry sector (non-empty string)
            market_cap: Market capitalization in INR (Decimal, positive)
            last_update: When metrics were last refreshed (defaults to now)

        Raises:
            ValueError: If any invariant is violated
            TypeError: If types are incorrect
        """
        self._validate_inputs(ticker, exchange, company_name, sector, market_cap)

        self._stock_id = StockId(ticker, exchange)
        self._company_name = company_name.strip()
        self._sector = sector.strip()
        self._market_cap = market_cap
        self._last_update = last_update or datetime.now(UTC)

    @staticmethod
    def _validate_inputs(
        ticker: object,
        exchange: object,
        company_name: object,
        sector: object,
        market_cap: object,
    ) -> None:
        """Validate all inputs.

        Args:
            ticker: Must be Ticker instance
            exchange: Must be Exchange instance
            company_name: Must be non-empty string
            sector: Must be non-empty string
            market_cap: Must be positive Decimal

        Raises:
            TypeError: If types are incorrect
            ValueError: If values violate business rules
        """
        if not isinstance(ticker, Ticker):
            raise TypeError(f"ticker must be Ticker, not {type(ticker).__name__}")

        if not isinstance(exchange, Exchange):
            raise TypeError(f"exchange must be Exchange, not {type(exchange).__name__}")

        if not isinstance(company_name, str) or not company_name.strip():
            raise ValueError("company_name must be non-empty string")

        if not isinstance(sector, str) or not sector.strip():
            raise ValueError("sector must be non-empty string")

        if not isinstance(market_cap, (int, float, Decimal)):
            raise TypeError(
                f"market_cap must be numeric, not {type(market_cap).__name__}"
            )

        market_cap_decimal = Decimal(str(market_cap))
        if market_cap_decimal < 0:
            raise ValueError(
                f"market_cap must be non-negative, got {market_cap_decimal}"
            )

    # Properties - read-only access to aggregate state

    @property
    def stock_id(self) -> StockId:
        """Get the aggregate root ID (immutable)."""
        return self._stock_id

    @property
    def ticker(self) -> Ticker:
        """Get ticker symbol."""
        return self._stock_id.ticker

    @property
    def exchange(self) -> Exchange:
        """Get exchange."""
        return self._stock_id.exchange

    @property
    def company_name(self) -> str:
        """Get company name."""
        return self._company_name

    @property
    def sector(self) -> str:
        """Get industry sector."""
        return self._sector

    @property
    def market_cap(self) -> Decimal:
        """Get market capitalization."""
        return self._market_cap

    @property
    def last_update(self) -> datetime:
        """Get timestamp of last metrics update."""
        return self._last_update

    # Behavior - domain methods

    def is_metrics_fresh(self, max_age_seconds: int = 300) -> bool:
        """Check if metrics are fresh (within max_age_seconds).

        Business rule: Metrics older than 5 minutes are considered stale.

        Args:
            max_age_seconds: Maximum allowed age in seconds (default 300 = 5 min)

        Returns:
            True if metrics are fresh, False if stale
        """
        age = (datetime.now(UTC) - self._last_update).total_seconds()
        return age <= max_age_seconds

    def mark_metrics_updated(self, timestamp: Optional[datetime] = None) -> None:
        """Update the last_update timestamp when new metrics arrive.

        Args:
            timestamp: When metrics were fetched (defaults to now)
        """
        self._last_update = timestamp or datetime.now(UTC)

    # Serialization support

    def to_dict(self) -> dict:
        """Convert aggregate to dictionary for serialization.

        Returns:
            Dictionary representation of Stock
        """
        return {
            "stock_id": str(self._stock_id),
            "ticker": str(self._stock_id.ticker),
            "exchange": str(self._stock_id.exchange),
            "company_name": self._company_name,
            "sector": self._sector,
            "market_cap": float(self._market_cap),
            "last_update": self._last_update.isoformat(),
        }

    def __str__(self) -> str:
        """Return string representation."""
        return f"Stock({self._stock_id}, {self._company_name})"

    def __repr__(self) -> str:
        """Return detailed representation."""
        return (
            f"Stock(ticker={self._stock_id.ticker!r}, "
            f"exchange={self._stock_id.exchange!r}, "
            f"company_name={self._company_name!r})"
        )

    def __eq__(self, other: object) -> bool:
        """Check equality based on stock_id.

        Two stocks are equal if they have the same ticker and exchange.
        """
        if isinstance(other, Stock):
            return self._stock_id == other._stock_id
        return False

    def __hash__(self) -> int:
        """Return hash based on stock_id."""
        return hash(self._stock_id)
