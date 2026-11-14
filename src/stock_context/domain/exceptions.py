"""Domain exceptions for Stock Information context

Reference: nseapp-domain-model spec (stock-factory capability)
"""


class StockDomainError(Exception):
    """Base exception for all Stock domain errors.

    Allows callers to catch all domain errors with a single except clause:
        except StockDomainError: ...
    """


class InvalidTickerError(StockDomainError):
    """Raised when a ticker symbol fails validation.

    Args:
        ticker: The invalid ticker value
        reason: Human-readable explanation of why it failed

    Example:
        raise InvalidTickerError("SB-IN", "only alphanumeric characters are allowed")
    """

    def __init__(self, ticker: str, reason: str) -> None:
        self.ticker = ticker
        self.reason = reason
        super().__init__(f"Invalid ticker '{ticker}': {reason}")


class InvalidExchangeError(StockDomainError):
    """Raised when an exchange value fails validation.

    Args:
        exchange: The invalid exchange value
        reason: Human-readable explanation of why it failed

    Example:
        raise InvalidExchangeError("UNKNOWN", "not a supported exchange")
    """

    def __init__(self, exchange: str, reason: str) -> None:
        self.exchange = exchange
        self.reason = reason
        super().__init__(f"Invalid exchange '{exchange}': {reason}")
