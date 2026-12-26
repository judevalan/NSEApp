"""Shared Yahoo Finance REST client (anti-corruption layer).

Provides live NSE/global data via a managed Yahoo Finance session:

- Cookie + crumb handshake (``fc.yahoo.com`` cookie, then ``/v1/test/getcrumb``)
- ``quoteSummary`` module fetch for full financial metrics
- ``v8/finance/chart`` fallback for real-time price when quoteSummary is rejected
- Exponential backoff retry, thread-safe TTL result cache

This module does NOT depend on the third-party ``yfinance`` library and does NOT
import from ``src.api`` (keeps the layering clean for infra adapters).

Reference: openspec/specs/yahoo-finance-acl (rewrite-realtime-data-pipeline deltas)
"""

import copy
import logging
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Callable, Dict, List, Optional, Tuple

from src.valuation_context.domain.financial_metrics import (
    FinancialMetrics,
    MetricTimestamp,
)
from src.valuation_context.domain.metrics import (
    EPS,
    Beta,
    BookValuePerShare,
    Debt,
    DividendYield,
    FreeCashFlow,
    GrowthRate,
    Industry,
    MarketCap,
    PBRatio,
    PERatio,
    PriceToCashFlow,
    ProfitMargin,
    ReturnOnEquity,
    Sector,
    ShareCount,
    SharePrice,
)

logger = logging.getLogger(__name__)

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NSEApp/1.0"

COOKIE_URL = "https://fc.yahoo.com"
CRUMB_URL = "https://query1.finance.yahoo.com/v1/test/getcrumb"
QUOTE_SUMMARY_URL = (
    "https://query2.finance.yahoo.com/v10/finance/quoteSummary/"
    "{ticker}?modules={modules}&crumb={crumb}"
)
CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/"
    "{ticker}?interval=1d&range=1d"
)

INDEX_CHART_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/"
    "{ticker}?interval=1d&range=1mo"
)

DEFAULT_MODULES = (
    "summaryDetail,financialData,defaultKeyStatistics,price,assetProfile,"
    "earningsTrend"
)

HEALTH_TICKER = "SBIN.NS"

# Fields that make up the data-quality score, weighted by how much the
# valuation model leans on them. Kept explicit so a widening of the metrics
# contract is a deliberate edit rather than a silent denominator change.
CONFIDENCE_FIELDS = (
    "trailing_pe",
    "price_to_book",
    "price_to_free_cash_flow",
    "trailing_eps",
    "total_debt",
    "market_cap",
    "free_cash_flow",
    "return_on_equity",
)

# Forward-estimate periods in ``earningsTrend``, most preferred first. Yahoo
# labels them relative to the current fiscal year ("0q", "+1q", "+1y").
FORWARD_EPS_PERIODS = ("+1y", "0y", "+1q", "0q")

# Aggregate field -> Yahoo field name, for the headline ``missing_fields`` list
# the API surfaces to users. Every absent field is described on the aggregate's
# own reason table; this is the short list of the ones a reader cares about.
MISSING_REPORT = {
    "pe_ratio": "trailingPE",
    "pb_ratio": "priceToBook",
    "price_to_cash_flow": "priceToFreeCashflow",
    "eps": "trailingEps",
    "debt": "totalDebt",
    "forward_eps": "forwardEps",
    "price": "regularMarketPrice",
    "market_cap": "marketCap",
}


@dataclass
class RawValues:
    """Normalised raw values extracted from Yahoo responses."""

    price: Optional[Decimal] = None
    currency: str = "INR"
    company_name: Optional[str] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    market_cap: Optional[Decimal] = None
    regular_market_time: Optional[int] = None
    trailing_pe: Optional[Decimal] = None
    price_to_book: Optional[Decimal] = None
    price_to_free_cash_flow: Optional[Decimal] = None
    trailing_eps: Optional[Decimal] = None
    forward_eps: Optional[Decimal] = None
    total_debt: Optional[Decimal] = None
    free_cash_flow: Optional[Decimal] = None
    shares_outstanding: Optional[Decimal] = None
    book_value_per_share: Optional[Decimal] = None
    dividend_yield: Optional[Decimal] = None
    beta: Optional[Decimal] = None
    return_on_equity: Optional[Decimal] = None
    profit_margins: Optional[Decimal] = None
    revenue_growth: Optional[Decimal] = None
    earnings_growth: Optional[Decimal] = None

    def available_fields(self) -> List[str]:
        fields = [
            "trailing_pe",
            "price_to_book",
            "trailing_eps",
            "total_debt",
        ]
        return [name for name in fields if getattr(self, name) is not None]


@dataclass
class QuoteResult:
    """Result of a metrics fetch with data-quality metadata.

    ``metrics`` is the fully-populated domain aggregate when every required
    field is available; otherwise ``None`` and the extracted ``values`` remain
    accessible for partial/price-only degradation.
    """

    metrics: Optional[object]
    confidence: float
    missing_fields: List[str]
    source: str
    price: Optional[Decimal] = None
    currency: str = "INR"
    company_name: Optional[str] = None
    market_cap: Optional[Decimal] = None
    values: RawValues = field(default_factory=RawValues)
    cached: bool = False


@dataclass
class StockInfo:
    """Stock metadata used by the stock information context."""

    company_name: str
    sector: str
    market_cap: Decimal
    price: Optional[Decimal] = None
    currency: str = "INR"


class _CachedResult:
    __slots__ = ("expires_at", "result")

    def __init__(self, expires_at: float, result: QuoteResult):
        self.expires_at = expires_at
        self.result = result


class YahooFinanceClient:
    """REST client for Yahoo Finance with session, cache, and fallback.

    Args:
        get_session: optional factory returning a ``requests.Session``
        ttl_seconds: result cache TTL (default 300s)
        max_attempts: max total attempts for a single endpoint (default 3)
    """

    def __init__(
        self,
        get_session: Optional[Callable[[], "object"]] = None,
        ttl_seconds: int = 300,
        max_attempts: int = 3,
    ) -> None:
        self._get_session = get_session or _new_session
        self._session: Optional[object] = None
        self._crumb: Optional[str] = None
        self._ttl_seconds = ttl_seconds
        self._max_attempts = max_attempts
        self._lock = threading.RLock()
        self._cache: Dict[str, _CachedResult] = {}

    # ------------------------------------------------------------------ public

    def fetch_quote(self, ticker_symbol: str) -> QuoteResult:
        """Fetch metrics/quote for ``ticker_symbol`` with caching and fallback.

        Tries ``quoteSummary`` first; on failure falls back to the chart
        endpoint for at least a real-time price. Never raises: returns a
        degraded ``QuoteResult`` with ``confidence == 0`` on total failure.
        """
        key = ticker_symbol.strip().upper()
        cached = self._cache_get(key)
        if cached is not None:
            return cached

        with self._lock:
            # Double-check under lock to keep the cache single-flight per key.
            cached = self._cache_get(key)
            if cached is not None:
                return cached

            result = self._fetch_uncached(key)
            self._cache_set(key, result)
            return result

    def fetch_stock_info(self, ticker_symbol: str) -> Optional[StockInfo]:
        """Fetch company metadata for the stock information context."""
        quote = self.fetch_quote(ticker_symbol)
        if quote.source == "none" and quote.values.price is None:
            return None
        values = quote.values
        name = values.company_name or quote.company_name or ticker_symbol
        sector = values.sector or "Unknown"
        market_cap = (
            values.market_cap or quote.market_cap or Decimal("0")
        )
        return StockInfo(
            company_name=name,
            sector=sector,
            market_cap=market_cap,
            price=values.price or quote.price,
            currency=values.currency or quote.currency,
        )

    def fetch_index_quote(self, symbol: str) -> Optional[QuoteResult]:
        """Fetch an index quote (e.g. NIFTY 50, NIFTY BANK).

        Reads the chart endpoint for metadata only (sector/industry not available).
        Never raises: returns a degraded QuoteResult or None on total failure.
        """
        key = symbol.strip().upper()
        cached = self._cache_get(key)
        if cached is not None:
            return cached

        with self._lock:
            cached = self._cache_get(key)
            if cached is not None:
                return cached

            result = self._fetch_uncached_index(key)
            self._cache_set(key, result)
            return result

    def _fetch_uncached_index(self, key: str) -> Optional[QuoteResult]:
        payload = self._get_json(INDEX_CHART_URL.format(ticker=key))
        if payload is None:
            return None
        try:
            result_data = payload["chart"]["result"][0]
        except (KeyError, IndexError, TypeError):
            return None
        values = _extract_chart_values(result_data.get("meta", {}) or {})
        if values.price is None and values.company_name is None:
            return None
        quote = self._build_from_chart(key, result_data)
        quote.values = values
        return quote

    def check_health(self, timeout: float = 3.0) -> bool:
        """Return True when the chart endpoint answers for a known ticker."""
        import requests

        try:
            resp = requests.get(
                CHART_URL.format(ticker=HEALTH_TICKER),
                headers={"User-Agent": USER_AGENT},
                timeout=timeout,
            )
            return resp.status_code == 200
        except Exception:  # pragma: no cover - network dependent
            logger.debug("Yahoo Finance health check failed", exc_info=True)
            return False

    def clear_cache(self, ticker_symbol: Optional[str] = None) -> None:
        """Clear cached results for a ticker (or all tickers)."""
        with self._lock:
            if ticker_symbol is None:
                self._cache.clear()
                return
            self._cache.pop(ticker_symbol.strip().upper(), None)

    # ---------------------------------------------------------------- internal

    def _new_session(self) -> object:
        if self._session is None:
            self._session = self._get_session()
        return self._session

    def _cache_get(self, key: str) -> Optional[QuoteResult]:
        entry = self._cache.get(key)
        if entry is None:
            return None
        if time.monotonic() > entry.expires_at:
            self._cache.pop(key, None)
            return None
        cached = copy.copy(entry.result)
        cached.cached = True
        return cached

    def _cache_set(self, key: str, result: QuoteResult) -> None:
        self._cache[key] = _CachedResult(
            time.monotonic() + self._ttl_seconds, result
        )

    def _fetch_uncached(self, key: str) -> QuoteResult:
        # quoteSummary primary (must be eventually-consistent with crumb session)
        quote = self._get_quote_summary(key)
        if quote is not None:
            return self._build_from_quote(key, quote)
        # chart fallback: real-time price + partial metadata
        chart = self._get_chart(key)
        if chart is not None:
            return self._build_from_chart(key, chart)
        return QuoteResult(
            metrics=None,
            confidence=0.0,
            missing_fields=["all"],
            source="none",
        )

    def _ensure_credentials(self) -> bool:
        """Ensure the session has a crumb. Returns False when unobtainable."""
        if self._crumb is not None:
            return True
        session = self._new_session()
        try:
            # The cookie set by fc.yahoo.com is required for crumb+quoteSummary.
            session.get(COOKIE_URL, timeout=10)
            resp = session.get(CRUMB_URL, timeout=10)
            if resp.status_code != 200 or not resp.text.strip():
                logger.warning("Could not obtain crumb (status=%s)", resp.status_code)
                return False
            self._crumb = resp.text.strip()
            return True
        except Exception as exc:  # noqa: BLE001 - transport errors are expected
            logger.debug("Crumb handshake failed: %s", exc)
            return False

    def _get_json(self, url: str) -> Optional[dict]:
        """GET ``url`` with exponential backoff; returns parsed JSON or None."""
        session = self._new_session()
        last_exc: Optional[Exception] = None
        for attempt in range(1, self._max_attempts + 1):
            try:
                resp = session.get(url, timeout=10)
                if resp.status_code == 200:
                    return resp.json()
                if resp.status_code in (401, 403, 429, 500, 502, 503):
                    last_exc = RuntimeError(f"HTTP {resp.status_code}")
                else:
                    return None
            except Exception as exc:  # noqa: BLE001 - network layer
                last_exc = exc
            if attempt < self._max_attempts:
                time.sleep(2 ** (attempt - 1))
        if last_exc is not None:
            logger.debug("Request failed for %s: %s", url, last_exc)
        return None

    def _get_quote_summary(self, key: str) -> Optional[dict]:
        if not self._ensure_credentials():
            return None
        url = QUOTE_SUMMARY_URL.format(
            ticker=key, modules=DEFAULT_MODULES, crumb=self._crumb
        )
        payload = self._get_json(url)
        if payload is None:
            return None
        try:
            return payload["quoteSummary"]["result"][0]
        except (KeyError, IndexError, TypeError):
            return None

    def _get_chart(self, key: str) -> Optional[dict]:
        payload = self._get_json(CHART_URL.format(ticker=key))
        if payload is None:
            return None
        try:
            return payload["chart"]["result"][0]
        except (KeyError, IndexError, TypeError):
            return None

    def _build_from_quote(self, key: str, quote: dict) -> QuoteResult:
        values = _extract_quote_values(quote)
        metrics, missing = _build_metrics(key, values)
        confidence = _confidence(values, missing)
        sector = values.sector
        return QuoteResult(
            metrics=metrics,
            confidence=confidence,
            missing_fields=missing,
            source="yahoo_finance",
            price=values.price,
            currency=values.currency,
            company_name=values.company_name,
            market_cap=values.market_cap,
            values=values,
        )

    def _build_from_chart(self, key: str, chart: dict) -> QuoteResult:
        values = _extract_chart_values(chart)
        metrics, missing = _build_metrics(key, values)
        confidence = max(_confidence(values, missing), 0.2)
        return QuoteResult(
            metrics=metrics,
            confidence=confidence,
            missing_fields=missing,
            source="yahoo_chart",
            price=values.price,
            currency=values.currency,
            company_name=values.company_name,
            market_cap=values.market_cap,
            values=values,
        )


def _new_session() -> object:
    import requests

    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    return session


def _raw(info: dict, key: str) -> Optional[object]:
    """Return the ``raw`` value of a Yahoo ``{"raw": ...}`` field."""
    value = info.get(key)
    if isinstance(value, dict) and "raw" in value:
        return value["raw"]
    return value


def _to_decimal(value: object) -> Optional[Decimal]:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _first(*values: object) -> Optional[object]:
    """First argument that is not ``None``.

    Yahoo publishes the same field in more than one module, so extraction falls
    back across them. ``or`` cannot be used: a legitimate ``0`` — a loss-making
    issuer's P/E, for instance — is falsy and would be silently dropped.
    """
    for value in values:
        if value is not None:
            return value
    return None


def _extract_quote_values(quote: dict) -> RawValues:
    summary = quote.get("summaryDetail", {}) or {}
    financial = quote.get("financialData", {}) or {}
    stats = quote.get("defaultKeyStatistics", {}) or {}
    price = quote.get("price", {}) or {}
    profile = quote.get("assetProfile", {}) or {}

    values = RawValues()
    values.price = _to_decimal(_raw(price, "regularMarketPrice"))
    values.currency = str(
        _first(_raw(price, "currency"), _raw(summary, "currency"), "INR")
    ).upper()
    values.company_name = _first(
        _raw(price, "longName"),
        _raw(price, "shortName"),
        _raw(summary, "longName"),
    )
    if isinstance(values.company_name, str) and not values.company_name.strip():
        values.company_name = None
    values.sector = _raw(profile, "sector")
    if isinstance(values.sector, str) and not values.sector.strip():
        values.sector = None
    values.industry = _raw(profile, "industry")
    if isinstance(values.industry, str) and not values.industry.strip():
        values.industry = None
    values.market_cap = _to_decimal(_raw(price, "marketCap"))
    values.regular_market_time = _raw(price, "regularMarketTime")

    values.trailing_pe = _to_decimal(
        _first(_raw(summary, "trailingPE"), _raw(stats, "trailingPE"))
    )
    values.price_to_book = _to_decimal(_raw(stats, "priceToBook"))
    values.price_to_free_cash_flow = _to_decimal(
        _first(
            _raw(stats, "priceToFreeCashflow"),
            _raw(summary, "priceToFreeCashflow"),
        )
    )
    values.trailing_eps = _to_decimal(_raw(stats, "trailingEps"))
    values.forward_eps = _extract_forward_eps(quote.get("earningsTrend"))
    values.total_debt = _to_decimal(
        _first(_raw(financial, "totalDebt"), _raw(summary, "totalDebt"))
    )
    values.free_cash_flow = _to_decimal(_raw(financial, "freeCashflow"))
    values.shares_outstanding = _to_decimal(_raw(stats, "sharesOutstanding"))
    # Yahoo's ``bookValue`` in defaultKeyStatistics is book value per share.
    values.book_value_per_share = _to_decimal(_raw(stats, "bookValue"))

    values.dividend_yield = _to_decimal(_raw(summary, "dividendYield"))
    values.beta = _to_decimal(_raw(summary, "beta"))
    values.return_on_equity = _to_decimal(_raw(financial, "returnOnEquity"))
    values.profit_margins = _to_decimal(_raw(financial, "profitMargins"))
    values.revenue_growth = _to_decimal(_raw(financial, "revenueGrowth"))
    values.earnings_growth = _to_decimal(_raw(financial, "earningsGrowth"))
    return values


def _extract_forward_eps(earnings_trend: object) -> Optional[Decimal]:
    """Consensus forward EPS from the ``earningsTrend`` module.

    Prefers the full forward year (``+1y``) and falls back to the nearest
    forward quarter. Returns ``None`` when Yahoo publishes no estimate â€” the
    caller reports that as unavailable rather than substituting trailing
    earnings, so the peer-implied value is never computed on a stale multiple.
    """
    if not isinstance(earnings_trend, dict):
        return None
    trend = earnings_trend.get("trend")
    if not isinstance(trend, list):
        return None

    by_period: Dict[str, Decimal] = {}
    for entry in trend:
        if not isinstance(entry, dict):
            continue
        period = entry.get("period")
        estimate = _to_decimal(_raw(entry.get("epsTrend") or {}, "avg"))
        if isinstance(period, str) and estimate is not None:
            by_period.setdefault(period, estimate)

    for period in FORWARD_EPS_PERIODS:
        if by_period.get(period) is not None:
            return by_period[period]
    return None


def _extract_chart_values(chart: dict) -> RawValues:
    meta = chart.get("meta", {}) or {}
    values = RawValues()
    values.price = _to_decimal(meta.get("regularMarketPrice"))
    values.currency = str(meta.get("currency", "INR")).upper()
    values.company_name = meta.get("shortName") or meta.get("symbol")
    if isinstance(values.company_name, str) and not values.company_name.strip():
        values.company_name = None
    values.market_cap = _to_decimal(meta.get("marketCap"))
    values.regular_market_time = meta.get("regularMarketTime")
    # The chart endpoint publishes no sector, industry or fundamentals, so
    # those stay absent rather than defaulted (task 1.7 / 1.9).
    return values


def _build_metrics(
    ticker_symbol: str, values: RawValues
) -> Tuple[Optional[object], List[str]]:
    """Build the domain metrics aggregate; returns ``(metrics, missing_fields)``.

    The aggregate is built from whatever Yahoo actually published. Only a
    missing trailing EPS is fatal, because without it there is no issuer to
    assess at all. Every other gap becomes an absent field carrying a reason on
    the aggregate, so the strategy renormalises weights over what is available
    instead of discarding a company whose P/E, P/B or P/CF is missing.

    Nothing is substituted: a missing ``totalDebt`` stays absent rather than
    becoming ``Debt(0)``, and a missing forward estimate stays absent rather
    than becoming trailing EPS.

    ``missing_fields`` is the short user-facing list of headline gaps (see
    :data:`MISSING_REPORT`); the full reason table lives on the aggregate.
    """
    unavailable: Dict[str, str] = {}

    def _absent(field: str, why: str) -> None:
        unavailable[field] = why

    def _numeric(ctor, raw_value, field, why, currency=None):
        value = _to_decimal(raw_value)
        if value is None:
            _absent(field, why)
            return None
        try:
            return ctor(value, currency) if currency else ctor(value)
        except (ValueError, TypeError) as exc:
            _absent(field, f"{why} ({exc})")
            return None

    def _label(ctor, raw_value, field, why):
        if not isinstance(raw_value, str) or not raw_value.strip():
            _absent(field, why)
            return None
        try:
            return ctor(raw_value)
        except (ValueError, TypeError) as exc:
            _absent(field, f"{why} ({exc})")
            return None

    # A non-positive multiple is *unavailable*, not invalid: a loss-making
    # issuer still gets an aggregate and an assessment (decision D9).
    pe = None
    pe_value = _to_decimal(values.trailing_pe)
    if pe_value is None:
        _absent("pe_ratio", "Yahoo published no trailing P/E")
    elif pe_value <= 0:
        _, reason = PERatio.unavailable()
        _absent("pe_ratio", reason)
    else:
        try:
            pe = PERatio(pe_value)
        except (ValueError, TypeError) as exc:
            _absent("pe_ratio", f"P/E rejected as implausible ({exc})")

    pb = _numeric(
        PBRatio, values.price_to_book, "pb_ratio", "Yahoo published no price-to-book"
    )

    pcf_field = values.price_to_free_cash_flow
    if (
        pcf_field is None
        and values.price is not None
        and values.free_cash_flow is not None
        and values.shares_outstanding is not None
        and values.shares_outstanding > 0
        and values.free_cash_flow > 0
    ):
        fcf_per_share = values.free_cash_flow / values.shares_outstanding
        if fcf_per_share > 0:
            pcf_field = values.price / fcf_per_share
    pcf = None
    candidate = _to_decimal(pcf_field)
    if candidate is not None and candidate > 0:
        try:
            pcf = PriceToCashFlow(candidate)
        except (ValueError, TypeError):
            pcf = None
    if pcf is None:
        _absent(
            "price_to_cash_flow", "Yahoo published no usable cash-flow price"
        )

    eps = _numeric(
        EPS,
        values.trailing_eps,
        "eps",
        "Yahoo published no trailing EPS",
        currency=values.currency,
    )
    forward_eps = _numeric(
        EPS,
        values.forward_eps,
        "forward_eps",
        "earningsTrend published no forward EPS estimate",
        currency=values.currency,
    )
    debt = _numeric(
        Debt,
        values.total_debt,
        "debt",
        "Yahoo published no total debt; not assumed to be debt-free",
        currency=values.currency,
    )

    if eps is None:
        return None, _missing_fields(unavailable)

    as_of = (
        datetime.fromtimestamp(values.regular_market_time, timezone.utc)
        if values.regular_market_time
        else None
    )
    metrics = FinancialMetrics(
        ticker_symbol=ticker_symbol,
        eps=eps,
        debt=debt,
        pe_ratio=pe,
        pb_ratio=pb,
        price_to_cash_flow=pcf,
        market_cap=_numeric(
            MarketCap,
            values.market_cap,
            "market_cap",
            "Yahoo published no market capitalisation",
        ),
        sector=_label(Sector, values.sector, "sector", "Yahoo published no sector"),
        industry=_label(
            Industry, values.industry, "industry", "Yahoo published no industry"
        ),
        price=_numeric(
            SharePrice,
            values.price,
            "price",
            "Yahoo published no market price",
        ),
        shares_outstanding=_numeric(
            ShareCount,
            values.shares_outstanding,
            "shares_outstanding",
            "Yahoo published no share count",
        ),
        free_cash_flow=_numeric(
            FreeCashFlow,
            values.free_cash_flow,
            "free_cash_flow",
            "Yahoo published no free cash flow",
        ),
        book_value_per_share=_numeric(
            BookValuePerShare,
            values.book_value_per_share,
            "book_value_per_share",
            "Yahoo published no book value per share",
        ),
        dividend_yield=_numeric(
            DividendYield,
            values.dividend_yield,
            "dividend_yield",
            "Yahoo published no dividend yield",
        ),
        beta=_numeric(Beta, values.beta, "beta", "Yahoo published no beta"),
        return_on_equity=_numeric(
            ReturnOnEquity,
            values.return_on_equity,
            "return_on_equity",
            "Yahoo published no return on equity",
        ),
        profit_margin=_numeric(
            ProfitMargin,
            values.profit_margins,
            "profit_margin",
            "Yahoo published no profit margin",
        ),
        revenue_growth=_numeric(
            GrowthRate,
            values.revenue_growth,
            "revenue_growth",
            "Yahoo published no revenue growth",
        ),
        earnings_growth=_numeric(
            GrowthRate,
            values.earnings_growth,
            "earnings_growth",
            "Yahoo published no earnings growth",
        ),
        forward_eps=forward_eps,
        timestamp=MetricTimestamp(as_of),
        unavailable=unavailable,
    )
    return metrics, _missing_fields(unavailable)


def _missing_fields(unavailable: Dict[str, str]) -> List[str]:
    """Headline gaps, in :data:`MISSING_REPORT` order, for the API response."""
    return [
        yahoo_name
        for field, yahoo_name in MISSING_REPORT.items()
        if field in unavailable
    ]


def _confidence(values: RawValues, missing: List[str]) -> float:
    """Confidence in ``[0, 1]`` over the widened field set.

    Scores how many of the :data:`CONFIDENCE_FIELDS` Yahoo actually published,
    including the derived P/CF the caller can compute from free cash flow and
    the share count. Gaps are also reported in ``missing`` by the caller.
    """

    def _has(name: str) -> bool:
        if name == "price_to_free_cash_flow":
            if values.price_to_free_cash_flow is not None:
                return True
            return (
                values.free_cash_flow is not None
                and values.free_cash_flow > 0
                and values.shares_outstanding is not None
                and values.shares_outstanding > 0
                and values.price is not None
            )
        return getattr(values, name) is not None

    present = sum(1 for name in CONFIDENCE_FIELDS if _has(name))
    return round(present / len(CONFIDENCE_FIELDS), 2)