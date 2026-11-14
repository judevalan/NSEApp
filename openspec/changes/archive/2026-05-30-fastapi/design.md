# Design: FastAPI REST Layer

## Context

A minimal FastAPI app (`main.py`, `src/api/`) already runs and serves `GET /api/stocks/{ticker}`
using hardcoded demo data. It has no application service, no dependency injection, and no tests.
All bounded contexts are complete (677 passing tests). This design completes the API layer.

**Current state of `src/api/`**:
- `routes.py` — inline demo data, no DI, no `StockQueryService`
- `models.py` — basic Pydantic models (functional but incomplete)
- `demo_data.py` — 8 NSE stocks with static metrics/news
- `dependencies.py` — does not exist yet
- `stock_query_service.py` — does not exist yet

**Key constraints**:
- `plan.md:ADR-1` — monolith; contexts called synchronously via direct function calls (not HTTP)
- `spec.md:7` — `GET /api/stocks/{ticker}` must respond in < 500ms
- `plan.md:3.1` — `StockQueryService` is the orchestration layer; it must not contain domain logic
- Phase 0: News context (Story-3.1–3.3) not yet built; news returns `[]` with a warning
- `NSEAPP_MODE=demo` when real infra (MongoDB, InfluxDB, Redis) is unavailable

---

## Goals / Non-Goals

**Goals:**
- Implement `StockQueryService` orchestrating: stock lookup → valuation → news (stub)
- Wire `StockQueryService` into `GET /api/stocks/{ticker}` via FastAPI DI
- Implement `GET /health` with per-dependency status
- Add `NSEAPP_MODE` env-based DI switching (demo vs live)
- Write unit tests for `StockQueryService` and integration tests for both endpoints
- Keep demo mode fully functional (no infra required to run the app)

**Non-Goals:**
- News context implementation (Story-3.1–3.3)
- MongoDB concrete `StockRepository` (Story-1.2)
- InfluxDB concrete `MetricsRepository` (Story-2.2)
- Redis caching (Story-2.6)
- Authentication / rate limiting (Phase 1+)
- Background polling job (Story-3.6)

---

## Decisions

### Decision 1: StockQueryService is a thin orchestrator — no domain logic

**Choice**: `StockQueryService` calls existing services in sequence:
1. `stock_repo.find_by_ticker(ticker, exchange)` → raises `StockNotFoundError` if None
2. `valuation_service.assess_stock(ticker_symbol)` → catches `MetricsNotFoundError`, returns `None` with warning
3. `news_service.get_recent_news(ticker)` → stub returning `[]` with Phase 0 warning
4. Composes `StockQueryResult` dataclass and returns it

**Rationale**: Application services should orchestrate, not decide. All threshold logic stays
in `NormalValuationStrategy`; all validation stays in domain value objects. `StockQueryService`
only coordinates and handles cross-context errors gracefully.

**Alternative considered**: Inline all orchestration in the FastAPI route handler.
Rejected — untestable without HTTP; mixes transport and application concerns.

---

### Decision 2: FastAPI Dependency Injection via `Depends()` with factory functions

**Choice**: `src/api/dependencies.py` exposes `get_stock_query_service()` as a FastAPI
dependency. It reads `NSEAPP_MODE` from the environment at startup and returns a
`StockQueryService` wired with either demo (in-memory) or live repositories.

```
NSEAPP_MODE=demo  →  FakeStockRepository + InMemoryMetricsRepository (pre-seeded with demo data)
NSEAPP_MODE=live  →  MongoDBStockRepository + InfluxDBMetricsRepository (not yet implemented)
```

**Rationale**:
- `Depends()` makes dependencies explicit, swappable, and testable (override in integration tests)
- `NSEAPP_MODE` avoids hardcoding data in route handlers
- Demo mode works without any infra — critical for development and CI

**Alternative considered**: Instantiate `StockQueryService` as a module-level singleton.
Rejected — breaks test isolation; can't override per-test.

---

### Decision 3: StockQueryResult is a plain dataclass (not a Pydantic model)

**Choice**: `StockQueryService.query(ticker)` returns a `StockQueryResult` dataclass.
The FastAPI route converts it to a `StockResponse` Pydantic model for serialisation.

**Rationale**:
- `StockQueryService` is in the application layer and must not depend on FastAPI/Pydantic
- Pydantic belongs in the transport layer (API)
- `StockQueryResult` can be used by any future transport (gRPC, CLI) without change

---

### Decision 4: 404 for unknown ticker; 200 with warnings for degraded data

**Choice**:
- Unknown ticker → HTTP 404 with `{"detail": "Ticker 'XYZ' not found"}`
- Metrics unavailable → HTTP 200 with `valuation: null` and `warnings: ["Metrics unavailable: ..."]`
- News unavailable → HTTP 200 with `news: []` and `warnings: ["News not yet implemented (Phase 0)"]`

**Rationale**: `spec.md:7` requires < 500ms; hard-failing on partial data degrades UX.
Retail investors prefer stale data with a warning over a hard error. 404 is reserved for
"ticker literally doesn't exist" — a definitive domain error.

---

### Decision 5: Integration tests use FastAPI TestClient (httpx)

**Choice**: `tests/integration/api/` uses FastAPI's `TestClient` (backed by `httpx`) with
`app.dependency_overrides` to inject a pre-seeded in-memory `StockQueryService`.

**Rationale**:
- TestClient makes full HTTP round-trips without a real server
- `dependency_overrides` swaps live DI for test doubles cleanly
- No external services required in CI

---

## Package Layout (changes only)

```
src/api/
├── stock_query_service.py   ← NEW: StockQueryService + StockQueryResult
├── dependencies.py          ← NEW: get_stock_query_service() FastAPI Depends factory
├── routes.py                ← MODIFIED: DI-backed routes replacing demo data
└── models.py                ← MODIFIED: ErrorResponse, DependencyStatus added

tests/
├── unit/api/
│   ├── __init__.py          ← NEW
│   └── test_stock_query_service.py  ← NEW
└── integration/api/
    ├── __init__.py          ← NEW
    └── test_api_endpoints.py ← NEW
```

---

## Risks / Trade-offs

| Risk | Mitigation |
|------|-----------|
| `StockQueryService` depends on `valuation_context` (ticker_symbol string keys) — but existing demo data uses `valuation_analysis` — risk of wrong package | Wire `ValuationService` from `valuation_context` exclusively in DI; demo repo pre-seeded with `valuation_context.InMemoryMetricsRepository` |
| `FakeStockRepository` needs pre-seeded demo stocks for demo mode | Seed 8 NSE stocks in `dependencies.py` `_build_demo_service()` factory at startup |
| NSEAPP_MODE env var not set → unclear default | Default to `demo` mode; log a startup warning if NSEAPP_MODE is missing |
| Integration tests hit real routes — if route changes, tests break | Use `TestClient` with fixed test fixtures; don't rely on demo data ordering |

---

## Migration Plan

1. Create `src/api/stock_query_service.py` + unit tests
2. Create `src/api/dependencies.py` (demo mode only in Phase 0)
3. Update `src/api/models.py` (add missing models)
4. Update `src/api/routes.py` to use DI
5. Create integration tests
6. Run `pytest tests/unit/api/ tests/integration/api/ -v`
7. Verify existing demo flow still works end-to-end via browser

**Rollback**: Revert `routes.py` to demo-data version — no data loss; pure code change.

---

## Open Questions

| # | Question | Owner | Target |
|---|----------|-------|--------|
| 1 | Should `GET /api/stocks/{ticker}` default exchange to NSE when not specified, or require an `?exchange=` query param? Phase 0 is NSE-only. | API design | Before task 4 |
| 2 | Should `data_freshness.metrics_age_minutes` be `null` in demo mode, or a fixed value like `0`? | UX | Before task 4 |

---

## References

- **Proposal**: [`proposal.md`](./proposal.md)
- **Constitution**: [`spec.md`](../../../spec.md) §7–8 | [`plan.md`](../../../plan.md) §3.1
- **Stories**: [`tasks.md`](../../../tasks.md) §Stories 3.4, 3.5, 3.7
- **Existing**: `src/api/routes.py`, `src/api/models.py`, `src/api/demo_data.py`
