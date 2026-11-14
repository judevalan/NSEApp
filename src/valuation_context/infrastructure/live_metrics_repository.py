"""Live MetricsRepository that fetches metrics from Yahoo Finance on-demand

Implements cache-aside pattern with graceful degradation.
Returns partial data with confidence score when full metrics unavailable.

Reference: plan.md:ADR-4 (Time-Series Database)
Reference: spec.md:3.2 (FinancialMetrics Aggregate)
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional, List, Dict

from ..domain.financial_metrics import FinancialMetrics
from ..repository import MetricsRepository
from src.clients.yahoo_finance import YahooFinanceClient

logger = logging.getLogger(__name__)


def _partial_from_values(values) -> Dict[str, Optional[Decimal]]:
    """Flatten the client's raw extraction into API-shaped ratio keys.

    Used when the aggregate could not be built so that individually-parsed
    ratios are still reported rather than dropped. Returns an empty mapping
    when the quote result carries no raw values.
    """
    if values is None:
        return {}
    return {
        "pe_ratio": values.trailing_pe,
        "pb_ratio": values.price_to_book,
        "price_to_cash_flow": values.price_to_free_cash_flow,
        "eps": values.trailing_eps,
        "debt": values.total_debt,
        "dividend_yield": values.dividend_yield,
        "beta": values.beta,
        "return_on_equity": values.return_on_equity,
        "profit_margin": values.profit_margins,
        "revenue_growth": values.revenue_growth,
        "price": values.price,
    }


@dataclass
class MetricsFetchResult:
    """Enhanced result with data quality information."""
    metrics: Optional[FinancialMetrics]
    confidence: float
    missing_fields: List[str]
    source: str
    cached: bool = False
    price: Optional[Decimal] = None
    currency: Optional[str] = None
    market_cap: Optional[int] = None
    company_name: Optional[str] = None
    metrics_age_minutes: Optional[int] = None
    # Individually-parsed ratios, kept even when the aggregate could not be
    # built. The API surfaces these instead of nulling every field.
    partial_metrics: Optional[Dict[str, Optional[Decimal]]] = None


class LiveMetricsRepository(MetricsRepository):
    """Live MetricsRepository that fetches data from the shared Yahoo client.

    Features:
    - Fetches real-time data from the shared ``YahooFinanceClient`` for any ticker
    - Handles NSE tickers with automatic .NS suffix appending
    - Graceful degradation: returns partial data with confidence score
    - Simple in-memory cache to reduce API calls
    - Logs fetch quality for monitoring
    """

    def __init__(self, client: Optional[YahooFinanceClient] = None):
        """Initialize LiveMetricsRepository.

        Args:
            client: shared YahooFinanceClient instance (creates default if None)
        """
        self._client = client or YahooFinanceClient()
        self._cache: dict[str, MetricsFetchResult] = {}
        self._cache_ttl_seconds = 3600  # 1 hour cache — reduces Yahoo Finance rate-limit pressure
        self._last_fetched: dict[str, datetime] = {}

    def save(self, metrics: FinancialMetrics) -> None:
        """Cache metrics for future requests."""
        cache_key = metrics.ticker_symbol.upper()
        self._cache[cache_key] = MetricsFetchResult(
            metrics=metrics,
            confidence=1.0,
            missing_fields=[],
            source="manual_save",
            cached=False,
            metrics_age_minutes=0,
        )

    def get_latest(self, ticker_symbol: str) -> Optional[FinancialMetrics]:
        """Fetch latest metrics for ticker from Yahoo Finance.
        
        Args:
            ticker_symbol: Stock ticker (e.g., "SBIN", "TCS")
            
        Returns:
            FinancialMetrics if successfully fetched, None on complete failure
        """
        result = self._fetch_with_cache(ticker_symbol)
        return result.metrics if result else None

    def get_latest_with_quality(self, ticker_symbol: str) -> Optional[MetricsFetchResult]:
        """Fetch metrics with data quality information.
        
        Args:
            ticker_symbol: Stock ticker (e.g., "SBIN", "TCS")
            
        Returns:
            MetricsFetchResult with confidence score and missing fields
        """
        return self._fetch_with_cache(ticker_symbol)



    def _prepare_ticker(self, ticker_symbol: str) -> str:
        """Prepare ticker for Yahoo Finance API.
        
        Returns the best ticker variant to try. For full fallback logic,
        use _get_ticker_variants() instead.
        """
        ticker = ticker_symbol.upper()
        if not ticker.endswith('.NS') and not ticker.endswith('.BO'):
            ticker = f"{ticker}.NS"
        return ticker

    def _get_ticker_variants(self, ticker_symbol: str) -> List[str]:
        """Generate ticker symbol variants to try.
        
        Tries suffixes in order of likelihood for Indian stocks:
        1. .NS (NSE) - most common for Indian stocks
        2. .BO (BSE) - fallback for stocks that moved to BSE
        3. Raw symbol - some stocks work without suffix
        """
        ticker = ticker_symbol.upper()
        variants = []
        if not ticker.endswith('.NS') and not ticker.endswith('.BO'):
            variants.append(f"{ticker}.NS")
            variants.append(f"{ticker}.BO")
            variants.append(ticker)
        else:
            variants.append(ticker)
        return variants

    def _fetch_with_fallback(self, ticker_symbol: str) -> Optional[MetricsFetchResult]:
        """Fetch metrics with ticker fallback.

        Tries multiple ticker variants (.NS, .BO, raw) until one succeeds.
        Partial (degraded) results — where no valuation aggregate could be
        built but some fields were returned — are preserved so the API can
        surface the data-quality warnings instead of silently dropping data.
        """
        ticker_variants = self._get_ticker_variants(ticker_symbol)
        now = datetime.now()

        for variant in ticker_variants:
            logger.info("Trying ticker variant: %s", variant)
            result = self._client.fetch_quote(variant)

            has_data = result.metrics is not None or (
                result.missing_fields and result.missing_fields != ["all"]
            )
            if not has_data:
                logger.debug("Ticker variant %s failed, trying next...", variant)
                continue

            metrics_age_minutes = None
            if result.metrics is not None and result.metrics.timestamp is not None:
                ts = result.metrics.timestamp.value
                if isinstance(ts, datetime):
                    if ts.tzinfo is None:
                        ts = ts.replace(tzinfo=timezone.utc)
                    metrics_age_minutes = int(
                        (now.astimezone(timezone.utc) - ts).total_seconds() // 60
                    )

            fetch_result = MetricsFetchResult(
                metrics=result.metrics,
                confidence=result.confidence,
                missing_fields=result.missing_fields,
                source=result.source,
                cached=False,
                price=result.price,
                currency=result.currency,
                market_cap=result.market_cap,
                company_name=result.company_name,
                metrics_age_minutes=metrics_age_minutes,
                partial_metrics=_partial_from_values(getattr(result, "values", None)),
            )
            # Cache with original ticker as key for consistent lookup
            cache_key = ticker_symbol.upper()
            self._cache[cache_key] = fetch_result
            self._last_fetched[cache_key] = now

            if result.missing_fields:
                logger.warning(
                    "Partial data for %s (via %s): confidence=%.0f%%, missing=%s",
                    ticker_symbol, variant, result.confidence * 100, result.missing_fields
                )
            else:
                logger.info("Successfully fetched metrics for %s via %s", ticker_symbol, variant)

            return fetch_result

        logger.error("All ticker variants failed for %s: %s", ticker_symbol, ticker_variants)
        return None

    def _fetch_with_cache(self, ticker_symbol: str) -> Optional[MetricsFetchResult]:
        """Fetch with in-memory caching and ticker fallback."""
        cache_key = ticker_symbol.upper()
        now = datetime.now()
        
        # Check cache
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            age = (now - self._last_fetched.get(cache_key, now)).total_seconds()
            if age < self._cache_ttl_seconds:
                cached.cached = True
                logger.debug("Cache hit for %s (age: %.0fs)", cache_key, age)
                return cached
        
        # Fetch from Yahoo Finance with fallback
        return self._fetch_with_fallback(ticker_symbol)

    def get_timeseries(
        self, ticker_symbol: str, start: datetime, end: datetime
    ) -> List[FinancialMetrics]:
        """Not supported by live repository (no historical data storage).
        
        Returns empty list.
        """
        logger.warning("get_timeseries not supported by LiveMetricsRepository")
        return []

    def clear_cache(self, ticker_symbol: Optional[str] = None) -> None:
        """Clear cache for specific ticker or all tickers."""
        if ticker_symbol:
            key = ticker_symbol.upper()
            self._cache.pop(key, None)
            self._last_fetched.pop(key, None)
        else:
            self._cache.clear()
            self._last_fetched.clear()
