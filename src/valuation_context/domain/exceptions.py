"""Domain exceptions for Valuation Analysis context"""


class ValuationContextError(Exception):
    """Base exception for all Valuation Context domain errors."""


class MetricsFetchError(ValuationContextError):
    """Raised when fetching metrics from an external source fails.

    Args:
        ticker: The ticker symbol that failed
        reason: Human-readable explanation
    """

    def __init__(self, ticker: str, reason: str) -> None:
        self.ticker = ticker
        self.reason = reason
        super().__init__(f"Failed to fetch metrics for '{ticker}': {reason}")


class MetricsNotFoundError(ValuationContextError):
    """Raised when no metrics exist for a given ticker."""

    def __init__(self, ticker: str) -> None:
        self.ticker = ticker
        super().__init__(f"No metrics found for ticker '{ticker}'")
