## Context

NSEApp is a FastAPI monolith with three bounded contexts (`stock_context`,
`valuation_context`, `news_context`) plus a legacy `valuation_analysis` package that
duplicates ~15 classes. The live data path relies on `yfinance`'s `Ticker.info`, which
internally calls Yahoo's `quoteSummary` endpoint. In this environment that endpoint
returns `429 Too Many Requests` and `401 Invalid Crumb` because `yfinance 0.2.32` does
not manage the Yahoo cookie/crumb handshake. Verified working endpoints:
`GET query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1d&range=1d` (200, 0.4s,
real-time price) and `quoteSummary` after a `fc.yahoo.com` cookie +
`v1/test/getcrumb` handshake (200, full metrics). The app therefore effectively serves
only 8 hardcoded demo stocks; ticker search/list crashes on an undefined
`TickerListResponse`, and a `valuation_analysis`-scoped `MetricsRepository` type hint
masks the real implementation behind an ABC from the wrong package.

## Goals / Non-Goals

**Goals:**
- Deliver real-time NSE stock data (price + P/E, P/B, P/CF, EPS, debt) for any ticker
  through `GET /api/stocks/{ticker}`.
- Make ticker discovery (`/api/tickers`, `/api/tickers/search`) work reliably from the
  seeded catalog with optional MongoDB.
- Consolidate valuation into one canonical bounded context with one strict strategy.
- Clean DI: live default, no dead imports, no layer violations, test isolation.
- Keep the OpenSpec suite honest (no TBD placeholders in touched capabilities).

**Non-Goals:**
- No MongoDB/InfluxDB/Redis setup in this change (persistence remains optional/graceful).
- No news pipeline changes (kept as-is: Yahoo news repo with in-memory cache).
- No new auth/watchlist/alert features.
- No load-testing or CI pipeline work.

## Decisions

### D1 — Replace yfinance with a direct REST client in the ACL
The new `YahooFinanceClient` (in `valuation_context/infrastructure`) implements the
cookie+crumb handshake once per session, then fetches `quoteSummary` modules
(`summaryDetail`, `financialData`, `defaultKeyStatistics`) with the crumb. If
`quoteSummary` is rejected, it falls back to the `v8/finance/chart` endpoint for
real-time price and degrades gracefully with a confidence score. `yfinance` is no longer
imported by the live path.
- **Why over yfinance**: yfinance's `.info` makes ~6 chained requests and has broken
  crumb handling; the REST client is a single authenticated request set with full control
  over retries, TTL cache, and fallback.
- **Alternative considered**: upgrading `yfinance` to latest — still relies on the same
  `quoteSummary` endpoint and an opaque cookie layer; rejected for control.

### D2 — Single canonical valuation context (`src/valuation_context`)
Delete `src/valuation_analysis` and its tests. The canonical `MetricsRepository` ABC
(save / get_latest / get_timeseries) lives in `valuation_context/repository.py`; all
adapters (`LiveMetricsRepository`, `CachingMetricsRepository`, `InfluxDBMetricsRepository`,
`InMemoryMetricsRepository`) implement that ABC. `valuation_context.domain` becomes the
single source of truth.
- **Why over keeping both**: the strict all-four-threshold contract already exists in
  `valuation_context` and matches the refined strategy doc; `valuation_analysis` is dead
  at runtime but kept 2,100+ lines of tests frozen in a parallel contract.

### D3 — Canonical strict valuation contract
`NormalValuationStrategy` requires ALL of P/E < 15, P/B < 1.0, P/CF < 5.0, debt below the
high-leverage threshold for `UNDERVALUED`; confidence = aligned/total; negative EPS and
extreme-debt edge cases documented. `valuation-strategy` spec updated to this single
contract.

### D4 — TickerCatalog over the local seed catalog with optional Mongo sync
`GET /api/tickers` and `GET /api/tickers/search` are served from a shared ticker catalog
module (200+ entries) by default; MongoDB `tickers` collection is used as a cache when
available. `TickerListResponse`/`TickerSuggestion` are fully defined in `models.py` so the
undefined-import crash is fixed.

### D5 — DI resolves live-first with per-invocation decision
`dependencies.py` reads `NSEAPP_MODE` (default `live`) at call time; `demo` stays for
offline tests. Dead `MongoMetricsRepository` import removed; the `MetricsRepository` type
hint points at the canonical valuation_context ABC; `LiveStockRepository` stops importing
from `src.api` (the ticker seed catalog moves to a shared module).

## Risks / Trade-offs

- [Yahoo cookie/crumb handshake changes or gets blocked] -> chart-endpoint fallback gives
  real-time price; graceful degradation keeps the API alive; all failures become warnings
  with confidence 0.
- [Yahoo 429 under burst (background poller + on-demand)] -> single shared session with
  per-ticker TTL cache, exponential backoff, and a small concurrency lock.
- [Deleting valuation_analysis affects its tests] -> removed together; consolidation parity
  verified by the existing strict-contract test and the migrated DI tests.
- [P/CF is frequently missing from Yahoo quoteSummary] -> derived via priceToFreeCashflow
  with fallback to priceToCashflow, else confidence penalty (graceful).

## Migration Plan

1. Add spec deltas + tasks (this change).
2. Implement YahooFinanceClient (unit-tested with mocked HTTP).
3. Consolidate valuation_context (remove valuation_analysis, unify repository ABC + imports).
4. Fix ticker catalog/models/routes.
5. Fix DI + layer violation.
6. Run full test suite; smoke-test live `query("SBIN")` and `uvicorn` endpoints.
7. Archive change.

## Open Questions

- Keep `yfinance` pinned in `requirements.txt` only because the news adapter still uses
  its search; otherwise it is removed from the runtime path.