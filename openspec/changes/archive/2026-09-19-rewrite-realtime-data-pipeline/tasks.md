## 1. Yahoo Finance Live Client (ACL)

- [x] 1.1 Implement YahooFinanceClient with cookie+crumb session handshake and quoteSummary fetching
- [x] 1.2 Add chart-endpoint fallback for real-time price and price-only degradation
- [x] 1.3 Add exponential-backoff retry (3 attempts, 1s/2s) and TTL result cache (300s)
- [x] 1.4 Add unit tests for YahooFinanceClient with mocked HTTP (success, partial, fallback, all-fail, cache-hit)
- [x] 1.5 Migrate LiveMetricsRepository and LiveStockRepository to use YahooFinanceClient (no yfinance imports)

## 2. Valuation Consolidation

- [x] 2.1 Delete src/valuation_analysis package and its test directory
- [x] 2.2 Remove valuation_analysis imports from all production and test modules
- [x] 2.3 Verify canonical valuation_context.MetricsRepository ABC is used by all adapters (Live, Caching, Influx, InMemory)
- [x] 2.4 Add consolidation parity tests asserting a single canonical strategy contract (strict all-four thresholds)

## 3. Ticker Catalog & API Fixes

- [x] 3.1 Define TickerListResponse in src/api/models.py (items, total, page, page_size, total_pages)
- [x] 3.2 Rewrite src/api/ticker_catalog.py to serve seeded catalog offline-first with deterministic case-insensitive ranking
- [x] 3.3 Fix GET /api/tickers and GET /api/tickers/search routes to use the new catalog and TickerListResponse
- [x] 3.4 Add data_freshness (metrics age, last_updated) surfacing to GET /api/stocks/{ticker} responses
- [x] 3.5 Add unit/integration tests for ticker list/search (incl. offline, ranking, empty query)

## 4. Dependency Injection & Layer Cleanup

- [x] 4.1 Make NSEAPP_MODE default to live and re-resolve mode per invocation (clear singletons on mode change)
- [x] 4.2 Remove dead imports (MongoMetricsRepository) and all src.valuation_analysis references from dependencies.py
- [x] 4.3 Move ticker seed data out of src.api into a shared, layer-friendly module
- [x] 4.4 Remove src.api imports from src/stock_context infrastructure (live_repository)
- [x] 4.5 Update health endpoint to probe the chart endpoint (not yfinance quoteSummary)

## 5. Spec Updates & Validation

- [x] 5.1 Fill in Purpose headers for capability specs touched by this change (no TBD placeholders)
- [x] 5.2 Update stock-query-service and financial-metrics spec wording if live pipeline changes the contract
- [x] 5.3 Run full test suite and fix regressions; smoke-test live query("SBIN") and uvicorn endpoints