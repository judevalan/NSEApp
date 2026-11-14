# api-dependency-injection Specification

## Purpose
Defines how the API layer wires bound-context services (stock, valuation, news) together
at runtime, so route handlers receive fully constructed dependencies via FastAPI's
`Depends(...)`. Mode (demo vs live) is resolved per invocation from `NSEAPP_MODE`,
defaulting to live, with cached singletons cleared when the mode changes.
## Requirements

### Requirement: get_stock_query_service re-resolves mode per invocation

A module-level function `get_stock_query_service()` SHALL exist and MUST be usable as a
FastAPI dependency via `Depends(get_stock_query_service)` in route handler signatures. The
function MUST return a fully wired `StockQueryService` instance. Dependency factories SHALL
read `NSEAPP_MODE` at call time (not module import time), so that the mode can be changed
between test runs without reloading the module. The modules MUST clear their cached
singletons when the mode changes between resolutions so that tests can switch `NSEAPP_MODE`
without reloading modules.

#### Scenario: Dependency is resolved via Depends in a route handler

- WHEN a route handler is defined as `def get_stock(service: StockQueryService = Depends(get_stock_query_service))`
- THEN FastAPI successfully injects a `StockQueryService` instance on each request
- THEN the injected instance is not `None`

#### Scenario: Dependency reads NSEAPP_MODE at call time not at import time

- WHEN the module containing `get_stock_query_service` is imported with `NSEAPP_MODE` unset
- AND the environment variable is subsequently set to `"demo"` before a request is made
- THEN the dependency returns a demo-wired `StockQueryService` for that request

#### Scenario: Mode switch between calls is honored

- WHEN a dependency factory is first called with `NSEAPP_MODE=demo` and then with `NSEAPP_MODE=live`
- THEN the second call returns a live-wired service (not the cached demo instance)
- THEN the second service uses live repositories

#### Scenario: Dependency returns the correct concrete type

- WHEN `get_stock_query_service()` is called directly in a test
- THEN the return value is an instance of `StockQueryService`
- THEN the instance has a callable `query` method

---

### Requirement: NSEAPP_MODE defaults to live

When `NSEAPP_MODE` is not set, dependency wiring SHALL default to `live` (real-time data
via the Yahoo Finance client). `demo` remains available for offline testing and MUST be
selected explicitly by setting `NSEAPP_MODE=demo`.

When `NSEAPP_MODE=demo`, `get_stock_query_service` MUST return a `StockQueryService` wired
with a `FakeStockRepository` pre-seeded with exactly 8 NSE demo stocks: `SBIN`, `TCS`,
`INFY`, `RELIANCE`, `HDFCBANK`, `WIPRO`, `BAJFINANCE`, and `MARUTI`. It MUST also be wired
with an `InMemoryMetricsRepository` pre-seeded with corresponding demo metrics for each of
those 8 tickers. The `ValuationService` used MUST be from `valuation_context` and MUST be
configured with `FundamentalValuationStrategy`, the single production strategy.

#### Scenario: Unset NSEAPP_MODE wires live repositories

- WHEN `NSEAPP_MODE` is not set and `get_stock_query_service()` is called with the singletons cleared
- THEN the stock repository is a live repository and the metrics repository is a live repository backed by the Yahoo Finance client

#### Scenario: All 8 demo tickers are queryable in demo mode

- WHEN NSEAPP_MODE=demo and `service.query(ticker)` is called for each of SBIN, TCS, INFY, RELIANCE, HDFCBANK, WIPRO, BAJFINANCE, MARUTI
- THEN each call returns a `StockQueryResult` without raising `StockNotFoundError`
- THEN `result.stock.ticker` equals the queried ticker symbol

#### Scenario: Demo wiring uses the composite strategy

- WHEN NSEAPP_MODE=demo and `service.query("TCS")` is called
- THEN `result.valuation` is a non-None `ValuationAssessment`
- THEN no `MetricsNotFoundError` is raised (demo metrics are pre-seeded for all 8 tickers)

#### Scenario: FakeStockRepository contains exactly the 8 expected tickers

- WHEN the `FakeStockRepository` is instantiated as part of demo wiring
- THEN calling `find_by_ticker` for each of the 8 demo tickers returns a non-None `Stock`
- THEN calling `find_by_ticker("UNKNOWN")` returns `None`

---

### Requirement: NSEAPP_MODE=live wires live repositories with Yahoo Finance integration

When `NSEAPP_MODE=live` is set, `get_stock_query_service` MUST return a
`StockQueryService` wired with a `LiveStockRepository` and `LiveMetricsRepository`
that fetch real-time data from Yahoo Finance. The live repositories MUST:
- Auto-append .NS suffix for NSE tickers
- Implement exponential backoff retry for rate limiting
- Return None gracefully when data is unavailable
- Cache results to avoid duplicate API calls

#### Scenario: NSEAPP_MODE=live wires live repositories

- WHEN NSEAPP_MODE=live and `get_stock_query_service()` is called
- THEN the returned service uses `LiveStockRepository` for stock metadata
- THEN the returned service uses `LiveMetricsRepository` for financial metrics
- THEN no `NotImplementedError` is raised

#### Scenario: Live mode fetches real data from Yahoo Finance

- WHEN NSEAPP_MODE=live and `service.query("SBIN")` is called
- THEN real stock metadata is fetched from Yahoo Finance
- THEN real financial metrics are fetched from Yahoo Finance
- THEN the response contains live data (not demo data)

#### Scenario: Live mode gracefully handles API failures

- WHEN NSEAPP_MODE=live and Yahoo Finance returns an error
- THEN the service returns partial data with warnings
- THEN no unhandled exception is raised to the client

---

### Requirement: Dependency can be overridden in tests via app.dependency_overrides

FastAPI's `app.dependency_overrides` mechanism MUST be usable to replace
`get_stock_query_service` with a test-controlled factory in integration tests. Tests MUST be
able to inject a pre-seeded `StockQueryService` (or a mock) without setting environment
variables or starting any real database or external service. After each test the override
MUST be cleared so that test isolation is maintained.

#### Scenario: dependency_overrides injects a custom service into the endpoint

- WHEN `app.dependency_overrides[get_stock_query_service]` is set to a lambda returning a pre-seeded test service
- AND `GET /api/stocks/TESTCO` is requested via `TestClient`
- THEN the route handler uses the injected test service (not the real one)
- THEN the response reflects data from the injected service

#### Scenario: Clearing dependency_overrides restores normal behaviour

- WHEN `app.dependency_overrides` is cleared after a test
- THEN a subsequent request to `GET /api/stocks/SBIN` uses the real `get_stock_query_service`
- THEN no bleed-over from the previous test's override occurs

#### Scenario: Integration tests require no real database or external network

- WHEN the full integration test suite runs with dependency_overrides in place
- THEN no connection to MongoDB, InfluxDB, Redis, or Yahoo Finance is attempted
- THEN all tests pass in an environment with no external services available

---

### Requirement: DI imports only the canonical valuation context

The dependency module SHALL reference the `MetricsRepository` ABC and its adapters from
`src.valuation_context` only. It MUST NOT import `MongoMetricsRepository`,
`FakeMetricsRepository`, or any other symbol from `src.valuation_analysis`. All unused
imports SHALL be removed.

The dependency module SHALL additionally wire the valuation model's new collaborators from
`src.valuation_context` only, and only from there: the `PeerGroupResolver` and its
infrastructure adapter, the `MarketEnvironmentProvider` and its infrastructure adapter, the
`SectorProfileRegistry`, and the `FundamentalValuationStrategy`. Every one of these MUST be
imported from `src.valuation_context` (or `src.valuation_context.infrastructure`) and MUST
NOT be imported from any other layer, so that the domain stays free of I/O and the API layer
stays free of valuation logic. Each new provider MUST be overridable via
`app.dependency_overrides` in the same way as the existing providers, and each MUST be
constructed once and reused so that the peer and environment caches are effective across
requests.

#### Scenario: No valuation_analysis imports exist in the dependency module

- WHEN the dependency module source is statically analysed
- THEN no line references `src.valuation_analysis`
- THEN importing the module succeeds without error

#### Scenario: New valuation collaborators are wired from the canonical context

- WHEN the dependency module is inspected
- THEN the peer group resolver, market environment provider, sector profile registry, and
  valuation strategy are all imported from `src.valuation_context`
- THEN no line imports them from `src.api`, `src.clients`, or any other layer

#### Scenario: The domain layer remains free of infrastructure imports

- WHEN the valuation domain modules are statically analysed
- THEN no domain module imports a `PeerGroupResolver` implementation, a
  `MarketEnvironmentProvider` implementation, or the `YahooFinanceClient`

#### Scenario: Providers are constructed once and reused

- WHEN two requests are served
- THEN the peer group resolver instance is the same for both
- THEN the market environment provider instance is the same for both
- THEN their internal caches are therefore effective across requests

#### Scenario: New providers are overridable in tests

- WHEN a test sets `app.dependency_overrides` for the peer group resolver with a fake
- THEN the overridden resolver is used for the request
- THEN no real peer resolution is performed

---

### Requirement: Live repositories do not import from the API layer

Infrastructure code in `src/stock_context` and `src/valuation_context` SHALL NOT import
modules from `src.api`. Ticker seed/catalog data used by repositories SHALL live in a
shared, layer-friendly location.

The new valuation infrastructure adapters — the peer group resolver and the market
environment provider — SHALL additionally satisfy the existing constraint in the opposite
direction: they MUST import the shared `YahooFinanceClient` from `src.clients` and the ticker
catalog from `src.catalog`, and MUST NOT import from `src.api`. Peer resolution in particular
depends on the bundled ticker catalog, so the adapter MUST reference `src.catalog.ticker_seed`
directly rather than the `src.api.ticker_seed` re-export.

#### Scenario: stock_context infrastructure imports cleanly

- WHEN `src.stock_context.infrastructure.live_repository` is imported
- THEN no import references `src.api`
- THEN the module imports without error

#### Scenario: Peer group resolver imports cleanly

- WHEN `src.valuation_context.infrastructure.peer_group_resolver` is imported
- THEN no import references `src.api`
- THEN the ticker catalog is imported from `src.catalog.ticker_seed`
- THEN the Yahoo client is imported from `src.clients.yahoo_finance`

#### Scenario: Market environment provider imports cleanly

- WHEN `src.valuation_context.infrastructure.market_environment_provider` is imported
- THEN no import references `src.api`
- THEN the Yahoo client is imported from `src.clients.yahoo_finance`

---

### Requirement: Application boots and serves when optional stores are absent

Dependency wiring SHALL construct store-backed repositories lazily and MUST NOT fail
application startup when MongoDB, Redis, or InfluxDB are absent or unreachable. The
ticker catalog, demo-mode wiring, and health endpoints MUST remain fully functional
without any external store, and any store failure MUST surface as a warning or a
dependency status rather than an unhandled startup exception.

#### Scenario: Startup succeeds with no stores configured

- **WHEN** the application starts with no MongoDB, Redis, or InfluxDB URLs configured
- **THEN** startup completes without raising
- **THEN** `GET /api/tickers` returns HTTP 200 from the seeded catalog

#### Scenario: Unreachable store does not crash startup

- **WHEN** a configured MongoDB URL is unreachable at startup
- **THEN** the application still starts
- **THEN** endpoints that do not require MongoDB continue to serve

#### Scenario: Store availability is observable

- **WHEN** a store is absent or unreachable
- **THEN** the health dependency breakdown reflects its state as `not_configured` or `unavailable`
- **THEN** no unhandled exception propagates to the client

---

### Requirement: Store connection settings come from the environment contract

Repository wiring SHALL read MongoDB, Redis, and InfluxDB connection settings from the
environment contract (`MONGODB_URI`, `REDIS_URL`, `INFLUXDB_URL`, `INFLUXDB_ORG`,
`INFLUXDB_BUCKET`) rather than from hardcoded localhost defaults in code. When a setting
is absent, the corresponding client MUST be treated as not configured.

#### Scenario: MongoDB URI is read from configuration

- **WHEN** `MONGODB_URI` is set to a reachable cluster URI
- **THEN** the wired repository uses that URI
- **THEN** no hardcoded `localhost` MongoDB address overrides it

#### Scenario: Absent Redis URL means no cache client

- **WHEN** `REDIS_URL` is unset
- **THEN** the application does not attempt to connect to a default localhost Redis
- **THEN** requests still succeed without caching
