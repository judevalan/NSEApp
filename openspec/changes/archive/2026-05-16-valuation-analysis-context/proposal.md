# Proposal: Complete Valuation Analysis Context

## Why

The `valuation_analysis` package has a rich, granular domain model (143 tests passing) but is
architecturally incomplete: it embeds valuation logic directly inside `ValuationService` instead
of using the Strategy pattern mandated by `plan.md:2.2`, has no infrastructure stubs for InfluxDB
or Yahoo Finance, and its `FakeMetricsRepository` has no dedicated unit tests. Completing this
context brings `valuation_analysis` to full architectural parity with `valuation_context` and
satisfies the remaining Epic-2 acceptance criteria.

## What Changes

- **NEW** `ValuationStrategy` ABC + `NormalValuationStrategy` in `valuation_analysis` — extracts
  the hardcoded `_compute_assessment()` logic out of `ValuationService` into a pluggable Strategy
  (aligns with `plan.md:2.2`; mirrors pattern already in `valuation_context`)
- **NEW** `BankingStockValuationStrategy` stub — Phase 1 placeholder with `PB_THRESHOLD = 1.5`
- **MODIFIED** `ValuationService` — refactored to accept an injected `ValuationStrategy`;
  delegates `assess_valuation()` to the strategy; removes embedded threshold logic
- **NEW** `InfluxDBMetricsRepository` stub — concrete subclass of `MetricsRepository` with
  `NotImplementedError` body and full InfluxDB schema docstring (pending Story-2.2)
- **NEW** `YahooFinanceAdapter` ACL — wraps `yfinance`; translates raw data to
  `valuation_analysis` domain value objects; exponential backoff retry; raises
  `MetricsFetchError` on unrecoverable failure
- **NEW** `MetricsFetchError` / `ValuationAnalysisError` domain exceptions in
  `valuation_analysis/domain/exceptions.py`
- **NEW** Dedicated `tests/unit/valuation_analysis/test_fake_metrics_repository.py` —
  covers all `FakeMetricsRepository` operations independently of `ValuationService`
- **NEW** `tests/unit/valuation_analysis/test_valuation_strategy.py` — covers all strategy
  paths, confidence scoring, and banking stock stub behaviour

No breaking changes to the existing `valuation_analysis` domain value objects or
`FakeMetricsRepository`; `ValuationService` interface is preserved (strategy is optional,
defaulting to `NormalValuationStrategy`).

## Capabilities

### New Capabilities

- `valuation-analysis-strategy`: `ValuationStrategy` ABC + `NormalValuationStrategy` (MVP
  thresholds extracted from `ValuationService`) + `BankingStockValuationStrategy` stub;
  Strategy pattern enables per-stock-type assessment rules in Phase 1
- `valuation-analysis-exceptions`: `ValuationAnalysisError` base exception +
  `MetricsFetchError` — domain-safe exception hierarchy for the `valuation_analysis` context
- `valuation-analysis-infrastructure`: `InfluxDBMetricsRepository` stub + `YahooFinanceAdapter`
  ACL; completes the infrastructure layer for `valuation_analysis` alongside the existing
  `FakeMetricsRepository`
- `valuation-analysis-repository-tests`: Dedicated unit test suite for `FakeMetricsRepository`
  covering save, find_latest, find_by_timestamp, find_timeseries, delete, exists, clear,
  and instance isolation

### Modified Capabilities

- `valuation-strategy`: `NormalValuationStrategy` threshold constants in `valuation_analysis`
  are aligned with those already specced in `openspec/specs/valuation-strategy/spec.md`
  (P/E < 15, P/B < 1.0, P/CF < 10.0, debt == 0). No behaviour change — extraction only.

## Impact

- **Code**: Modified `src/valuation_analysis/domain/services.py` (inject strategy, remove
  inline thresholds); new `src/valuation_analysis/domain/valuation_strategy.py`; new
  `src/valuation_analysis/domain/exceptions.py`; new
  `src/valuation_analysis/infrastructure/influxdb_repository.py`; new
  `src/valuation_analysis/infrastructure/yahoo_finance_adapter.py`
- **Tests**: New `tests/unit/valuation_analysis/test_fake_metrics_repository.py` and
  `tests/unit/valuation_analysis/test_valuation_strategy.py`; existing `test_services.py`
  updated to inject `NormalValuationStrategy` explicitly in affected fixtures
- **Dependencies**: `yfinance` already in `requirements.txt` (added by `valuation_context`)
- **Relationship to `valuation_context`**: Both packages implement the Valuation Analysis
  bounded context. `valuation_analysis` uses granular per-file value objects and
  `(Ticker, Exchange)` keyed repositories; `valuation_context` uses consolidated value
  object files and `ticker_symbol` string keys. Both are maintained in Phase 0; Phase 1
  will consolidate to a single implementation.
- **Downstream**: Completing the Strategy pattern here unblocks clean composition in
  `StockQueryService` (Story-3.4), which will choose the correct strategy per stock type

**Linked Spec**: `nseapp-domain-model` §2 (Valuation Analysis Context) | `spec.md` §3.2–3.3
**Story References**: `tasks.md` §Epic-2 Stories 2.1–2.6 | `plan.md` §2.2 (Strategy Pattern)
