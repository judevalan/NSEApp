## Why

NSEApp does not deliver its core product promise: real-time NSE stock data. The live Yahoo
Finance path is broken end-to-end — the `yfinance` library's `.info` call hits Yahoo's
`quoteSummary` endpoint which returns `429 Too Many Requests` / `401 Invalid Crumb` from
this environment, so `get_stock_query_service().query("SBIN")` returns nothing. Ticker
discovery is also broken: `TickerListResponse` is referenced by `ticker_catalog.py` but
never defined, so `/api/tickers` and `/api/tickers/search` crash at import time. The
codebase additionally carries two parallel valuation bounded contexts
(`valuation_analysis` and `valuation_context`) with diverging logic, dead imports, and a
layer violation where infrastructure imports from the API layer. The result: only a
handful of cached demo tickers are ever returned, and those are inconsistent.

## What Changes

- **BREAKING** — Replace the `yfinance` live path in the Yahoo Finance ACL with a
  self-contained REST client: cookie+crumb session handshake, scoped `quoteSummary`
  module fetch, and the `v8/finance/chart` endpoint as a fast price fallback. No
  `yfinance` imports remain in the live data path.
- **BREAKING** — Consolidate to a single canonical valuation bounded context
  (`src/valuation_context`); delete the dead `src/valuation_analysis` package and its
  tests; reconcile the two conflicting valuation strategies into the strict
  all-four-threshold contract.
- Fix `TickerListResponse` and /api/tickers, /api/tickers/search so ticker discovery
  returns the seeded catalog reliably (offline-safe, MongoDB optional).
- Fix `GET /api/stocks/{ticker}` to return live market price + metrics with
  `data_freshness`/`last_updated` and graceful degradation.
- Fix dependency wiring: live mode is the default (`NSEAPP_MODE=live`), dead `MongoMetricsRepository`
  import removed, API-layer import removed from `stock_context` infrastructure,
  singleton repos cache-busted per test.
- Update the OpenSpec delta spec suite so specs describe the actual (fixed) behaviour with
  no `TBD` placeholders in the touched capabilities.

## Capabilities

### New Capabilities
<!-- No new capability names — the live pipeline fits existing capability specs. -->

### Modified Capabilities
- `yahoo-finance-acl`: Live client rewritten as a direct REST client (cookie/crumb +
  quoteSummary + chart fallback); no `yfinance` dependency; partial-data confidence and
  TTL caching retained.
- `rest-api-endpoint`: Adds contracts for `GET /api/tickers` and
  `GET /api/tickers/search` (`TickerListResponse`), and `data_freshness`/live price in
  `GET /api/stocks/{ticker}` responses.
- `ticker-catalog`: Search and list MUST work from the local seed catalog even when
  MongoDB is unavailable; response models are defined and importable.
- `api-dependency-injection`: Live is the default mode; single canonical valuation
  context wired; no dead imports; per-process re-resolution for test isolation.
- `valuation-strategy`: Canonical strict all-four-threshold contract in the consolidated
  `valuation_context`; the duplicate `valuation_analysis` contract is removed.

## Impact

- **Code**: `src/valuation_analysis/**` deleted; `src/valuation_context/**` canonical;
  `src/stock_context/infrastructure/live_repository.py` de-couples from `src.api`;
  `src/api/ticker_catalog.py`, `src/api/models.py`, `src/api/routes.py`,
  `src/api/dependencies.py`, `src/stock_context/infrastructure/yahoo*.py` rewritten.
- **Dependencies**: `yfinance` removed from runtime usage (kept in requirements only if
  still referenced elsewhere); `requests` becomes the live-data transport.
- **Tests**: `tests/unit/valuation_analysis/**` removed; new tests for the Yahoo REST
  client (mocked), ticker list/search contract, and consolidation parity; existing 963
  tests either pass unchanged or are migrated.
- **Specs**: delta spec files under this change for the five modified capabilities.