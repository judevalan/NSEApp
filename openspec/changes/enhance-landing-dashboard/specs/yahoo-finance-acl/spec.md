## ADDED Requirements

### Requirement: YahooFinanceClient fetches index quotes via chart metadata

The system SHALL provide a `YahooFinanceClient.fetch_index_quote(symbol)` method that accepts a ticker symbol (e.g. `^NSEI`) and returns a `QuoteResult` (or `None`) derived from the Yahoo Finance `v8/finance/chart` endpoint. The client MUST NOT import or use the third-party `yfinance` library. The client MUST manage a Yahoo Finance session (cookie + crumb) just as `fetch_quote` does, reusing the same authenticated session. The client MUST NOT raise an exception on failure: it returns `None` when the chart endpoint yields no useable meta/price data, and returns a degraded `QuoteResult` with `confidence` > 0 when at least a price is available. The client MUST cache index quote results with a configurable TTL (default 60 seconds), within which repeated fetches for the same symbol MUST return the cached result without a new HTTP request. Index quotes SHALL NOT include sector or industry (those are not available from the chart endpoint); `values.sector` and `values.industry` MUST be `None` for index results.

#### Scenario: Index quote fetch succeeds with price

- **WHEN** `YahooFinanceClient.fetch_index_quote("^NSEI")` is called after the session obtains a cookie and crumb
- **THEN** the returned `QuoteResult` carries a `values.price` populated from `meta.regularMarketPrice`
- **THEN** `values.sector` and `values.industry` are `None`
- **THEN** `values.currency` is `"INR"` (or whatever the meta supplies)
- **THEN** no `yfinance` module is imported during the fetch

#### Scenario: Index quote fetch degrades to None

- **WHEN** `YahooFinanceClient.fetch_index_quote("^INDIAVIX")` is called and the chart endpoint returns no `meta` or `regularMarketPrice`
- **THEN** the result is `None`
- **THEN** no exception propagates to the caller
- **THEN** the caller records a warning and continues with a degraded response

#### Scenario: Index quote TTL cache

- **WHEN** `fetch_index_quote("^NSEI")` succeeds and is called again within the TTL (default 60s)
- **THEN** the second call returns the cached result without a new HTTP request
- **THEN** the cached result has `cached: True` set

### Requirement: Index quote never raises, always returns QuoteResult or None

The client MUST implement `fetch_index_quote` such that it never raises an unhandled exception. Every failure path (crumb failure, 404, 500, timeout, parse error) MUST result in either a valid `QuoteResult` with degraded data or `None`. In no case shall an exception bubble up to the caller.

#### Scenario: All failure paths return None or degraded result

- **WHEN** the crumb handshake fails, or the chart endpoint returns 404/500, or the JSON parse fails, or `meta.regularMarketPrice` is absent
- **THEN** the method returns `None`
- **THEN** no exception is raised
- **THEN** the caller may log a warning but must not crash
