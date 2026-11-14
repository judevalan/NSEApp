"""Stock Exchange enumeration

Represents all supported stock exchanges for NSEApp.
"""

from enum import Enum


class Exchange(str, Enum):
    """Supported stock exchanges.

    Extends str to allow easy serialization and comparison.

    Reference: spec.md:3.1 (Stock Aggregate)
    """

    # Indian Exchanges
    NSE = "NSE"  # National Stock Exchange of India
    BSE = "BSE"  # Bombay Stock Exchange

    # US Exchanges
    NYSE = "NYSE"  # New York Stock Exchange
    NASDAQ = "NASDAQ"  # NASDAQ Stock Market

    LSE = "LSE"  # London Stock Exchange

    # Future expansion (Phase 1+)
    # TSE = "TSE"  # Tokyo Stock Exchange
    # SSE = "SSE"  # Shanghai Stock Exchange

    def __str__(self) -> str:
        """Return exchange code as string."""
        return self.value

    @classmethod
    def is_valid(cls, value: str) -> bool:
        """Check if a value is a valid exchange code.

        Args:
            value: Exchange code to validate

        Returns:
            True if valid, False otherwise
        """
        try:
            cls(value)
            return True
        except ValueError:
            return False
