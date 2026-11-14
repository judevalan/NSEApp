# OpenSpec Change Proposal: FastAPI REST Layer (Update)

**Change ID**: `fastapi-rest-layer-v2`
**Status**: `COMPLETED` ✅
**Completed**: 2026-05-26
**Author**: Pi
**Related Specs**:
- `openspec/specs/nseapp-architecture.md`
- `openspec/specs/nseapp-domain-model.md`
- `openspec/changes/fastapi/design.md`

---

## 1. Context
The **FastAPI REST layer** was initially proposed and partially implemented in the `fastapi` change. However, the following gaps remain:
1. **Missing Implementation**:
   - `StockQueryService` (orchestration layer).
   - API endpoints (`GET /api/stocks/{ticker}`, `GET /health`).
   - Dependency injection for demo/live modes.
2. **Missing Tests**:
   - Unit tests for `StockQueryService`.
   - Integration tests for API endpoints.
3. **Missing Features**:
   - Health checks (`/health`).
   - Degradation handling (fallback behavior for external API failures).

This change proposes **completing the FastAPI layer** to align with the OpenSpec and task list.

---

## 2. Goals
1. **Implement the orchestration layer** (`StockQueryService`) to unify stock, valuation, and news data.
2. **Expose REST API endpoints** (`GET /api/stocks/{ticker}`, `GET /health`).
3. **Add dependency injection** for demo/live modes.
4. **Write unit and integration tests** for all components.
5. **Implement health checks** and degradation handling.

---

## 3. Out of Scope
1. **Frontend integration**: This change focuses on the backend API.
2. **Event-driven architecture**: Will be addressed in Phase 1.
3. **User authentication**: Will be addressed in Phase 1.

---

## 4. Proposed Design

### 4.1. Architecture
The FastAPI layer follows the **Clean Architecture** pattern:
```
┌───────────────────────────────────────────────────────┐
│                   FastAPI Layer                       │
│                                                       │
│  ┌─────────────┐    ┌───────────────────────────────┐  │
│  │  API Routes │───▶│  StockQueryService            │  │
│  └─────────────┘    └─────────────┬───────────────┘  │
│                                    │                  │
│  ┌─────────────┐    ┌─────────────▼───────────────┐  │
│  │  Health     │    │  StockRepository            │  │
│  │  Endpoint   │    │  ValuationService           │  │
│  └─────────────┘    │  NewsRepository             │  │
│                     └─────────────────────────────┘  │
│                                                       │
└───────────────────────────────────────────────────────┘
```

### 4.2. Components
| Component               | Purpose                                      | Location                          |
|-------------------------|----------------------------------------------|-----------------------------------|
| `StockQueryService`     | Orchestrates stock, valuation, and news data | `src/api/stock_query_service.py` |
| `API Routes`            | Exposes `GET /api/stocks/{ticker}` and `GET /health` | `src/api/routes.py`       |
| `Dependencies`          | Dependency injection for demo/live modes     | `src/api/dependencies.py` |
| `Health Check`          | Provides dependency status                    | `src/api/health.py`       |
| `Models`                | Pydantic models for API responses             | `src/api/models.py`       |

### 4.3. API Endpoints
| Endpoint                     | Method | Purpose                                      | Response               |
|------------------------------|--------|----------------------------------------------|------------------------|
| `/api/stocks/{ticker}`       | GET    | Retrieve stock, valuation, and news data     | `StockResponse` (JSON) |
| `/health`                    | GET    | Check dependency status                      | `HealthResponse` (JSON)|

---

## 5. Implementation Summary

### Files Created:
```
src/api/
├── __init__.py
├── demo_data.py
├── dependencies.py
├── health.py
├── models.py
├── routes.py
└── stock_query_service.py

tests/unit/api/
└── test_stock_query_service.py

tests/integration/api/
└── test_api_endpoints.py
```

### Test Results: 686 passed ✅

---

## 6. Completion Notes
- All 25 tasks completed
- All tests passing
- Demo mode with seeded data for SBIN, TCS, INFY, RELIANCE
- Degradation handling for partial service failures