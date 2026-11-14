"""NSEApp — Stock Market Valuation Analysis Platform

Real-time NSE stock valuation platform with live financial metrics from Yahoo Finance.

**Phase 1** MVP with live data retrieval (Yahoo Finance API).
Metrics include P/E Ratio, P/B Ratio, P/CF, EPS, and Debt assessment.
Valuation signals: UNDERVALUED, FAIRLY_VALUED, OVERVALUED.

**Key Features:**
- Real-time metrics for any NSE ticker
- Smart valuation assessment using proven financial ratios
- Ticker search and discovery
- Health monitoring of all dependencies
- Comprehensive API documentation

**Quick Start:**
1. Go to http://localhost:8000/docs (Swagger UI)
2. Try `/api/tickers` to see popular stocks
3. Search tickers with `/api/tickers/search?q=SBIN`
4. Get stock data with `/api/stocks/SBIN`
5. Check health with `/health`

**Run (development):**
```bash
uvicorn main:app --reload --port 8000
```

**Run (production):**
```bash
uvicorn main:app --host 0.0.0.0 --port $PORT --workers 2
```

**Configuration:** all deployment variables are read once through
``src.config`` (see ``.env.example``). CORS is driven by
``CORS_ALLOWED_ORIGINS`` and is same-origin by default — never a wildcard
unless ``*`` is set explicitly.

Reference: spec.md §8 (MVP Scope), plan.md §4.1 (Monolithic Phase 0)
Reference: openspec/changes/deploy-webapp/specs/deployment-configuration/spec.md
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.api.routes import router
from src.config import get_settings

settings = get_settings()

app = FastAPI(
    title="NSEApp — Stock Valuation Platform",
    description=(
        "Real-time NSE stock analysis platform for retail investors.\n\n"
        "**What is NSEApp?**\n"
        "A comprehensive platform to analyze stock tickers listed on the "
        "National Stock Exchange (NSE) by evaluating key financial metrics:\n"
        "- **P/E Ratio** (Price-to-Earnings): < 15 = Undervalued\n"
        "- **P/B Ratio** (Price-to-Book): < 1.0 = Undervalued, < 1.5 = Fair for banks\n"
        "- **Price-to-Cash Flow**: < 5x = Highly undervalued, < 10x = Attractive\n"
        "- **Debt Level**: Lower/zero debt preferred\n"
        "- **EPS Growth**: Earnings per share trends\n\n"
        "**How to Use:**\n"
        "1. **Discover Stocks**: Use `/api/tickers` for popular NSE stocks\n"
        "2. **Search**: Use `/api/tickers/search?q=SBIN` to find specific companies\n"
        "3. **Get Metrics**: Use `/api/stocks/{ticker}` to fetch real-time financial data\n"
        "4. **Analyze Valuation**: Get investment assessment "
        "(UNDERVALUED/FAIRLY_VALUED/OVERVALUED)\n\n"
        "**Data Sources:**\n"
        "- Financial metrics from Yahoo Finance (real-time)\n"
        "- NSE ticker symbols and company data\n"
        "- Valuation assessment using proven investment ratios\n"
    ),
    version=settings.app_version,
    contact={
        "name": "NSEApp Team",
        "url": "https://github.com/nseapp",
    },
    license_info={
        "name": "Private",
    },
)


def _configure_cors() -> None:
    """Apply configured CORS origins.

    Empty configuration means same-origin only: starlette must not be given a
    wildcard for that case, so the middleware is only added when at least one
    origin (or an explicit ``*``) is configured.
    """
    origins = settings.cors_allowed_origins
    if not origins:
        return
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET"],
        allow_headers=["*"],
    )


_configure_cors()

app.include_router(router)

# Optional server metadata, omitted when not configured rather than faked.
_SERVERS = None
if settings.public_base_url:
    _SERVERS = [{"url": settings.public_base_url, "description": "Public"}]


@app.get(
    "/",
    include_in_schema=False,
    tags=["Root"],
)
def root():
    """Root endpoint with quick navigation to key APIs."""
    body = {
        "app": "NSEApp — Stock Valuation Platform",
        "version": settings.app_version,
        "mode": "Real-time (Live Yahoo Finance)",
        "docs": {
            "swagger_ui": "/docs",
            "redoc": "/redoc",
            "openapi_schema": "/openapi.json",
        },
        "quick_start": {
            "discover_stocks": "/api/tickers",
            "search_ticker": "/api/tickers/search?q=SBIN",
            "get_stock_data": "/api/stocks/SBIN",
            "health_check": "/health",
        },
        "example_tickers": [
            "SBIN (State Bank of India)",
            "TCS (Tata Consultancy Services)",
            "INFY (Infosys)",
            "RELIANCE (Reliance Industries)",
            "HDFCBANK (HDFC Bank)",
        ],
        "documentation": {
            "spec": "spec.md",
            "architecture": "plan.md",
            "tasks": "tasks.md",
        },
    }
    # Advertise the public base URL only when configured (never localhost by default).
    if settings.public_base_url:
        body["base_url"] = settings.public_base_url
    return body


def _mount_spa(application: FastAPI, dist_dir: Path) -> bool:
    """Serve the built SPA (if present) with deep-link fallback.

    Returns True when a build was found and mounted. ``/api/*`` and every route
    registered above (docs, health, root) keep precedence; only unmatched paths
    fall through to this handler. Unknown ``/api/*`` paths still return JSON 404.
    """
    index_file = dist_dir / "index.html"
    if not index_file.is_file():
        return False

    assets_dir = dist_dir / "assets"
    if assets_dir.is_dir():
        application.mount(
            "/assets", StaticFiles(directory=str(assets_dir)), name="assets"
        )

    @application.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="Not found")
        candidate = (dist_dir / full_path).resolve()
        # Guard against path traversal outside the build directory.
        if dist_dir.resolve() in candidate.parents and candidate.is_file():
            return FileResponse(
                candidate,
                headers={"Cache-Control": "public, max-age=31536000, immutable"},
            )
        return FileResponse(index_file, headers={"Cache-Control": "no-cache"})

    return True


# Mount the SPA when a production build exists; development uses the Vite server.
_mount_spa(app, Path(settings.static_dir))


if __name__ == "__main__":  # pragma: no cover - manual entrypoint
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.mode != "demo",
    )
