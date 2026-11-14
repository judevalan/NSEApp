# Capability: api-dependency-injection

## MODIFIED Requirements

### Requirement: NSEAPP_MODE defaults to live

When `NSEAPP_MODE` is not set, dependency wiring SHALL default to `live` (real-time data
via the Yahoo Finance client). `demo` remains available for offline testing and MUST be
selected explicitly by setting `NSEAPP_MODE=demo`.

#### Scenario: Unset NSEAPP_MODE wires live repositories

- **WHEN** `NSEAPP_MODE` is not set and `get_stock_query_service()` is called with the
  singletons cleared
- **THEN** the stock repository is a live repository and the metrics repository is a live
  repository backed by the Yahoo Finance client

### Requirement: get_stock_query_service re-resolves mode per invocation

Dependency factories SHALL read `NSEAPP_MODE` at call time (not module import time). The
modules MUST clear their cached singletons when the mode changes between resolutions so
that tests can switch `NSEAPP_MODE` without reloading modules.

#### Scenario: Mode switch between calls is honored

- **WHEN** a dependency factory is first called with `NSEAPP_MODE=demo` and then with
  `NSEAPP_MODE=live`
- **THEN** the second call returns a live-wired service (not the cached demo instance)
- **THEN** the second service uses live repositories

### Requirement: DI imports only the canonical valuation context

The dependency module SHALL reference the `MetricsRepository` ABC and its adapters from
`src.valuation_context` only. It MUST NOT import `MongoMetricsRepository`,
`FakeMetricsRepository`, or any other symbol from `src.valuation_analysis`. All unused
imports SHALL be removed.

#### Scenario: No valuation_analysis imports exist in the dependency module

- **WHEN** the dependency module source is statically analysed
- **THEN** no line references `src.valuation_analysis`
- **THEN** importing the module succeeds without error

### Requirement: Live repositories do not import from the API layer

Infrastructure code in `src/stock_context` and `src/valuation_context` SHALL NOT import
modules from `src.api`. Ticker seed/catalog data used by repositories SHALL live in a
shared, layer-friendly location.

#### Scenario: stock_context infrastructure imports cleanly

- **WHEN** `src.stock_context.infrastructure.live_repository` is imported
- **THEN** no import references `src.api`
- **THEN** the module imports without error