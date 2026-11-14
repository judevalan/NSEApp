"""
Dependency injection for FastAPI — Real-time data retrieval mode (Phase 1+)

Uses live Yahoo Finance adapters for real-time stock and metrics data.
All data is fetched on-demand; no static demo data.

NSEAPP_MODE selects the backend ("live" by default, "demo" for static data).
Singletons are cached per mode: changing NSEAPP_MODE at runtime re-resolves
the backend on the next request.

Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/api-dependency-injection/spec.md
"""
import os
from fastapi import Depends

from src.stock_context.repository import StockRepository
from src.valuation_context.repository import MetricsRepository
from src.valuation_context.domain.composite import FundamentalValuationStrategy
from src.valuation_context.domain.valuation_strategy import ValuationStrategy
from src.valuation_context.infrastructure.market_environment_provider import (
    MarketEnvironmentProvider,
)
from src.valuation_context.infrastructure.peer_group_resolver import PeerGroupResolver
from src.valuation_context.infrastructure.sector_profile_registry import (
    SectorProfileRegistry,
)
from src.valuation_context.service import ValuationService
from src.news_context.repository import NewsRepository
from src.news_context.infrastructure.fake_repository import FakeNewsRepository
from src.api.stock_query_service import StockQueryService

APP_DEFAULT_MODE = "live"

# Per-mode singleton cache. Keyed by resolved mode so that switching
# NSEAPP_MODE at runtime re-creates the wiring for the active mode.
_CACHE = {
    "mode": None,
    "stock_repo": None,
    "metrics_repo": None,
    "valuation_service": None,
    "profile_registry": None,
    "peer_resolver": None,
    "environment_provider": None,
    "valuation_strategy": None,
}


def _active_mode() -> str:
    """Resolve NSEAPP_MODE (default: live) and reset cached singletons on change."""
    mode = os.getenv("NSEAPP_MODE", APP_DEFAULT_MODE).lower()
    if _CACHE["mode"] != mode:
        _CACHE["mode"] = mode
        _CACHE["stock_repo"] = None
        _CACHE["metrics_repo"] = None
        _CACHE["valuation_service"] = None
    return mode


def get_stock_repository() -> StockRepository:
    """Factory for StockRepository — uses live Yahoo Finance data.
    
    Environment Variables:
    - NSEAPP_MODE: "live" (default) or "demo"
      - "demo": Uses FakeStockRepository (static demo data)
      - "live": Uses LiveStockRepository (Yahoo Finance, real-time)
    
    Returns:
        StockRepository instance
    """
    global _CACHE
    if _CACHE["stock_repo"] is not None:
        return _CACHE["stock_repo"]
    
    mode = _active_mode()
    
    if mode == "demo":
        # Demo mode: return pre-seeded fake repository
        from src.stock_context.infrastructure.fake_repository import FakeStockRepository
        from src.stock_context.domain import Exchange, Stock, Ticker
        
        _stock_repo = FakeStockRepository()
        # Seed stock data
        _stock_repo.save(Stock(Ticker("SBIN"), Exchange.NSE, "State Bank of India", "Finance", 4500000000000))
        _stock_repo.save(Stock(Ticker("TCS"), Exchange.NSE, "Tata Consultancy Services", "Technology", 15000000000000))
        _stock_repo.save(Stock(Ticker("INFY"), Exchange.NSE, "Infosys", "Technology", 6000000000000))
        _stock_repo.save(Stock(Ticker("RELIANCE"), Exchange.NSE, "Reliance Industries", "Energy", 17000000000000))
        _stock_repo.save(Stock(Ticker("HDFCBANK"), Exchange.NSE, "HDFC Bank", "Finance", 12000000000000))
        _stock_repo.save(Stock(Ticker("WIPRO"), Exchange.NSE, "Wipro", "Technology", 2800000000000))
        _stock_repo.save(Stock(Ticker("BAJFINANCE"), Exchange.NSE, "Bajaj Finance", "Finance", 4500000000000))
        _stock_repo.save(Stock(Ticker("MARUTI"), Exchange.NSE, "Maruti Suzuki", "Automobile", 3500000000000))
        _CACHE["stock_repo"] = _stock_repo
    else:
        # Live mode: fetch real data from Yahoo Finance on-demand
        from src.stock_context.infrastructure.live_repository import LiveStockRepository
        _CACHE["stock_repo"] = LiveStockRepository()
    
    return _CACHE["stock_repo"]


def get_metrics_repository() -> MetricsRepository:
    """Factory for MetricsRepository — uses live Yahoo Finance data.
    
    Environment Variables:
    - NSEAPP_MODE: "live" (default) or "demo"
      - "demo": Uses InMemoryMetricsRepository (static demo data)
      - "live": Uses LiveMetricsRepository (Yahoo Finance, real-time)
    
    Returns:
        MetricsRepository instance
    """
    if _CACHE["metrics_repo"] is not None:
        return _CACHE["metrics_repo"]
    
    mode = _active_mode()
    
    if mode == "demo":
        # Demo mode: return in-memory repository with seeded metrics
        from decimal import Decimal
        from datetime import datetime, timezone
        from src.valuation_context.repository import InMemoryMetricsRepository
        from src.valuation_context.domain.metrics import PERatio, PBRatio, PriceToCashFlow, EPS, Debt
        from src.valuation_context.domain.financial_metrics import FinancialMetrics, MetricTimestamp
        
        _metrics_repo = InMemoryMetricsRepository()
        
        # Seed demo metrics
        _metrics_repo.save(FinancialMetrics(
            ticker_symbol="SBIN",
            pe_ratio=PERatio(Decimal("12.0")),
            pb_ratio=PBRatio(Decimal("0.8")),
            price_to_cash_flow=PriceToCashFlow(Decimal("6.0")),
            eps=EPS(Decimal("50.0"), "INR"),
            debt=Debt(Decimal("100000000.0"), "INR"),
            timestamp=MetricTimestamp(datetime.now(timezone.utc))
        ))
        _metrics_repo.save(FinancialMetrics(
            ticker_symbol="TCS",
            pe_ratio=PERatio(Decimal("25.0")),
            pb_ratio=PBRatio(Decimal("1.3")),
            price_to_cash_flow=PriceToCashFlow(Decimal("18.0")),
            eps=EPS(Decimal("80.0"), "INR"),
            debt=Debt(Decimal("200000000.0"), "INR"),
            timestamp=MetricTimestamp(datetime.now(timezone.utc))
        ))
        _metrics_repo.save(FinancialMetrics(
            ticker_symbol="INFY",
            pe_ratio=PERatio(Decimal("10.0")),
            pb_ratio=PBRatio(Decimal("0.5")),
            price_to_cash_flow=PriceToCashFlow(Decimal("5.0")),
            eps=EPS(Decimal("20.0"), "INR"),
            debt=Debt(Decimal("0.0"), "INR"),
            timestamp=MetricTimestamp(datetime.now(timezone.utc))
        ))
        _metrics_repo.save(FinancialMetrics(
            ticker_symbol="RELIANCE",
            pe_ratio=PERatio(Decimal("40.0")),
            pb_ratio=PBRatio(Decimal("3.5")),
            price_to_cash_flow=PriceToCashFlow(Decimal("20.0")),
            eps=EPS(Decimal("30.0"), "INR"),
            debt=Debt(Decimal("20000000000.0"), "INR"),
            timestamp=MetricTimestamp(datetime.now(timezone.utc))
        ))
        _CACHE["metrics_repo"] = _metrics_repo
    else:
        # Live mode: fetch real metrics from Yahoo Finance on-demand
        from src.valuation_context.infrastructure.live_metrics_repository import LiveMetricsRepository
        _CACHE["metrics_repo"] = LiveMetricsRepository()
    
    return _CACHE["metrics_repo"]


def get_profile_registry() -> SectorProfileRegistry:
    """Factory for SectorProfileRegistry — the sector behaviour the model follows.

    Imported from ``src.valuation_context.infrastructure`` and nowhere else: the
    profiles are configuration, and the API layer supplies them rather than
    holding any valuation logic of its own.

    Singleton so the profile set is parsed once and shared.
    """
    if _CACHE["profile_registry"] is None:
        _CACHE["profile_registry"] = SectorProfileRegistry()
    return _CACHE["profile_registry"]


def get_valuation_strategy(
    profile_registry: SectorProfileRegistry = Depends(get_profile_registry),
) -> ValuationStrategy:
    """Factory for the one production strategy.

    Injected rather than constructed inside the service so the strategy remains a
    pure function of a request plus a profile, and so a test can substitute
    either half independently.
    """
    if _CACHE["valuation_strategy"] is None:
        _CACHE["valuation_strategy"] = FundamentalValuationStrategy(profile_registry)
    return _CACHE["valuation_strategy"]


def get_peer_group_resolver(
    profile_registry: SectorProfileRegistry = Depends(get_profile_registry),
) -> PeerGroupResolver:
    """Factory for PeerGroupResolver — catalog-first, cached, bounded.

    Singleton by necessity rather than by taste: the 900s per-sector cache only
    pays for anything if the same instance serves every request, and a fresh
    resolver per request would re-resolve the same peer group every time.
    """
    if _CACHE["peer_resolver"] is None:
        _CACHE["peer_resolver"] = PeerGroupResolver(profile_registry=profile_registry)
    return _CACHE["peer_resolver"]


def get_market_environment_provider() -> MarketEnvironmentProvider:
    """Factory for MarketEnvironmentProvider — dated macro inputs on a TTL cache.

    Singleton for the same reason as the peer resolver: the TTL cache is the
    mechanism that keeps macro resolution off the request path.
    """
    if _CACHE["environment_provider"] is None:
        _CACHE["environment_provider"] = MarketEnvironmentProvider()
    return _CACHE["environment_provider"]


def get_valuation_service(
    metrics_repo: MetricsRepository = Depends(get_metrics_repository),
    strategy: ValuationStrategy = Depends(get_valuation_strategy),
    profile_registry: SectorProfileRegistry = Depends(get_profile_registry),
    peer_resolver: PeerGroupResolver = Depends(get_peer_group_resolver),
    environment_provider: MarketEnvironmentProvider = Depends(
        get_market_environment_provider
    ),
) -> ValuationService:
    """Factory for ValuationService — orchestrates metrics fetching and assessment.

    The collaborators are passed in rather than constructed here so that a
    request path that has already resolved them — the API orchestration layer,
    under a latency budget — does not resolve them twice.
    """
    if _CACHE["valuation_service"] is not None:
        return _CACHE["valuation_service"]

    _CACHE["valuation_service"] = ValuationService(
        repository=metrics_repo,
        strategy=strategy,
        profile_registry=profile_registry,
        peer_resolver=peer_resolver,
        market_environment_provider=environment_provider,
    )
    return _CACHE["valuation_service"]


def get_news_repository() -> NewsRepository:
    """Factory for NewsRepository.
    
    Environment Variables:
    - NSEAPP_MODE: "live" (default) or "demo"
      - "demo": Uses FakeNewsRepository (in-memory, no persistence)
      - "live": Uses YahooFinanceNewsRepository
    
    Returns:
        NewsRepository instance
    """
    mode = _active_mode()
    
    if mode == "demo":
        return FakeNewsRepository()

    from src.news_context.infrastructure.yahoo_finance_repository import YahooFinanceNewsRepository
    return YahooFinanceNewsRepository()


def get_stock_query_service(
    stock_repo: StockRepository = Depends(get_stock_repository),
    valuation_service: ValuationService = Depends(get_valuation_service),
    news_repo: NewsRepository = Depends(get_news_repository),
    peer_resolver: PeerGroupResolver = Depends(get_peer_group_resolver),
    environment_provider: MarketEnvironmentProvider = Depends(
        get_market_environment_provider
    ),
) -> StockQueryService:
    """Factory for StockQueryService — orchestrates all data retrieval.

    The peer resolver and market environment provider are injected so the
    orchestrator, not the valuation service, decides when to resolve them: it
    owns the endpoint's latency budget, and a request that assembles the
    ``ValuationRequest`` itself is the only place that budget can be enforced.

    Args:
        stock_repo: Injected StockRepository (live or demo)
        valuation_service: Injected ValuationService
        news_repo: Injected NewsRepository
        peer_resolver: Injected PeerGroupResolver
        environment_provider: Injected MarketEnvironmentProvider

    Returns:
        StockQueryService instance
    """
    return StockQueryService(
        stock_repository=stock_repo,
        valuation_service=valuation_service,
        news_repository=news_repo,
        peer_resolver=peer_resolver,
        environment_provider=environment_provider,
    )