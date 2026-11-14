# Proposal: FastAPI REST Layer

## Why

All three bounded contexts (Stock Information, Valuation Analysis, News) are now fully
implemented and tested. The only thing keeping NSEApp from delivering value to retail
investors is a production-quality REST API layer that wires them together. A minimal demo
app already exists (`main.py`, `src/api/`) but it uses hardcoded static data, has no
application service, no proper error handling, no dependency injection, and no integration
tests. This change completes Epic-3 by delivering the full REST API layer.

## What Changes

- **NEW** `StockQueryService` — application service (Story-3.4) that orchestrates the three
  bounded contexts: resolves a ticker via `StockRepository`, fetches valuation via
  `ValuationService`, fetches news (stub for Phase 0), composes a unified response, and
  handles errors gracefully (404 for unknown tickers, partial responses with warnings on
  service degradation)
- **NEW** `GET /api/stocks/{ticker}` route — production implementation backed by
  `StockQueryService` with optional `?include=metrics,valuation,news` filter (Story-3.5)
- **NEW** `GET /health` route — dependency health check returning green/yellow/red status
  for MongoDB, InfluxDB, Redis, Yahoo Finance (Story-3.7)
- **MODIFIED** `src/api/routes.py` — replaces hardcoded demo data with
  `StockQueryService`; preserves demo mode fallback when live dependencies unavailable
- **MODIFIED** `src/api/models.py` — adds `StockQueryRequest`, `ErrorResponse`,
  `DependencyStatus` Pydantic models; aligns field names with `spec.md:3.5` response schema
- **NEW** `src/api/dependencies.py` — FastAPI dependency injection: provides
  `StockQueryService` instance wired to correct repositories (in-memory for demo mode,
  real for live mode); configurable via environment variable `NSEAPP_MODE=demo|live`
- **NEW** Integration tests in `tests/integration/api/` — covers valid ticker, unknown
  ticker (404), partial response on service failure, health check endpoint
- **NEW** `tests/unit/api/test_stock_query_service.py` — unit tests for
  `StockQueryService` covering all paths: found, not found, degraded

## Capabilities

### New Capabilities

- `stock-query-service`: `StockQueryService` application service orchestrating all three
  bounded contexts into a single unified query response with graceful degradation
- `rest-api-endpoint`: `GET /api/stocks/{ticker}` FastAPI route with response schema,
  error codes (404/503), optional `?include` filter, and `data_freshness` metadata
- `health-check-endpoint`: `GET /health` route returning green/yellow/red status with
  per-dependency breakdown; yellow = degraded (serving from cache); red = unavailable
- `api-dependency-injection`: FastAPI dependency functions providing `StockQueryService`
  wired for either demo mode (in-memory) or live mode (real repositories); controlled
  via `NSEAPP_MODE` environment variable

### Modified Capabilities

_(none — all existing specs remain unchanged)_

## Impact

- **Code**: New `src/api/dependencies.py`; new `src/api/stock_query_service.py`;
  updated `src/api/routes.py` (replaces demo data with DI); updated `src/api/models.py`
- **Tests**: New `tests/unit/api/` directory; new `tests/integration/api/` directory
- **Config**: `NSEAPP_MODE` environment variable (`demo` = in-memory, `live` = real infra)
- **main.py**: No changes to startup — DI wires context automatically
- **Dependencies**: `httpx` added to `requirements.txt` for FastAPI integration test client
- **Phase 0 constraint**: News context (Story-3.1–3.3) not yet implemented; `StockQueryService`
  returns an empty news list with a warning in Phase 0
- **Downstream**: Completes Phase 0 MVP; unblocks user acceptance testing

**Linked Stories**: `tasks.md` §Stories 3.4, 3.5, 3.7
**Constitution**: `spec.md` §7–8 (Non-Functional Requirements, MVP Scope) | `plan.md` §3.1
