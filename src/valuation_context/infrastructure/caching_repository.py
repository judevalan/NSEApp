"""CachingMetricsRepository — Redis cache-aside decorator

Wraps any MetricsRepository with a Redis cache layer.
Cache key: stock_metrics:{ticker_symbol}:latest
TTL: 300 seconds (matches Yahoo Finance polling frequency per ADR-5)

On Redis failure: silently falls back to the wrapped repository; logs warning.

Reference: plan.md:ADR-5 (Caching Strategy)
"""

import json
import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from ..domain.financial_metrics import FinancialMetrics, MetricTimestamp
from ..domain.metrics import EPS, Debt, PBRatio, PERatio, PriceToCashFlow
from ..repository import MetricsRepository

logger = logging.getLogger(__name__)

CACHE_TTL = 300  # seconds


def _metrics_to_dict(m: FinancialMetrics) -> dict:
    return {
        "ticker_symbol": m.ticker_symbol,
        "pe_ratio": str(m.pe_ratio.value),
        "pb_ratio": str(m.pb_ratio.value),
        "price_to_cash_flow": (
            str(m.price_to_cash_flow.value) if m.price_to_cash_flow is not None else None
        ),
        "eps_value": str(m.eps.value),
        "eps_currency": m.eps.currency,
        "debt_amount": str(m.debt.amount),
        "debt_currency": m.debt.currency,
        "timestamp": m.timestamp.value.isoformat(),
    }


def _dict_to_metrics(d: dict) -> FinancialMetrics:
    raw_pcf = d.get("price_to_cash_flow")
    return FinancialMetrics(
        ticker_symbol=d["ticker_symbol"],
        pe_ratio=PERatio(Decimal(d["pe_ratio"])),
        pb_ratio=PBRatio(Decimal(d["pb_ratio"])),
        price_to_cash_flow=(
            PriceToCashFlow(Decimal(raw_pcf)) if raw_pcf is not None else None
        ),
        eps=EPS(Decimal(d["eps_value"]), d["eps_currency"]),
        debt=Debt(Decimal(d["debt_amount"]), d["debt_currency"]),
        timestamp=MetricTimestamp(datetime.fromisoformat(d["timestamp"])),
    )


class CachingMetricsRepository(MetricsRepository):
    """Cache-aside MetricsRepository wrapping any delegate repository with Redis."""

    def __init__(self, delegate: MetricsRepository, redis_client) -> None:
        self._delegate = delegate
        self._redis = redis_client

    def _cache_key(self, ticker_symbol: str) -> str:
        return f"stock_metrics:{ticker_symbol.upper()}:latest"

    def get_latest(self, ticker_symbol: str) -> Optional[FinancialMetrics]:
        key = self._cache_key(ticker_symbol)
        # Try cache first
        try:
            cached = self._redis.get(key)
            if cached:
                return _dict_to_metrics(json.loads(cached))
        except Exception as exc:
            logger.warning(
                "Redis read error for key %s: %s — falling back to delegate", key, exc
            )

        # Cache miss or Redis error: fetch from delegate
        metrics = self._delegate.get_latest(ticker_symbol)

        # Write to cache if we got a result
        if metrics is not None:
            try:
                self._redis.set(
                    key, json.dumps(_metrics_to_dict(metrics)), ex=CACHE_TTL
                )
            except Exception as exc:
                logger.warning(
                    "Redis write error for key %s: %s — skipping cache write", key, exc
                )

        return metrics

    def save(self, metrics: FinancialMetrics) -> None:
        """Delegates directly; does not interact with cache."""
        self._delegate.save(metrics)

    def get_timeseries(
        self, ticker_symbol: str, start: datetime, end: datetime
    ) -> List[FinancialMetrics]:
        """Delegates directly; does not interact with cache."""
        return self._delegate.get_timeseries(ticker_symbol, start, end)
