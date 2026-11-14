# Capability: yahoo-finance-acl

## MODIFIED Requirements

### Requirement: YahooFinanceClient fetches live data via a managed Yahoo session

The system SHALL provide a `YahooFinanceClient` (the anti-corruption layer) that accepts
a ticker symbol and returns domain value objects (`PERatio`, `PBRatio`,
`PriceToCashFlow`, `EPS`, `Debt`) plus a real-time market price. The client MUST manage a
Yahoo Finance session: it SHALL obtain a cookie, fetch a crumb from
`/v1/test/getcrumb`, and reuse that authenticated session for subsequent `quoteSummary`
requests. The client MUST NOT import or use the third-party `yfinance` library.

#### Scenario: quoteSummary returns full metrics through an authenticated session

- **WHEN** `YahooFinanceClient.fetch_metrics("SBIN.NS")` is called after the session
  obtains a cookie and crumb
- **THEN** the returned object carries typed value objects for P/E, P/B, P/CF, EPS, and
  debt
- **THEN** no `yfinance` module is imported during the fetch

#### Scenario: Chart endpoint supplies real-time price

- **WHEN** the client fetches a ticker for which `quoteSummary` is rejected
- **THEN** the client falls back to `v8/finance/chart` for the current market price and
  derives available metrics from the chart meta
- **THEN** the result carries a confidence score below `1.0` when metrics are missing

#### Scenario: Partial data is surfaced with a confidence score

- **WHEN** Yahoo returns data missing P/CF but with P/E, P/B, EPS, and debt present
- **THEN** the result is returned with a confidence score reflecting the missing field
- **THEN** the missing field is exposed in the result's `missing_fields` list

## ADDED Requirements

### Requirement: YahooFinanceClient retries transient failures with backoff and degrades to fallback

The client MUST retry transient HTTP failures (5xx, 429, timeouts) up to three total
attempts with exponential backoff (1s, 2s). After retries are exhausted for
`quoteSummary`, the client MUST attempt the chart fallback before returning a degraded
result. It MUST NOT raise an unhandled exception to the caller in any failure path;
instead it returns a result with `metrics=None` and `confidence=0`.

#### Scenario: quoteSummary exhausted then chart success returns price-only result

- **WHEN** `quoteSummary` fails three times and the chart fallback succeeds
- **THEN** the result contains real-time price data and `confidence` is greater than `0`
- **THEN** `missing_fields` includes the metrics that could not be computed

#### Scenario: All endpoints fail returns degraded result, not an exception

- **WHEN** both `quoteSummary` and the chart fallback fail
- **THEN** the result has `metrics=None` and `confidence=0`
- **THEN** no exception propagates to the caller

### Requirement: YahooFinanceClient caches results with a TTL

The client SHALL cache successful and degraded fetch results keyed by normalized ticker
symbol with a configurable TTL (default 300 seconds). Within the TTL, repeated fetches
for the same ticker MUST return the cached result without a new HTTP request.

#### Scenario: Second fetch within TTL does not hit the network

- **WHEN** `fetch_metrics("TCS.NS")` succeeds and is called again within the TTL
- **THEN** the second call returns the cached result
- **THEN** no additional HTTP request is issued for the second call