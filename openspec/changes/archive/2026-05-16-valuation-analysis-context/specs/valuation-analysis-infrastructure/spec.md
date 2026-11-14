# Spec: valuation-analysis-infrastructure

**Capability**: `valuation-analysis-infrastructure`
**Change**: `valuation-analysis-context`
**Constitution**: `plan.md` §2.2 (ACL, Repository), ADR-4 (InfluxDB)

---

## ADDED Requirements

---

### Requirement: InfluxDBMetricsRepository is a documented stub pending Story-2.2

The system SHALL provide an `InfluxDBMetricsRepository` in
`valuation_analysis/infrastructure/influxdb_repository.py` that is a concrete subclass of
`MetricsRepository`. In Phase 0 all methods SHALL raise `NotImplementedError` with a
message indicating the InfluxDB implementation is pending Story-2.2. The class docstring
SHALL document the full InfluxDB schema: measurement `stock_metrics`, tags
`ticker/exchange/sector`, fields `pe_ratio/pb_ratio/price_to_cash_flow/eps_inr/debt_inr/market_cap_inr`.

#### Scenario: InfluxDBMetricsRepository is a subclass of MetricsRepository
- **WHEN** `InfluxDBMetricsRepository` is inspected
- **THEN** `issubclass(InfluxDBMetricsRepository, MetricsRepository)` is `True`

#### Scenario: save raises NotImplementedError
- **WHEN** `InfluxDBMetricsRepository().save(ticker, exchange, metrics)` is called
- **THEN** `NotImplementedError` is raised with a message referencing Story-2.2

#### Scenario: find_latest raises NotImplementedError
- **WHEN** `InfluxDBMetricsRepository().find_latest(ticker, exchange)` is called
- **THEN** `NotImplementedError` is raised with a message referencing Story-2.2

#### Scenario: InfluxDB schema is documented in the class
- **WHEN** `InfluxDBMetricsRepository.__doc__` is inspected
- **THEN** it contains references to `stock_metrics`, `pe_ratio`, and `pb_ratio`

---

### Requirement: YahooFinanceAdapter translates yfinance data to valuation_analysis domain objects

The system SHALL provide a `YahooFinanceAdapter` in
`valuation_analysis/infrastructure/yahoo_finance_adapter.py` with a single public method
`fetch_metrics(ticker: Ticker, exchange: Exchange) -> FinancialMetrics`. The adapter SHALL
construct `valuation_analysis` domain value objects: `PERatio`, `PBRatio`,
`PriceToCashFlow`, `EPS`, `DebtMetric(MoneyAmount(...))`, and `MetricTimestamp`. It SHALL
NOT use `valuation_context` domain objects.

#### Scenario: fetch_metrics returns valuation_analysis FinancialMetrics
- **WHEN** `YahooFinanceAdapter().fetch_metrics(ticker, exchange)` succeeds
- **THEN** the return type is `valuation_analysis.domain.financial_metrics.FinancialMetrics`

#### Scenario: All domain objects are from valuation_analysis package
- **WHEN** the returned `FinancialMetrics` is inspected
- **THEN** `metrics.debt` is a `DebtMetric` (not `valuation_context.Debt`)
  and `metrics.timestamp` is a `MetricTimestamp` with a naive UTC `datetime`

#### Scenario: MetricTimestamp uses naive UTC datetime
- **WHEN** `YahooFinanceAdapter().fetch_metrics(ticker, exchange)` succeeds
- **THEN** `metrics.timestamp.timestamp.tzinfo` is `None` (naive datetime, not timezone-aware)

---

### Requirement: YahooFinanceAdapter retries on transient failures with exponential backoff

The system SHALL retry `fetch_metrics` up to 3 times on transient failures using
exponential backoff: 1 second after the first failure, 2 seconds after the second.
After exhausting all retries it SHALL raise `MetricsFetchError`.

#### Scenario: Success on second attempt does not raise
- **WHEN** the first `yfinance` call fails and the second succeeds
- **THEN** `fetch_metrics` returns a valid `FinancialMetrics` without raising

#### Scenario: All 3 attempts fail raises MetricsFetchError
- **WHEN** all 3 `yfinance` call attempts raise exceptions
- **THEN** `fetch_metrics` raises `MetricsFetchError` after the third attempt

#### Scenario: MetricsFetchError is raised (not raw yfinance exception)
- **WHEN** all retries are exhausted
- **THEN** the raised exception is `MetricsFetchError`, not a raw `yfinance` exception

---

### Requirement: YahooFinanceAdapter raises MetricsFetchError on invalid or missing data

The system SHALL raise `MetricsFetchError` immediately (without retrying) when the data
returned by Yahoo Finance is invalid: a required field is `None`, a metric value violates
domain validation (e.g. P/E >= 500), or a required field key is absent from the response.

#### Scenario: None P/E field raises MetricsFetchError without retry
- **WHEN** Yahoo Finance returns `None` for `trailingPE`
- **THEN** `MetricsFetchError` is raised and no retry is attempted

#### Scenario: Outlier value raises MetricsFetchError
- **WHEN** Yahoo Finance returns a P/E value >= 500
- **THEN** `MetricsFetchError` is raised with a message indicating the outlier value
