"""News Context Domain Exceptions"""

from __future__ import annotations


class NewsContextError(Exception):
    """Base exception for news context errors."""

    def __init__(self, ticker: str, message: str):
        self.ticker = ticker
        self.message = message
        super().__init__(f"[{ticker}] {message}")


class NewsFetchError(NewsContextError):
    """Raised when news fetch from external source fails."""

    pass


class NewsValidationError(NewsContextError):
    """Raised when news data validation fails."""

    pass