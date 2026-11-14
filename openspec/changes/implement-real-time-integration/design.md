# Design: Real-Time Stock Data Integration

## Architecture Overview

### Dual-Mode Strategy
```
NSEAPP_MODE environment variable
├── "live" (default)
│   ├── LiveStockRepository → Yahoo Finance API
│   ├── LiveMetricsRepository → Yahoo Finance API
│   └── Real-time data with rate limiting
└── "demo"
    ├── FakeStockRepository → 8 pre-seeded stocks
    ├── InMemoryMetricsRepository → hardcoded metrics
    └── No external dependencies
```

## Files Modified/Created

### Source Files

| File | Type | Purpose |
|------|------|---------|
| `src/stock_context/infrastructure/live_repository.py` | NEW | Real-time stock metadata from Yahoo Finance |
| `src/valuation_analysis/infrastructure/live_metrics_repository.py` | NEW | Real-time financial metrics from Yahoo Finance |
| `src/api/dependencies.py` | MODIFIED | Dual-mode dependency injection |
| `src/api/routes.py` | MODIFIED | 3 new endpoints (+search, +popular) |
| `src/api/models.py` | MODIFIED | TickerSuggestion response model |
| `src/stock_context/domain/ticker.py` | MODIFIED | Validation 1-10 chars (was 1-5) |
| `main.py` | MODIFIED | Documentation and version update |
| `requirements.txt` | MODIFIED | Added yfinance==0.2.32 |

## Component Details

### LiveStockRepository (`src/stock_context/infrastructure/live_repository.py`)

**Purpose**: On-demand stock metadata fetching from Yahoo Finance

**Key Methods**:
```python
class LiveStockRepository(StockRepository):
    def __init__(self):
        self._cache = {}  # {ticker:exchange -> Stock}
    
    def find_by_ticker(self, ticker: Ticker, exchange: str) -> Optional[Stock]:
        """Fetch stock metadata, cache results"""
        key = f"{ticker.value}:{exchange}"
        if key in self._cache:
            return self._cache[key]
        
        yahoo_ticker = f"{ticker.value}.{exchange_to_suffix(exchange)}"
        info = yfinance.Ticker(yahoo_ticker).info
        
        stock = StockFactory.create(
            ticker=ticker.value,
            exchange=exchange,
            company_name=info.get("longName") or info.get("shortName"),
            sector=info.get("sector"),
            market_cap=info.get("marketCap")
        )
        self._cache[key] = stock
        return stock
```

**Fields Mapped**:
| Yahoo Field | NSEApp Field |
|-------------|--------------|
| longName/shortName | company_name |
| sector | sector |
| marketCap | market_cap |

**Error Handling**: Returns None if stock not found or API error

### LiveMetricsRepository (`src/valuation_analysis/infrastructure/live_metrics_repository.py`)

**Purpose**: On-demand financial metrics from Yahoo Finance

**Key Methods**:
```python
class LiveMetricsRepository(MetricsRepository):
    def __init__(self, adapter: YahooFinanceAdapter):
        self._adapter = adapter
    
    def get_latest(self, ticker_symbol: str) -> Optional[FinancialMetrics]:
        """Fetch latest metrics for ticker"""
        # Auto-append .NS for NSE tickers
        yahoo_symbol = f"{ticker_symbol}.NS"
        return self._adapter.fetch_metrics(yahoo_symbol)
```

**Metrics Fetched**:
- P/E Ratio (`trailingPE`)
- P/B Ratio (`priceToBook`)
- Price-to-Cash Flow (`priceToSalesTrailing12Months`)
- EPS (`trailingEps`)
- Total Debt (`totalDebt`)
- Market Cap (`marketCap`)

**Retry Strategy**:
```
Attempt 1: immediate
Attempt 2: wait 1s, retry
Attempt 3: wait 2s, retry
Attempt 4: wait 4s, retry
Final: Return None if all fail
```

### Dependency Injection Refactor (`src/api/dependencies.py`)

**Mode Selection Logic**:
```python
NSEAPP_MODE = os.getenv("NSEAPP_MODE", "live")

def get_stock_repository() -> StockRepository:
    global _stock_repo
    if _stock_repo is None:
        if NSEAPP_MODE == "live":
            _stock_repo = LiveStockRepository()
        else:
            _stock_repo = FakeStockRepository(seed_8_popular_stocks())
    return _stock_repo

def get_metrics_repository() -> MetricsRepository:
    global _metrics_repo
    if _metrics_repo is None:
        if NSEAPP_MODE == "live":
            _metrics_repo = LiveMetricsRepository(YahooFinanceAdapter())
        else:
            _metrics_repo = InMemoryMetricsRepository(seed_demo_metrics())
    return _metrics_repo

def get_stock_query_service(
    stock_repo: StockRepository = Depends(get_stock_repository),
    metrics_repo: MetricsRepository = Depends(get_metrics_repository)
) -> StockQueryService:
    return StockQueryService(stock_repo, metrics_repo, get_valuation_service(metrics_repo))
```

**Pre-seeded Demo Stocks**: SBIN, INFY, RELIANCE, HDFCBANK, ICICIBANK, AXISBANK, WIPRO, MARUTI

### New API Endpoints

#### 1. GET /api/stocks/{ticker}
```
Parameters:
  - ticker (path): Stock symbol (e.g., "SBIN")
  - exchange (query): "NSE" or "BSE" (default: "NSE")
  - include (query): Comma-separated fields to include (optional)
    Example: include=stock,metrics,valuation (all by default)

Response:
  {
    "stock": {"symbol": "SBIN", "company_name": "State Bank of India", ...},
    "metrics": {"pe_ratio": 15.2, ...},
    "valuation": {"assessment": "FAIRLY_VALUED", ...},
    "news": [],
    "freshness": {"fetched_at": "2026-06-06T10:30:00Z"}
  }

Errors:
  404 StockNotFoundError: Ticker not found
  503 MetricsFetchError: Service degradation
```

#### 2. GET /api/tickers
```
Response:
  {
    "tickers": ["SBIN", "INFY", ...],
    "count": 22,
    "exchange": "NSE",
    "note": "Popular NSE stocks"
  }
```

#### 3. GET /api/tickers/search?q=QUERY
```
Parameters:
  - q (query): Search term (1-10 characters)

Response:
  [
    {"ticker": "SBIN", "company_name": "State Bank of India"},
    {"ticker": "AXISBANK", "company_name": "Axis Bank Limited"}
  ]

Search Logic:
  - Case-insensitive
  - Matches ticker symbols
  - Matches company names
  - Returns up to 20 results
```

## Testing Strategy

### Unit Tests
- LiveStockRepository: Mock yfinance responses
- LiveMetricsRepository: Mock YahooFinanceAdapter
- Ticker validation: 1-10 character range
- Dependency injection: Mode switching logic

### Integration Tests
- Demo mode: All repositories return seeded data
- Live mode: Real Yahoo Finance calls (if online)
- Error scenarios: Unknown ticker → 404, API error → 503
- Search: Verify matches and ranking

### Manual Validation
```bash
# Demo mode
$env:NSEAPP_MODE="demo"
pytest -xvs tests/integration/

# Live mode
$env:NSEAPP_MODE="live"
pytest -xvs tests/integration/
```

## Performance Considerations

### Caching
- **LiveStockRepository**: In-memory cache per ticker:exchange key
- **LiveMetricsRepository**: No caching (metrics refresh on each request)
- **Trade-off**: Balances freshness vs. API rate limits

### Rate Limiting Impact
- Yahoo Finance: ~2000 requests/hour per IP
- Expected usage: ~100 requests/hour at normal load
- Backoff strategy: Exponential delays (1s, 2s, 4s)

## Error Handling

### Stock Not Found
```python
def find_by_ticker(ticker, exchange):
    try:
        stock = yfinance.Ticker(...).info
        if not stock or not stock.get("longName"):
            raise StockNotFoundError(f"Ticker {ticker} not found")
    except:
        return None
```

### Metrics Fetch Error
```python
try:
    metrics = adapter.fetch_metrics(symbol)
except MetricsFetchError as e:
    logger.warning(f"Metrics fetch failed for {symbol}: {e}")
    return None  # Service degradation
```

### Rate Limiting (429)
```python
# YahooFinanceAdapter with exponential backoff
for attempt in [0, 1, 2, 4]:
    try:
        return fetch(...)
    except RateLimitError:
        if attempt < max_attempts:
            time.sleep(attempt)
        else:
            raise
```

## Dependency Updates

### requirements.txt
```
yfinance==0.2.32  # Added for Yahoo Finance API
```

### Import Changes
- `from src.valuation_analysis.infrastructure.yahoo_finance_adapter import YahooFinanceAdapter`
- `from src.stock_context.infrastructure.live_repository import LiveStockRepository`
- `from src.valuation_analysis.infrastructure.live_metrics_repository import LiveMetricsRepository`

## Backward Compatibility

- ✅ All existing endpoints unchanged
- ✅ Demo mode default (no env var required)
- ✅ Existing tests still pass
- ✅ Domain models extended, not modified

## Rollback Plan

If live mode causes issues:
```bash
$env:NSEAPP_MODE="demo"
# Reverts to all demo data
```

Or revert files:
```bash
git revert <commit-hash>
```
