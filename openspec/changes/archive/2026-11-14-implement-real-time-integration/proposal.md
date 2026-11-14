# Real-Time Stock Data Integration

## Summary
Implement real-time stock data retrieval from Yahoo Finance via a dual-mode architecture (live/demo) with improved API endpoints and ticker search functionality.

## Why
The NSEApp was operating in demo-only mode with hardcoded static data. Users needed:
1. **Real-time financial metrics** from Yahoo Finance (P/E ratio, P/B ratio, EPS, debt, etc.)
2. **Live stock metadata** (company name, sector, market cap)
3. **Better API discoverability** with search and popular ticker endpoints
4. **Graceful degradation** with demo mode when live data is unavailable

## Motivation
- Investors need current market data for informed decisions
- Static demo data limits platform credibility
- Poor API discoverability made features hard to find
- Environmental configuration enables CI/CD flexibility

## What Changes

### Infrastructure Layer
- **LiveStockRepository**: Fetches stock metadata on-demand from Yahoo Finance
- **LiveMetricsRepository**: Fetches financial metrics on-demand from Yahoo Finance
- **YahooFinanceAdapter**: Anti-corruption layer with exponential backoff retry logic
- **Dual-mode architecture**: `NSEAPP_MODE` env var switches between live and demo

### API Layer
- **GET /api/stocks/{ticker}**: Real-time stock data with optional field filtering
- **GET /api/tickers**: Lists 22 popular NSE stocks
- **GET /api/tickers/search?q=QUERY**: Search stocks by symbol or company name
- **Enhanced Swagger UI**: Comprehensive documentation with examples

### Domain Layer
- **Ticker validation**: Expanded from 1-5 to 1-10 characters (supports HDFCBANK, BAJFINANCE)
- **NewsArticle aggregate**: Foundation for Phase 2 news integration
- **FinancialMetrics aggregate**: Domain representation of stock metrics

## Scope

### In Scope
- Real-time Yahoo Finance data retrieval via new repository implementations
- Demo/live mode switching at dependency injection layer
- 3 new API endpoints with comprehensive documentation
- Ticker validation constraint update
- Integration with existing ValuationService
- Error handling with 404/503 response codes
- Exponential backoff retry for rate limiting

### Out of Scope
- MongoDB integration (news context persistence - Phase 2)
- News article fetching (Phase 2)
- Advanced sentiment analysis
- Rate limiting middleware
- Authentication/authorization

## Approach

1. **Create LiveStockRepository** (`src/stock_context/infrastructure/live_repository.py`)
   - Query yfinance.Ticker() for stock metadata
   - Extract longName, sector, marketCap
   - Implement StockFactory.create() for domain objects
   - Cache results to avoid duplicate API calls

2. **Create LiveMetricsRepository** (`src/valuation_analysis/infrastructure/live_metrics_repository.py`)
   - Query YahooFinanceAdapter for financial metrics
   - Auto-append .NS suffix for NSE tickers
   - Implement exponential backoff retry
   - Graceful error handling with None returns

3. **Refactor Dependency Injection** (`src/api/dependencies.py`)
   - Add `NSEAPP_MODE` environment variable check
   - Wire LiveRepository when mode="live", FakeRepository when mode="demo"
   - Pre-seed demo repositories with 8 popular stocks
   - Lazy-initialize singletons

4. **Add API Endpoints** (`src/api/routes.py`)
   - GET /api/stocks/{ticker} - full stock data
   - GET /api/tickers - popular stocks list
   - GET /api/tickers/search - search by symbol/name

5. **Update Domain Constraints**
   - Expand Ticker validation to 1-10 characters

6. **Create API Models** (`src/api/models.py`)
   - TickerSuggestion for search results

7. **Update Application Metadata** (`main.py`)
   - Version 1.0.0
   - Comprehensive description
   - Example requests

8. **Add YahooFinanceAdapter Dependencies**
   - Update requirements.txt with yfinance==0.2.32

## Risks
- **Yahoo Finance rate limiting**: 429 errors on heavy usage (mitigated with backoff)
- **API outages**: Live mode gracefully degrades with None returns
- **Data quality**: Yahoo Finance may have missing fields (handled with defaults)
- **Ticker symbol changes**: NSE ticker format assumptions may need updates

## Success Criteria
- [x] LiveStockRepository fetches real-time stock data from Yahoo Finance
- [x] LiveMetricsRepository fetches real-time metrics with automatic .NS suffix
- [x] Dual-mode architecture switches correctly via NSEAPP_MODE
- [x] GET /api/stocks/{ticker} returns complete StockResponse with live data
- [x] GET /api/tickers returns 22 popular NSE stocks
- [x] GET /api/tickers/search?q=SB returns correct matches
- [x] Demo mode works without external dependencies
- [x] Ticker validation accepts 1-10 characters
- [x] Error handling returns 404 for unknown tickers, 503 for service errors
- [x] All integration tests pass (demo and live modes)

## Archive Note (2026-11-14)

The implementation shipped long before this change was closed. At archive time
the task list was re-audited against the code: 29 of 39 checkboxes are complete,
and the 10 genuinely open items were moved to
`openspec/changes/harden-live-data-pipeline/`.

The delta specs under `specs/` were merged into the main specs on 2026-10-10 and
are now superseded. This change is archived with `--skip-specs`; the main specs
are intentionally left untouched to avoid duplicate requirements.

