## MODIFIED Requirements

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
