"""
Orchestration layer for stock, valuation, and news data.

Two responsibilities beyond calling the three bounded contexts. It assembles the
``ValuationRequest`` — the sector comes from the curated stock record, the peers
and the cost of capital from injected resolvers — and it holds those resolutions
to a time budget. The 500ms endpoint guarantee is enforced here rather than left
to each resolver, so one slow collaborator cannot consume the whole request: a
resolver that overruns is abandoned, the assessment is computed from whatever
arrived, and the response says which input went missing.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from typing import Optional, Dict, List
from src.stock_context.domain.ticker import Ticker
from src.stock_context.domain.exchange import Exchange
from src.stock_context.repository import StockRepository
from src.valuation_context.domain.peer_group import PeerGroup
from src.valuation_context.domain.valuation_request import StockProfile, ValuationRequest
from src.valuation_context.service import ValuationService
from src.news_context.repository import NewsRepository

# Wall-clock allowance for each injected resolver. Together they must leave room
# for the fetch and the assessment inside the 500ms the endpoint promises, so
# each gets a fraction rather than the whole.
PEER_RESOLUTION_TIMEOUT_SECONDS = 0.15
ENVIRONMENT_RESOLUTION_TIMEOUT_SECONDS = 0.10


class StockNotFoundError(Exception):
    """Raised when a stock is not found in the repository."""
    pass


class DegradedServiceError(Exception):
    """Raised when a service is degraded (e.g., external API failure)."""
    pass


def _num(value):
    """Coerce a Decimal (or numeric) to a JSON-serialisable float.

    Returns None for anything non-numeric so a malformed/placeholder quality
    object degrades the field instead of failing the whole response. An
    unavailable number is null here for the same reason it is None in the domain:
    zero is a value, and mistaking "unknown" for zero is how a model becomes
    confidently wrong.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    return None


def _text(value):
    """A domain value object's text, or None when there is nothing to report.

    Two conventions exist across the domain — ``value`` on the metrics
    aggregates, ``name`` on the classification objects — so both are read here
    rather than leaving each caller to know which kind it holds.
    """
    if value is None:
        return None
    if isinstance(value, str):
        return value or None
    for attribute in ("value", "name"):
        inner = getattr(value, attribute, None)
        if inner is None:
            continue
        text = str(inner).strip()
        return text or None
    return None


def _within_budget(call, timeout, pool, default):
    """Run ``call`` under a time limit, returning ``default`` if it overruns.

    The work is abandoned rather than cancelled, because these resolvers are
    network-bound and a thread already in flight cannot be interrupted safely.
    A late result is simply discarded — the point of the budget is that the
    response does not wait on it, and the caller learns from the warning that the
    input went missing.
    """
    if call is None:
        return default
    future = pool.submit(call)
    try:
        return future.result(timeout=timeout)
    except FutureTimeout:
        future.cancel()
        return default
    except Exception:  # noqa: BLE001 - a failed resolver is a missing input
        return default


@dataclass
class StockQueryResult:
    """Result of a stock query, containing stock, metrics, valuation, and news data."""
    stock: Dict
    metrics: Optional[Dict] = None
    valuation: Optional[Dict] = None
    news: Optional[List[Dict]] = None
    data_freshness: Optional[Dict] = None
    warnings: List[str] = field(default_factory=list)


class StockQueryService:
    """Orchestrates data retrieval from stock, valuation, and news contexts.

    Args:
        stock_repository: source of the curated stock record
        valuation_service: owns the metrics repository and the strategy
        news_repository: source of news articles
        peer_resolver: optional peer group resolver. A peer group is only
            resolved when one is injected, and its failure degrades to an empty
            group rather than failing the request.
        environment_provider: optional market environment provider; without one
            no discount rate exists and the DCF-dependent methods are skipped.
        resolution_timeout: per-resolver wall-clock allowance, in seconds.
    """

    def __init__(
        self,
        stock_repository: StockRepository,
        valuation_service: ValuationService,
        news_repository: NewsRepository,
        peer_resolver=None,
        environment_provider=None,
        resolution_timeout: float = PEER_RESOLUTION_TIMEOUT_SECONDS,
        environment_timeout: float = ENVIRONMENT_RESOLUTION_TIMEOUT_SECONDS,
    ):
        self.stock_repository = stock_repository
        self.valuation_service = valuation_service
        self.news_repository = news_repository
        self.peer_resolver = peer_resolver
        self.environment_provider = environment_provider
        self.resolution_timeout = resolution_timeout
        self.environment_timeout = environment_timeout

    def query(
        self,
        ticker: Ticker,
        exchange: Optional[Exchange] = None,
        include: Optional[List[str]] = None,
    ) -> StockQueryResult:
        """
        Retrieves stock, valuation, and news data for the given ticker.
        
        Args:
            ticker: Ticker symbol (e.g., "SBIN").
            exchange: Exchange to search (default: NSE).
            include: List of fields to include (stock,metrics,valuation,news).
            
        Returns:
            StockQueryResult: Unified response containing stock, metrics, valuation, and news.
            
        Raises:
            StockNotFoundError: If the stock is not found.
            DegradedServiceError: If a service is degraded (e.g., external API failure).
        """
        # Default include all fields
        if include is None:
            include = ["stock", "metrics", "valuation", "news"]
        
        # Normalize include fields to lowercase
        include = [f.lower() for f in include]
        
        # 1. Retrieve stock data
        stock = self.stock_repository.find_by_ticker(ticker, exchange=exchange)
        if not stock:
            raise StockNotFoundError(f"Stock {ticker} not found")

        # 2. Build result based on include filter
        result = StockQueryResult(stock={
            "ticker": stock.ticker.value,
            "company_name": stock.company_name,
            "sector": stock.sector,
            "market_cap": stock.market_cap,
            "exchange": stock.exchange.value,
            "industry": self._industry_of(stock),
        })
        
        warnings = []

        # 3. Retrieve valuation data if requested
        if "metrics" in include or "valuation" in include:
            try:
                metrics = self.valuation_service.get_metrics(ticker.value)
                request, resolved = self._build_request(stock, metrics)
                warnings.extend(resolved)
                # Report the industry the model actually compared against, not a
                # second lookup that could disagree with it.
                result.stock["industry"] = (
                    request.stock_profile.industry or result.stock["industry"]
                )
                valuation = self.valuation_service.assess_request(request)
                fm = valuation.metrics if valuation else None
            except Exception as exc:
                valuation = None
                fm = None
                fetch_error = exc
            else:
                fetch_error = None

            quality = self.valuation_service.get_latest_with_quality(ticker.value)

            if fm is not None:
                if "metrics" in include:
                    quote_price = getattr(quality, "price", None)
                    if quote_price is None:
                        quote_price = fm.additional.get("price")
                    quote_currency = getattr(quality, "currency", None)
                    if quote_currency is None:
                        quote_currency = fm.eps.currency
                    result.metrics = {
                        "pe_ratio": fm.pe_ratio.value,
                        "pb_ratio": fm.pb_ratio.value,
                        "price_to_cash_flow": (
                            fm.price_to_cash_flow.value
                            if fm.price_to_cash_flow is not None
                            else None
                        ),
                        "eps": fm.eps.value,
                        "debt": str(fm.debt.value),
                        "timestamp": fm.timestamp.value.isoformat() if fm.timestamp else None,
                        # Data quality information
                        "confidence": getattr(quality, "confidence", 1.0),
                        "missing_fields": getattr(quality, "missing_fields", []),
                        "source": getattr(quality, "source", "yahoo_finance"),
                        "price": _num(quote_price),
                        "currency": quote_currency,
                        "dividend_yield": fm.additional.get("dividendYield"),
                        "beta": fm.additional.get("beta"),
                        "return_on_equity": fm.additional.get("returnOnEquity"),
                        "profit_margin": fm.additional.get("profitMargins"),
                        "revenue_growth": fm.additional.get("revenueGrowth"),
                    }
                if "valuation" in include:
                    result.valuation = self._valuation_payload(valuation)
                metrics_age = None
                if quality is not None and getattr(quality, "metrics_age_minutes", None) is not None:
                    metrics_age = quality.metrics_age_minutes
                elif getattr(valuation, "metrics_age_minutes", None) is not None:
                    metrics_age = valuation.metrics_age_minutes
                if metrics_age is not None:
                    result.data_freshness = {
                        "metrics_age_minutes": metrics_age,
                        "cached": bool(getattr(quality, "cached", False)) if quality else False,
                    }
            else:
                # Degraded: the aggregate could not be built, but the live
                # adapter may still have surfaced fields/price — report them
                # honestly instead of silently dropping the data.
                has_quality = (
                    quality is not None
                    and getattr(quality, "missing_fields", []) not in ([], ["all"])
                )
                if has_quality:
                    missing = getattr(quality, "missing_fields", [])
                    partial = getattr(quality, "partial_metrics", None) or {}
                    if "metrics" in include:
                        # Report every ratio that Yahoo did return, even though
                        # the aggregate could not be assembled. Nulling the whole
                        # block would hide data we legitimately have.
                        result.metrics = {
                            "pe_ratio": _num(partial.get("pe_ratio")),
                            "pb_ratio": _num(partial.get("pb_ratio")),
                            "price_to_cash_flow": _num(
                                partial.get("price_to_cash_flow")
                            ),
                            "eps": _num(partial.get("eps")),
                            "debt": (
                                str(partial["debt"])
                                if partial.get("debt") is not None
                                else None
                            ),
                            "timestamp": None,
                            # Data quality information
                            "confidence": getattr(quality, "confidence", 0.0),
                            "missing_fields": missing,
                            "source": getattr(quality, "source", "yahoo_finance"),
                            "price": (
                                _num(getattr(quality, "price", None))
                                if _num(getattr(quality, "price", None)) is not None
                                else _num(partial.get("price"))
                            ),
                            "currency": getattr(quality, "currency", None),
                            "dividend_yield": _num(partial.get("dividend_yield")),
                            "beta": _num(partial.get("beta")),
                            "return_on_equity": _num(partial.get("return_on_equity")),
                            "profit_margin": _num(partial.get("profit_margin")),
                            "revenue_growth": _num(partial.get("revenue_growth")),
                        }
                    if "valuation" in include:
                        result.valuation = {
                            "score": None,
                            "reason": f"Metrics incomplete: missing {', '.join(missing)}",
                            "confidence": int(round(getattr(quality, "confidence", 0.0) * 100)),
                        }
                    warnings.append(
                        "Incomplete metrics for this ticker "
                        f"(missing: {', '.join(getattr(quality, 'missing_fields', []))})"
                    )
                    if getattr(quality, "metrics_age_minutes", None) is not None:
                        result.data_freshness = {
                            "metrics_age_minutes": quality.metrics_age_minutes,
                            "cached": bool(getattr(quality, "cached", False))
                            if quality
                            else False,
                        }
                else:
                    if "metrics" in include:
                        result.metrics = None
                    if fetch_error is not None:
                        warnings.append(f"Metrics unavailable: {fetch_error}")
                    else:
                        warnings.append("Financial metrics not available for this ticker")

        # 4. Retrieve news data if requested
        if "news" in include:
            try:
                news = self.news_repository.find_by_ticker(ticker, limit=5, days=7)
                result.news = [
                    {
                        "headline": article.headline,
                        "summary": article.summary,
                        "source": article.source,
                        "published_at": article.published_at.isoformat(),
                        "url": article.url,
                    }
                    for article in news
                ]
                if news and hasattr(news[0], 'age_minutes'):
                    if result.data_freshness is None:
                        result.data_freshness = {}
                    result.data_freshness["news_age_minutes"] = news[0].age_minutes
            except Exception as e:
                result.news = []
                warnings.append(f"News unavailable: {str(e)}")

        result.warnings = warnings
        return result

    def get_stock(
        self,
        ticker: str,
        exchange: Optional[str] = None,
        include: Optional[List[str]] = None,
    ) -> StockQueryResult:
        """Compatibility entry point for callers using the older API name."""
        exchange_value = Exchange(exchange.upper()) if exchange else Exchange.NSE
        return self.query(Ticker(ticker), exchange=exchange_value, include=include)

    # ------------------------------------------------------------------
    # Request assembly
    # ------------------------------------------------------------------

    def _industry_of(self, stock, metrics=None):
        """The industry this issuer is compared within.

        The curated record wins over the fetched snapshot where both exist: it
        is the one a human reviewed, and the snapshot's industry is inferred.
        The snapshot is the fallback because a metrics pull is where most of
        this data comes from — a stock record with no industry is the norm, not
        an exception.
        """
        for candidate in (getattr(stock, "industry", None), getattr(metrics, "industry", None)):
            text = _text(candidate)
            if text:
                return text
        return None

    def _build_request(self, stock, metrics):
        """Assemble the valuation request, holding resolution to the budget.

        Returns the request and any warnings the resolution produced, so a
        degraded input is visible in the response rather than only in the
        absence of a number.
        """
        warnings = []
        pool = ThreadPoolExecutor(max_workers=2)
        try:
            group = self._resolve_peers(stock, pool, warnings)
            environment = self._resolve_environment(pool, warnings)
            fundamentals = self._peer_fundamentals(group, pool, warnings)
        finally:
            # Not the context manager: its __exit__ waits for in-flight work,
            # which would re-introduce exactly the blocking the budget exists to
            # prevent. A late result is discarded instead.
            pool.shutdown(wait=False, cancel_futures=True)
        request = ValuationRequest(
            metrics=metrics,
            stock_profile=self._stock_profile(stock, metrics),
            peer_group=group,
            market_environment=environment,
            peer_fundamentals=fundamentals,
        )
        return request, warnings

    def _stock_profile(self, stock, metrics) -> StockProfile:
        """Who the subject is, in the terms the model compares on.

        Sector and industry from the curated stock record; market capitalisation
        from the metrics snapshot, falling back to the record. The cap is what
        the leverage and per-share figures are denominated in, so the most
        recent reading is the right one.

        A market cap that will not parse becomes ``None`` rather than an
        exception: one unreadable measurement should cost the field it belongs
        to, not the whole response.
        """
        market_cap = getattr(metrics, "market_cap", None)
        if _num(market_cap) is None:
            market_cap = getattr(stock, "market_cap", None)
        return StockProfile(
            ticker_symbol=stock.ticker.value,
            sector=_text(stock.sector),
            industry=self._industry_of(stock, metrics),
            market_cap=_num(market_cap),
        )

    def _resolve_peers(self, stock, pool, warnings):
        """The peer group within budget, or an empty group that says why.

        An empty group is returned rather than None so the difference between
        "nobody was configured to look" and "the lookup found nothing" is not
        lost on the way to the model. Both abstain, but only one of them is a
        fact about the catalog.
        """
        if self.peer_resolver is None:
            return None
        group = _within_budget(
            lambda: self.peer_resolver.resolve(
                _text(stock.sector),
                industry=self._industry_of(stock),
                subject_ticker=stock.ticker.value,
            ),
            self.resolution_timeout,
            pool,
            None,
        )
        if group is None:
            warnings.append(
                "Peer group unavailable within the latency budget; relative "
                "signals were skipped"
            )
            return PeerGroup(())
        return group

    def _peer_fundamentals(self, group, pool, warnings):
        """Peer fundamentals within the remaining budget, or none at all."""
        if self.peer_resolver is None or group is None or not group.tickers:
            return {}
        getter = getattr(self.peer_resolver, "peer_fundamentals", None)
        if getter is None:
            return {}
        fundamentals = _within_budget(
            lambda: getter(group), self.resolution_timeout, pool, None
        )
        if fundamentals is None:
            warnings.append(
                "Peer fundamentals unavailable within the latency budget; peer "
                "comparisons were skipped"
            )
            return {}
        return dict(fundamentals)

    def _resolve_environment(self, pool, warnings):
        """The market environment within budget, or None.

        Absent means no discount rate exists, so the DCF and the justified
        multiple are skipped and the reason says so. Inventing a rate here
        would be the one failure the whole model is built to avoid.
        """
        if self.environment_provider is None:
            return None
        environment = _within_budget(
            self.environment_provider.get,
            self.environment_timeout,
            pool,
            None,
        )
        if environment is None:
            warnings.append(
                "Market environment unavailable within the latency budget; "
                "discount-rate-dependent methods were skipped"
            )
        return environment

    # ------------------------------------------------------------------
    # Response mapping
    # ------------------------------------------------------------------

    def _valuation_payload(self, valuation) -> Dict:
        """Map the assessment onto the response, absent numbers as null."""
        dcf = valuation.dcf_assumptions
        return {
            "score": valuation.score.value if valuation.score else None,
            "reason": valuation.reason,
            "confidence": valuation.confidence,
            "intrinsic_value": _num(valuation.intrinsic_value),
            "intrinsic_low": _num(valuation.intrinsic_low),
            "intrinsic_high": _num(valuation.intrinsic_high),
            "upside_pct": _num(valuation.upside_pct),
            "composite_score": _num(valuation.composite_score),
            "contributions": [
                {
                    "name": c.name,
                    "raw_value": _num(c.raw_value),
                    "score": _num(c.score),
                    "base_weight": _num(c.base_weight),
                    "available": c.available,
                    "effective_weight": _num(c.effective_weight),
                    "weighted_contribution": _num(c.weighted_contribution),
                    "reason": c.reason or None,
                }
                for c in valuation.contributions
            ],
            "method_weights": {
                name: _num(weight) for name, weight in valuation.method_weights.items()
            },
            "peer_percentiles": {
                name: {
                    "percentile": _num(p.percentile),
                    "sample_size": p.sample_size,
                }
                for name, p in valuation.peer_percentiles.items()
            },
            "data_coverage": _num(valuation.data_coverage),
            "dcf_assumptions": (
                {
                    "discount_rate": _num(dcf.discount_rate),
                    "high_growth_rate": _num(dcf.high_growth_rate),
                    "terminal_growth_rate": _num(dcf.terminal_growth_rate),
                    "projection_horizon": dcf.projection_horizon,
                    "reason": dcf.reason or None,
                }
                if dcf is not None
                else None
            ),
            "undervalued_band": _num(valuation.undervalued_band),
            "overvalued_band": _num(valuation.overvalued_band),
            "score_basis": valuation.score_basis,
            "peer_sample_size": valuation.peer_sample_size,
        }