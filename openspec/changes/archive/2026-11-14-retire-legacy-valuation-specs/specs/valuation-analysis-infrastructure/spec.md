## REMOVED Requirements

### Requirement: InfluxDBMetricsRepository is a documented stub pending Story-2.2

**Reason**: The stub was never implemented and the class no longer exists in
`src/`. Persisting metrics to InfluxDB is not current behaviour, so specifying
a stub overstates the implementation.

**Migration**: No replacement. If time-series persistence is reintroduced, add a
new requirement to `metrics-repository` describing the real implementation.

### Requirement: YahooFinanceAdapter translates yfinance data to valuation_analysis domain objects

**Reason**: `YahooFinanceAdapter` was removed in the valuation rewrite. Data
fetching and translation now live in `YahooFinanceClient`, specified by the
`yahoo-finance-acl` capability.

**Migration**: Use `yahoo-finance-acl` requirement
"YahooFinanceClient fetches live data via a managed Yahoo session".

### Requirement: YahooFinanceAdapter retries on transient failures with exponential backoff

**Reason**: Superseded by `yahoo-finance-acl` requirement
"YahooFinanceClient retries transient failures with backoff and degrades to
fallback", which describes the current client.

**Migration**: Use `yahoo-finance-acl`.

### Requirement: YahooFinanceAdapter raises MetricsFetchError on invalid or missing data

**Reason**: The current client and live repository handle invalid or missing
data by returning `None` and logging, with `MetricsFetchError` raised at the
repository/service boundary. The old adapter contract no longer exists.

**Migration**: Use `yahoo-finance-acl` for fetch behaviour and
`valuation-context-errors` for the `MetricsFetchError` contract.
