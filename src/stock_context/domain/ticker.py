"""Ticker value object for stock symbols

Reference: spec.md:3.1 (Stock Aggregate)
"""

from typing import Union


class Ticker:
    """Immutable value object representing a stock ticker symbol.

    Business rules:
    - Uppercase alphanumeric only
    - 1-10 characters (allows both short tickers like "TCS" and longer ones like "HDFCBANK")
    - Examples: "TCS", "SBIN", "INFY", "RELIANCE", "HDFCBANK"

    Raises:
        ValueError: If ticker violates any business rule
    """

    __slots__ = ("_symbol",)

    def __init__(self, symbol: Union[str, "Ticker"]) -> None:
        """Construct a Ticker.

        Args:
            symbol: Stock symbol (string) or existing Ticker

        Raises:
            ValueError: If symbol is invalid
            TypeError: If symbol is not string or Ticker
        """
        if isinstance(symbol, Ticker):
            self._symbol = symbol._symbol
        elif isinstance(symbol, str):
            self._validate(symbol)
            self._symbol = symbol.strip().upper()
        else:
            raise TypeError(
                f"Ticker must be str or Ticker, not {type(symbol).__name__}"
            )

    @staticmethod
    def _validate(symbol: str) -> None:
        """Validate ticker format.

        Args:
            symbol: Symbol to validate

        Raises:
            ValueError: If validation fails
        """
        # Strip whitespace and check if empty
        stripped = symbol.strip()
        if not stripped:
            raise ValueError("Ticker symbol cannot be empty")

        if len(stripped) > 10 or len(stripped) < 1:
            raise ValueError(f"Ticker must be 1-10 characters, got {len(stripped)}")

        # Strictly alphanumeric only (no hyphens, spaces, or special chars)
        if not stripped.isalnum():
            raise ValueError(f"Ticker must be alphanumeric, got: {stripped}")

    def __setattr__(self, name: str, value: object) -> None:
        """Prevent modification after construction."""
        if hasattr(self, "_symbol"):
            raise AttributeError(f"Ticker is immutable. Cannot set '{name}'")
        super().__setattr__(name, value)

    @property
    def symbol(self) -> str:
        """Return the ticker symbol."""
        return self._symbol

    @property
    def value(self) -> str:
        """Return the ticker symbol (alias for symbol).

        Provided so spec scenarios can use ticker.value consistently
        with the Value Object naming convention.
        """
        return self._symbol

    def __str__(self) -> str:
        """Return string representation."""
        return self._symbol

    def __repr__(self) -> str:
        """Return detailed representation."""
        return f"Ticker('{self._symbol}')"

    def __eq__(self, other: object) -> bool:
        """Check equality.

        Args:
            other: Object to compare with

        Returns:
            True if both represent same ticker
        """
        if isinstance(other, Ticker):
            return self._symbol == other._symbol
        if isinstance(other, str):
            return self._symbol == other.upper()
        return False

    def __hash__(self) -> int:
        """Return hash for use in sets/dicts."""
        return hash(self._symbol)

    def __lt__(self, other: "Ticker") -> bool:
        """Support sorting by ticker symbol."""
        if not isinstance(other, Ticker):
            return NotImplemented
        return self._symbol < other._symbol
