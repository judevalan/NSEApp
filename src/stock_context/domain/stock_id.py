"""StockId value object combining ticker and exchange

Reference: spec.md:3.1 (Stock Aggregate) - StockId
"""
from typing import Union
from .ticker import Ticker
from .exchange import Exchange


class StockId:
    """Immutable value object representing a unique stock identifier.
    
    StockId combines Ticker + Exchange to uniquely identify a stock globally.
    For example: TCS@NSE, TCS@NYSE would be different stocks.
    
    Business rules:
    - Combination of valid Ticker and Exchange
    - Immutable throughout Stock's lifecycle
    - Used as aggregate root ID
    
    Reference: spec.md:3.1
    """
    
    def __init__(self, ticker: Union[str, Ticker], exchange: Union[str, Exchange]) -> None:
        """Construct a StockId.
        
        Args:
            ticker: Stock ticker symbol (string or Ticker object)
            exchange: Stock exchange (string or Exchange enum)
            
        Raises:
            ValueError: If ticker or exchange is invalid
            TypeError: If types are incorrect
        """
        # Normalize ticker
        if isinstance(ticker, str):
            self._ticker = Ticker(ticker)
        elif isinstance(ticker, Ticker):
            self._ticker = ticker
        else:
            raise TypeError(f"ticker must be str or Ticker, not {type(ticker).__name__}")
        
        # Normalize exchange
        if isinstance(exchange, str):
            if not Exchange.is_valid(exchange):
                raise ValueError(f"Invalid exchange: {exchange}")
            self._exchange = Exchange(exchange)
        elif isinstance(exchange, Exchange):
            self._exchange = exchange
        else:
            raise TypeError(f"exchange must be str or Exchange, not {type(exchange).__name__}")
    
    @property
    def ticker(self) -> Ticker:
        """Get the ticker component."""
        return self._ticker
    
    @property
    def exchange(self) -> Exchange:
        """Get the exchange component."""
        return self._exchange
    
    @property
    def symbol(self) -> str:
        """Get ticker symbol as string."""
        return str(self._ticker)
    
    def __str__(self) -> str:
        """Return string representation (e.g., "TCS@NSE")."""
        return f"{self._ticker}@{self._exchange}"
    
    def __repr__(self) -> str:
        """Return detailed representation."""
        return f"StockId('{self._ticker}', '{self._exchange}')"
    
    def __eq__(self, other: object) -> bool:
        """Check equality.
        
        Args:
            other: Object to compare with
            
        Returns:
            True if both represent same stock
        """
        if isinstance(other, StockId):
            return self._ticker == other._ticker and self._exchange == other._exchange
        if isinstance(other, str):
            # Support comparison with string like "TCS@NSE"
            try:
                parts = other.split("@")
                if len(parts) == 2:
                    return self._ticker == Ticker(parts[0]) and self._exchange == Exchange(parts[1])
            except (ValueError, IndexError):
                pass
        return False
    
    def __hash__(self) -> int:
        """Return hash for use in sets/dicts."""
        return hash((self._ticker.symbol, self._exchange.value))
    
    def __lt__(self, other: "StockId") -> bool:
        """Support sorting by ticker then exchange."""
        if not isinstance(other, StockId):
            return NotImplemented
        if self._ticker != other._ticker:
            return self._ticker < other._ticker
        return self._exchange.value < other._exchange.value
