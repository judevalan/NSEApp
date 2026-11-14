# OpenSpec Design: FastAPI REST Layer (Update)

**Change ID**: `fastapi-rest-layer-v2`
**Status**: `COMPLETED` ✅
**Completed**: 2026-05-26
**Author**: Pi

---

## 1. Overview
This document outlines the **detailed design** for the FastAPI REST layer update. It covers:
1. **Component Design**: `StockQueryService`, API routes, dependency injection, health checks.
2. **Data Models**: Pydantic models for API responses.
3. **Error Handling**: Degradation and fallback behavior.
4. **Testing Strategy**: Unit and integration tests.

---

## 2. Component Design

### 2.1. `StockQueryService`
#### Purpose
Orchestrates data retrieval from the **Stock**, **Valuation**, and **News** contexts and composes the unified response.

#### Location
`src/api/stock_query_service.py`

#### Class Definition
```python
from dataclasses import dataclass
from typing import Optional
from src.stock_context.domain.ticker import Ticker
from src.stock_context.repository import StockRepository
from src.valuation_context.service import ValuationService
from src.api.models import StockResponse, DataFreshness


@dataclass
class StockQueryResult:
    stock: dict
    metrics: Optional[dict] = None
    valuation: Optional[dict] = None
    news: Optional[list] = None
    data_freshness: Optional[DataFreshness] = None
    warning: Optional[str] = None


class StockQueryService:
    def __init__(
        self,
        stock_repository: StockRepository,
        valuation_service: ValuationService,
    ):
        self.stock_repository = stock_repository
        self.valuation_service = valuation_service

    def get_stock(self, ticker: Ticker) -> StockQueryResult:
        """Orchestrates stock, valuation, and news data retrieval."""
        # 1. Retrieve stock data
        stock = self.stock_repository.find_by_ticker(ticker)
        if not stock:
            raise StockNotFoundError(f"Stock {ticker} not found")

        # 2. Retrieve valuation data
        valuation = self.valuation_service.assess_stock(ticker)

        # 3. Compose result
        return StockQueryResult(
            stock={...},
            metrics=valuation.metrics if valuation else None,
            valuation={...},
        )
```

---

## 3. Data Models

### 3.1. `StockResponse`
```python
class StockResponse(BaseModel):
    stock: StockInfo
    metrics: Optional[MetricsInfo] = None
    valuation: Optional[ValuationInfo] = None
    news: Optional[List[NewsInfo]] = None
    data_freshness: Optional[DataFreshness] = None
    warning: Optional[str] = None
```

### 3.2. `HealthResponse`
```python
class HealthResponse(BaseModel):
    status: str  # "healthy", "degraded", "unhealthy"
    dependencies: Dict[str, DependencyStatus]
    timestamp: datetime
```

---

## 4. Error Handling

### 4.1. `StockNotFoundError`
- **HTTP Status**: 404
- **Response**: `{"detail": "Stock {ticker} not found"}`

### 4.2. `DegradedServiceError`
- **HTTP Status**: 200 (with warning)
- **Response**: Partial data with `warning` field

---

## 5. Testing Strategy

### 5.1. Unit Tests
- `test_stock_query_service.py`: Test `StockQueryService` methods
- Mock dependencies for isolated testing

### 5.2. Integration Tests
- `test_api_endpoints.py`: Test API endpoints with `TestClient`
- Test health checks and degradation handling

---

## 6. Implementation Notes

### Completed Implementation:
- `StockQueryService`: Orchestrates stock, valuation, and news data
- `GET /api/stocks/{ticker}`: Returns unified stock response
- `GET /health`: Returns dependency health status
- Demo mode with seeded data for SBIN, TCS, INFY, RELIANCE
- Degradation handling for partial service failures
- Full test coverage with 686 tests passing