# Implementation Tasks: Real-Time Integration

Status is verified against the codebase on 2026-11-14. Checked items are
implemented (paths are shown as they exist today, after the September 2026
valuation rewrite renamed `src/valuation_analysis/` to `src/valuation_context/`).
Unchecked items were never implemented and have been carried into the
`harden-live-data-pipeline` change.

## Completed Tasks

### Infrastructure Layer
- [x] Create LiveStockRepository (`src/stock_context/infrastructure/live_repository.py`)
  - Implements StockRepository interface
  - Fetches stock metadata from Yahoo Finance
  - Caches results by ticker:exchange key
  - Implements delete() and clear() abstract methods
- [x] Create LiveMetricsRepository (`src/valuation_context/infrastructure/live_metrics_repository.py`)
  - Implements MetricsRepository interface
  - Fetches financial metrics via `YahooFinanceClient`
  - Auto-appends .NS suffix for NSE tickers
  - Graceful error handling with None returns

### Dependency Injection
- [x] Refactor `src/api/dependencies.py`
  - Add NSEAPP_MODE environment variable support
  - Implement live/demo mode switching
  - Wire live repositories for live mode
  - Pre-seed fake repositories with popular stocks for demo mode
  - Create global singletons with lazy initialization
  - Implement get_stock_query_service() orchestrator function

### API Endpoints
- [x] Add GET /api/stocks/{ticker} endpoint
  - Query parameter: exchange (default: NSE)
  - Query parameter: include (optional field filtering, includes `news`)
  - Response: StockResponse with all data
  - Error handling: 404 StockNotFoundError, 503 MetricsFetchError
- [x] Add GET /api/tickers endpoint
  - Returns list of 22 popular NSE stocks
  - Response structure: tickers, count, exchange, note
- [x] Add GET /api/tickers/search?q=QUERY endpoint
  - Query parameter: q (1-10 characters)
  - Search by ticker symbol and company name
  - Case-insensitive matching
  - Response: List[TickerSuggestion]

### API Models & Documentation
- [x] Add TickerSuggestion model to `src/api/models.py`
  - Fields: ticker, company_name
- [x] Update `src/api/routes.py`
  - Comprehensive OpenAPI documentation
  - Example requests and responses
  - Error guidance and feature descriptions
- [x] Update `main.py` metadata
  - Version and description explain real-time data retrieval
  - Metrics explanation and example requests

### Domain Model Updates
- [x] Expand Ticker validation in `src/stock_context/domain/ticker.py`
  - Changed from 1-5 characters to 1-10 characters
  - Allows tickers like HDFCBANK (8 chars), BAJFINANCE (10 chars)

### Dependencies
- [x] Update `requirements.txt`
  - Added yfinance==0.2.32

### Testing
- [x] Verify demo mode (fake repositories, seeded stocks, valuations)
- [x] Verify live mode (live repositories, retry/backoff, fallback)
- [x] Test endpoint functionality (stocks, tickers, search, error codes)

### News Integration (delivered after the original change was opened)
- [x] Implement NewsArticle aggregate (`src/news_context/domain/news_article.py`)
- [x] Create NewsRepository interface (`src/news_context/repository.py`)
- [x] Implement MongoDB-based NewsRepository (`src/news_context/infrastructure/mongo_repository.py`)
- [x] Create in-memory FakeNewsRepository for tests (`src/news_context/infrastructure/fake_repository.py`)
- [x] Fetch news from Yahoo Finance (`src/news_context/infrastructure/yahoo_finance_repository.py`)
- [x] Wire news into the API (`GET /api/stocks/{ticker}?include=news`)

### Performance & Error Handling (implemented subset)
- [x] Add TTL-based cache invalidation to LiveStockRepository (1 hour)
- [x] Implement graceful degradation for partial failures (warnings + `None` returns)
- [x] Add retry for transient errors (exponential backoff in `YahooFinanceClient`)

### Monitoring & Observability (implemented subset)
- [x] Add structured logging for fetch paths
- [x] Add health check endpoints for dependencies (`/health`, `/health/ready`)

### Documentation (implemented subset)
- [x] Document demo vs live mode configuration (README configuration contract)

### OpenSpec Alignment
- [x] Update api-dependency-injection spec (main spec current as of 2026-10-10)
- [x] Update rest-api-endpoint spec (main spec current as of 2026-10-10)
- [x] Complete news-context spec requirements (domain, repositories, service, tests; see `openspec/specs/news-context/`)

## Carried Forward

The following items were open at archive time and are tracked in
`openspec/changes/harden-live-data-pipeline/`:

- Standalone news endpoint (news is only returned inside `/api/stocks/{ticker}`)
- Request deduplication for concurrent live fetch calls
- Cache hit/miss metrics endpoint
- Yahoo Finance rate-limit observability
- Custom exception middleware
- Circuit breaker for Yahoo Finance outages
- Real MongoDB/Redis/InfluxDB health probes (`src/api/health.py` currently returns hard-coded `green`)
- Metrics collection (request count, latency, errors) and observability dashboard
- README API usage guide and example curl/Python requests
- Troubleshooting guide

## Archive Note

The change's delta specs (`api-dependency-injection`, `rest-api-endpoint`) were
already merged into the main specs on 2026-10-10 and are superseded by those
files. The change is therefore archived with `--skip-specs` to avoid
duplicating requirements. No main-spec content is changed by this archive.
