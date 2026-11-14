# Capability: api-dependency-injection

**Constitution**: plan.md §3.1, ADR-1

---

## ADDED Requirements

### Requirement: get_stock_query_service() is a FastAPI dependency providing StockQueryService

A module-level function `get_stock_query_service()` SHALL exist and MUST be usable as a
FastAPI dependency via `Depends(get_stock_query_service)` in route handler signatures. The
function MUST return a fully wired `StockQueryService` instance. The mode of wiring (demo vs
live) MUST be determined by reading the `NSEAPP_MODE` environment variable at call time, not
at module import time, so that the mode can be changed between test runs without reloading
the module.

#### Scenario: Dependency is resolved via Depends in a route handler

- WHEN a route handler is defined as `def get_stock(service: StockQueryService = Depends(get_stock_query_service))`
- THEN FastAPI successfully injects a `StockQueryService` instance on each request
- THEN the injected instance is not `None`

#### Scenario: Dependency reads NSEAPP_MODE at call time not at import time

- WHEN the module containing `get_stock_query_service` is imported with `NSEAPP_MODE` unset
- AND the environment variable is subsequently set to `"demo"` before a request is made
- THEN the dependency returns a demo-wired `StockQueryService` for that request

#### Scenario: Dependency returns the correct concrete type

- WHEN `get_stock_query_service()` is called directly in a test
- THEN the return value is an instance of `StockQueryService`
- THEN the instance has a callable `query` method

---

### Requirement: NSEAPP_MODE=demo wires in-memory repositories pre-seeded with demo data

When `NSEAPP_MODE` is `"demo"` (or is not set), `get_stock_query_service` MUST return a
`StockQueryService` wired with a `FakeStockRepository` pre-seeded with exactly 8 NSE demo
stocks: `SBIN`, `TCS`, `INFY`, `RELIANCE`, `HDFCBANK`, `WIPRO`, `BAJFINANCE`, and `MARUTI`.
It MUST also be wired with an `InMemoryMetricsRepository` pre-seeded with corresponding demo
metrics for each of those 8 tickers. The `ValuationService` used MUST be from
`valuation_context` and MUST be configured with `NormalValuationStrategy`. `NSEAPP_MODE`
MUST default to `"demo"` when the environment variable is absent.

#### Scenario: All 8 demo tickers are queryable in demo mode

- WHEN NSEAPP_MODE=demo (or unset) and `service.query(ticker)` is called for each of SBIN, TCS, INFY, RELIANCE, HDFCBANK, WIPRO, BAJFINANCE, MARUTI
- THEN each call returns a `StockQueryResult` without raising `StockNotFoundError`
- THEN `result.stock.ticker` equals the queried ticker symbol

#### Scenario: Unset NSEAPP_MODE defaults to demo mode

- WHEN the `NSEAPP_MODE` environment variable is not set
- THEN `get_stock_query_service()` returns a demo-wired service (same as NSEAPP_MODE=demo)
- THEN querying any of the 8 demo tickers succeeds

#### Scenario: Demo wiring uses NormalValuationStrategy

- WHEN NSEAPP_MODE=demo and `service.query("TCS")` is called
- THEN `result.valuation` is a non-None `ValuationAssessment`
- THEN no `MetricsNotFoundError` is raised (demo metrics are pre-seeded for all 8 tickers)

#### Scenario: FakeStockRepository contains exactly the 8 expected tickers

- WHEN the `FakeStockRepository` is instantiated as part of demo wiring
- THEN calling `find_by_ticker` for each of the 8 demo tickers returns a non-None `Stock`
- THEN calling `find_by_ticker("UNKNOWN")` returns `None`

---

### Requirement: NSEAPP_MODE=live returns a StockQueryService stub (live infra pending)

In Phase 0, live infrastructure (MongoDB, InfluxDB, Yahoo Finance adapter) is not yet
implemented. When `NSEAPP_MODE=live` is set, `get_stock_query_service` MUST raise
`NotImplementedError` with a message that references the pending stories required for live
mode (Story-1.2, Story-2.2, Story-2.6). This behaviour signals clearly to operators that
live mode is not yet available, rather than silently returning a partially wired or broken
service.

#### Scenario: NSEAPP_MODE=live raises NotImplementedError

- WHEN NSEAPP_MODE=live and `get_stock_query_service()` is called
- THEN `NotImplementedError` is raised
- THEN the exception message references at least one of: Story-1.2, Story-2.2, Story-2.6

#### Scenario: NotImplementedError message is operator-readable

- WHEN NSEAPP_MODE=live raises `NotImplementedError`
- THEN `str(exception)` contains a human-readable explanation (not just a generic message)
- THEN the message does not expose a Python traceback or internal module paths

#### Scenario: Live mode does not silently return a broken service

- WHEN NSEAPP_MODE=live and `get_stock_query_service()` is called
- THEN the function raises an exception rather than returning a `StockQueryService` instance
- THEN no partial or misconfigured service object is returned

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
