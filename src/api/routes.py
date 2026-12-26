"""
FastAPI routes for stock queries, ticker search, and health checks.

All data is fetched in real-time from Yahoo Finance (NSE tickers with .NS suffix).
Ticker search/listing is offline-first: it reads the bundled seed catalog and
works without MongoDB or any external API.

Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/rest-api-endpoint/spec.md
Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/ticker-catalog/spec.md
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from src.stock_context.domain.ticker import Ticker
from src.stock_context.domain.exchange import Exchange
from src.api.stock_query_service import StockQueryService, StockQueryResult, StockNotFoundError
from src.api.models import (
    StockResponse,
    HealthResponse,
    ReadinessResponse,
    TickerSuggestion,
    TickerListResponse,
    MarketIndicesResponse,
)
from src.api.dependencies import get_stock_query_service
from src.api.health import (
    health,
    readiness,
    check_mongodb,
    check_influxdb,
    check_redis,
    check_yahoo_finance,
)
from src.api.ticker_catalog import TickerCatalog
from src.api.market_indices import get_market_indices
from src.config import get_settings


router = APIRouter()

# Default exchange when not specified
DEFAULT_EXCHANGE = Exchange.NSE

# Offline-first ticker catalog (optional MongoDB cache, never required)
_catalog: Optional[TickerCatalog] = None


def get_ticker_catalog() -> TickerCatalog:
    """Return a process-wide offline-first TickerCatalog."""
    global _catalog
    if _catalog is None:
        _catalog = TickerCatalog()
    return _catalog


@router.get(
    "/api/stocks/{ticker}",
    response_model=StockResponse,
    responses={
        404: {"description": "Stock not found"},
        503: {"description": "Service degraded"},
    },
    tags=["Stocks"],
    summary="Get stock data with real-time metrics",
)
def get_stock(
    ticker: str,
    exchange: Optional[str] = Query(
        default=None,
        alias="exchange",
        description="Exchange code (NSE, BSE, NYSE, NASDAQ). Default: NSE",
        examples=["NSE", "BSE"],
    ),
    include: Optional[str] = Query(
        default=None,
        alias="include",
        description="Comma-separated fields to include: stock, metrics, valuation, news. Default: all",
        examples=["stock,metrics,valuation"],
    ),
    service: StockQueryService = Depends(get_stock_query_service),
) -> StockResponse:
    """
    Retrieve stock information, financial metrics, valuation assessment, and news.
    
    **Features:**
    - Real-time data fetched from Yahoo Finance for any valid NSE ticker
    - Financial metrics: P/E Ratio, P/B Ratio, Price-to-Cash Flow, EPS, Debt
    - Valuation assessment: UNDERVALUED, FAIRLY_VALUED, or OVERVALUED
    - News articles from financial news sources
    - Data freshness tracking
    
    **Examples:**
    - `/api/stocks/SBIN` — Get all data for State Bank of India
    - `/api/stocks/TCS?include=stock,metrics` — Get stock info and metrics only
    - `/api/stocks/INFY?exchange=NSE` — Explicitly specify NSE exchange
    
    **Response Fields:**
    - `stock`: Company metadata (ticker, name, sector, market cap)
    - `metrics`: Financial ratios (P/E, P/B, P/CF, EPS, debt)
    - `valuation`: Investment assessment with confidence score
    - `news`: Recent financial news articles
    - `data_freshness`: Age of metrics and news data in minutes
    - `warnings`: Any data retrieval issues (e.g., metrics unavailable)
    
    Args:
        ticker: Stock ticker symbol (e.g., "SBIN", "TCS", "INFY")
        exchange: Exchange code (NSE, BSE, NYSE, NASDAQ). Default: NSE
        include: Comma-separated list of fields to include (stock, metrics, valuation, news)
        service: Injected StockQueryService
        
    Returns:
        StockResponse with all requested fields
        
    Raises:
        HTTPException: 404 if stock not found, 400 if invalid input, 503 if service degraded
    """
    # Normalize ticker to uppercase
    normalized_ticker = ticker.upper()
    
    # Use default exchange if not specified
    exchange_code = exchange.upper() if exchange else DEFAULT_EXCHANGE.value
    
    # Parse include filter
    include_fields = None
    if include:
        include_fields = [f.strip().lower() for f in include.split(",")]
    
    try:
        result = service.query(
            Ticker(normalized_ticker),
            exchange=Exchange(exchange_code),
            include=include_fields,
        )
        if isinstance(result, StockResponse):
            return result
        if not isinstance(result, StockQueryResult):
            legacy_result = service.get_stock(
                normalized_ticker,
                exchange=exchange_code,
                include=include_fields,
            )
            if isinstance(legacy_result, StockResponse):
                return legacy_result
            result = legacy_result

        warnings = list(getattr(result, "warnings", []) or [])
        freshness = getattr(result, "data_freshness", None)
        metrics_age = (freshness or {}).get("metrics_age_minutes")
        if metrics_age is not None and metrics_age > 5:
            warnings.append(
                f"Metrics data is {metrics_age} minutes old and may be stale"
            )

        return StockResponse(
            stock=result.stock,
            metrics=result.metrics,
            valuation=result.valuation,
            news=result.news,
            data_freshness=result.data_freshness,
            warnings=warnings,
        )
    except StockNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Stock not found"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid input: {str(e)}")
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail=f"Service degraded: {str(e)}. This may happen if Yahoo Finance is temporarily unavailable."
        )


@router.get(
    "/api/tickers/search",
    response_model=List[TickerSuggestion],
    tags=["Tickers"],
    summary="Search for NSE tickers",
)
async def search_tickers(
    q: str = Query(
        default="",
        max_length=50,
        description="Search query (company name or ticker symbol fragment). Empty = popular tickers",
        examples=["SBIN", "Bank", "Tech"],
    ),
    catalog: TickerCatalog = Depends(get_ticker_catalog),
) -> List[TickerSuggestion]:
    """
    Search for NSE ticker symbols by company name or ticker fragment.

    **Features:**
    - Autocomplete-friendly suggestions
    - Matches both ticker symbols and company names (case-insensitive)
    - Deterministic relevance ranking (exact > prefix > name match)
    - Offline-first: reads the bundled seed catalog, no external API
    - Empty query returns popular tickers alphabetically

    **Examples:**
    - `/api/tickers/search?q=SBIN` — Find State Bank of India
    - `/api/tickers/search?q=Bank` — Find all banks
    - `/api/tickers/search?q=Tech` — Find technology companies

    Args:
        q: Search query (empty for popular tickers)
        catalog: Injected offline-first TickerCatalog

    Returns:
        List of matching tickers with company names, ranked by relevance
    """
    return await catalog.search(q, limit=20)


@router.get(
    "/api/tickers",
    response_model=TickerListResponse,
    tags=["Tickers"],
    summary="List all NSE tickers (seed catalog, offline-first)",
)
async def list_tickers(
    q: Optional[str] = Query(
        default=None,
        max_length=50,
        description="Optional search text (ticker or company name fragment)",
        examples=["bank", "TAT"],
    ),
    sector: Optional[str] = Query(
        default=None,
        description="Filter by sector (e.g., Finance, Technology)",
        examples=["Finance", "Technology"],
    ),
    sort: str = Query(
        default="ticker",
        pattern="^(ticker|relevance)$",
        description="Sort order: 'ticker' (alphabetical) or 'relevance' (best match first)",
    ),
    page: int = Query(default=1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(default=50, ge=1, le=200, description="Items per page"),
    catalog: TickerCatalog = Depends(get_ticker_catalog),
) -> TickerListResponse:
    """
    Get a paginated list of NSE tickers from the bundled seed catalog.

    Works offline (no MongoDB or external API required). Supports optional
    text search, sector filtering, sorting, and pagination.

    **Examples:**
    - `/api/tickers?page=1&page_size=50` — First page of all tickers
    - `/api/tickers?sector=Finance` — All finance-sector tickers
    - `/api/tickers?q=bank&sector=Finance&sort=ticker&page=1` — Search + filter + sort

    Args:
        q: Optional search text (ticker or company name fragment)
        sector: Optional sector filter
        sort: ``ticker`` (alphabetical) or ``relevance``
        page: Page number (1-based)
        page_size: Items per page (default 50)
        catalog: Injected offline-first TickerCatalog

    Returns:
        TickerListResponse with items, total, page, page_size, total_pages

    Example:
        ```json
        {
          "items": [{"ticker": "SBIN", "company_name": "...", "sector": "Finance", "exchange": "NSE", "source": "catalog"}],
          "total": 200,
          "page": 1,
          "page_size": 50,
          "total_pages": 4
        }
        ```
    """
    return await catalog.list_all(
        sector=sector,
        exchange="NSE",
        page=page,
        page_size=page_size,
        q=q,
        sort=sort,
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    responses={
        200: {"description": "All dependencies healthy"},
        503: {"description": "Service degraded or unavailable"},
    },
    tags=["Health"],
    summary="Health check for all dependencies",
)
def get_health() -> HealthResponse:
    """
    Check the health status of all system dependencies.
    
    **Checks:**
    - **MongoDB**: Stock and valuation data store
    - **InfluxDB**: Time-series metrics storage
    - **Redis**: Caching layer for performance
    - **Yahoo Finance**: Real-time financial data API
    
    **Status Codes:**
    - 🟢 **green** (200): All dependencies healthy
    - 🟡 **yellow** (200): Some dependencies degraded but service operational
    - 🔴 **red** (503): Critical dependencies down, service unavailable
    
    Returns:
        HealthResponse with individual dependency statuses
        
    Example Response:
        ```json
        {
          "status": "green",
          "dependencies": {
            "mongodb": { "status": "green" },
            "influxdb": { "status": "green" },
            "redis": { "status": "green" },
            "yahoo_finance": { "status": "green" }
          }
        }
        ```
    """
    health_response = health()
    settings = get_settings()
    meta = settings.build_metadata()
    health_response.version = meta.get("version")
    health_response.commit = meta.get("commit")
    health_response.build_time = meta.get("build_time")

    # Return 503 only if a critical dependency is completely down (red).
    # yellow = degraded but still operational → 200 OK.
    if health_response.status == "red":
        raise HTTPException(
            status_code=503,
            detail={
                "status": health_response.status,
                "dependencies": {
                    name: dep.status for name, dep in health_response.dependencies.items()
                },
            },
        )

    return health_response


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={503: {"description": "A critical dependency is unavailable"}},
    tags=["Health"],
    summary="Readiness probe for orchestrators",
)
def get_health_ready() -> ReadinessResponse:
    """Readiness probe: 200 when serviceable, 503 when a critical dependency is down.

    Distinct from ``/health`` (a always-200 liveness probe). In Phase 0 the
    catalog path survives without MongoDB/Redis/InfluxDB, so readiness is
    ``ready`` unless an operator names critical deps in ``READINESS_REQUIRED_DEPS``.
    """
    settings = get_settings()
    is_ready, statuses, blocking = readiness(settings.readiness_required_deps)
    if not is_ready:
        raise HTTPException(
            status_code=503,
            detail={
                "ready": False,
                "blocking": blocking,
                "dependencies": statuses,
            },
        )
    return ReadinessResponse(ready=True, dependencies=statuses, blocking=blocking)


@router.get(
    "/api/market/indices",
    response_model=MarketIndicesResponse,
    tags=["Market"],
    summary="Market benchmarks (NIFTY 50, NIFTY BANK, SENSEX, INDIA VIX)",
)
def get_market_indices_endpoint() -> MarketIndicesResponse:
    """Current benchmarks with real-time prices from Yahoo Finance.

    - Always returns 200 OK. Per-benchmark failures are omitted and listed
      in ``warnings``; no 5xx is ever returned.
    - Demo mode (``NSEAPP_MODE=demo``) serves deterministic static data
      with ``source: "demo"`` and zero network calls.
    - 60-second TTL cache inside ``YahooFinanceClient`` protects against
      rate limits.
    """
    return get_market_indices()