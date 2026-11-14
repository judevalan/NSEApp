"""MetricsRepository ABC and InMemoryMetricsRepository for Valuation context

Reference: plan.md:2.2 (Repository Pattern)
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, List, Optional

from .domain.financial_metrics import FinancialMetrics


class MetricsRepository(ABC):
    """Abstract interface for FinancialMetrics persistence."""

    @abstractmethod
    def save(self, metrics: FinancialMetrics) -> None:
        """Persist a FinancialMetrics snapshot (appends; does not overwrite)."""

    @abstractmethod
    def get_latest(self, ticker_symbol: str) -> Optional[FinancialMetrics]:
        """Return the most recent FinancialMetrics for ticker, or None."""

    @abstractmethod
    def get_timeseries(
        self, ticker_symbol: str, start: datetime, end: datetime
    ) -> List[FinancialMetrics]:
        """Return all snapshots for ticker in [start, end] ordered by timestamp ascending."""


class InMemoryMetricsRepository(MetricsRepository):
    """In-memory fake MetricsRepository for unit testing.

    Each instance has its own isolated store — no shared state between instances.
    """

    def __init__(self) -> None:
        self._store: Dict[str, List[FinancialMetrics]] = {}

    def save(self, metrics: FinancialMetrics) -> None:
        key = metrics.ticker_symbol
        if key not in self._store:
            self._store[key] = []
        self._store[key].append(metrics)

    def get_latest(self, ticker_symbol: str) -> Optional[FinancialMetrics]:
        snapshots = self._store.get(ticker_symbol.upper(), [])
        if not snapshots:
            return None
        return max(snapshots, key=lambda m: m.timestamp.value)

    def get_timeseries(
        self, ticker_symbol: str, start: datetime, end: datetime
    ) -> List[FinancialMetrics]:
        snapshots = self._store.get(ticker_symbol.upper(), [])
        filtered = [m for m in snapshots if start <= m.timestamp.value <= end]
        return sorted(filtered, key=lambda m: m.timestamp.value)
