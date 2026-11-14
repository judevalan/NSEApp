# REST API Endpoint Design

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        FastAPI Router                           │
│                    GET /api/stocks/{ticker}                      │
└─────────────────────────┬───────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                      routes.py                                  │
│  - Ticker normalization (uppercase)                             │
│  - Default exchange (NSE)                                       │
│  - Exception handling (StockNotFoundError → 404)                 │
│  - Include filter parsing                                       │
└─────────────────────────┬───────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│                   StockQueryService                             │
│              (from src.api.stock_query_service)                  │
└─────────────────────────┬───────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────────────┐
│              ValuationContext + StockContext                    │
│              (from src.valuation_context, src.stock_context)     │
└─────────────────────────────────────────────────────────────────┘
```

## API Design

### Endpoint
```
GET /api/stocks/{ticker}
```

### Path Parameters
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| ticker | string | Yes | Stock ticker symbol (case-insensitive) |

### Query Parameters
| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| exchange | string | No | NSE | Exchange (NSE/BSE) |
| include | string | No | all | Comma-separated: metrics,valuation,news |

### Response Schema (StockResponse)
```python
{
    "stock": {
        "ticker": "SBIN",
        "exchange": "NSE",
        "name": "State Bank of India",
        "sector": "Financial Services",
        "current_price": 780.50,
        "currency": "INR"
    },
    "metrics": {
        "pe_ratio": 12.5,
        "eps": 62.44,
        "market_cap": 6890000000000,
        "dividend_yield": 2.8,
        ...
    } | null,
    "valuation": {
        "intrinsic_value": 850.00,
        "margin_of_safety": 8.2,
        "rating": "UNDERVALUED",
        ...
    } | null,
    "news": [
        {"title": "...", "url": "...", "published_at": "..."},
        ...
    ] | [],
    "data_freshness": "2026-05-30T10:00:00Z",
    "warnings": ["Valuation data unavailable"] | []
}
```

### HTTP Status Codes
| Code | Condition |
|------|-----------|
| 200 | Success (full or partial) |
| 404 | Ticker not found |
| 422 | Invalid parameters (FastAPI validation) |
| 500 | Internal server error |

## Implementation Details

### 1. Ticker Normalization
```python
@router.get("/api/stocks/{ticker}")
async def get_stock(ticker: str, ...):
    ticker = ticker.upper()  # Normalize to uppercase
    ...
```

### 2. Include Filter Parsing
```python
VALID_SECTIONS = {"metrics", "valuation", "news"}

def parse_include(include: str | None) -> set:
    if not include:
        return VALID_SECTIONS.copy()
    return set(include.split(",")) & VALID_SECTIONS
```

### 3. Exception Handling
```python
from src.stock_context.domain.exceptions import StockNotFoundError

@router.get("/api/stocks/{ticker}")
async def get_stock(ticker: str, ...):
    try:
        result = service.query(ticker, exchange, include)
        return result
    except StockNotFoundError:
        raise HTTPException(status_code=404, detail=f"Ticker '{ticker}' not found")
```

### 4. Partial Response with Warnings
```python
if result.valuation is None:
    warnings = ["Valuation data unavailable - metrics not found"]
else:
    warnings = []

return StockResponse(
    stock=stock_data,
    metrics=metrics_data if "metrics" in include else None,
    valuation=valuation_data if "valuation" in include else None,
    news=news_data if "news" in include else [],
    data_freshness=datetime.utcnow(),
    warnings=warnings
)
```

## Dependencies
- FastAPI
- Pydantic (for request/response models)
- StockQueryService
- StockContext
- ValuationContext

## Testing Strategy
1. Unit tests for ticker normalization
2. Unit tests for include filter parsing
3. Integration tests for full endpoint
4. Performance tests for latency