# Spec: valuation-analysis-exceptions

**Capability**: `valuation-analysis-exceptions`
**Change**: `valuation-analysis-context`
**Constitution**: `plan.md` §2.2 (ACL error handling)

---

## ADDED Requirements

---

### Requirement: ValuationAnalysisError is the base exception for the valuation_analysis context

The `valuation_analysis` package SHALL provide a `ValuationAnalysisError(Exception)` base
class in `valuation_analysis/domain/exceptions.py`. All domain and infrastructure errors
originating from this context SHALL be subclasses of `ValuationAnalysisError`, enabling
callers to catch all context errors with a single `except ValuationAnalysisError` clause.

#### Scenario: ValuationAnalysisError is catchable as Exception
- **WHEN** a `ValuationAnalysisError` is raised
- **THEN** it can be caught with `except Exception`

#### Scenario: Subclass errors are catchable as ValuationAnalysisError
- **WHEN** a `MetricsFetchError` is raised
- **THEN** it can be caught with `except ValuationAnalysisError`

---

### Requirement: MetricsFetchError carries ticker and reason attributes

The system SHALL provide a `MetricsFetchError(ValuationAnalysisError)` that is raised
when fetching metrics from an external source fails unrecoverably. The exception SHALL
store the `ticker` symbol and a human-readable `reason` as named attributes. Its string
representation SHALL include both the ticker and the reason.

#### Scenario: MetricsFetchError exposes ticker attribute
- **WHEN** `MetricsFetchError("SBIN", "timeout after 3 retries")` is raised and caught
- **THEN** `exc.ticker == "SBIN"`

#### Scenario: MetricsFetchError exposes reason attribute
- **WHEN** `MetricsFetchError("SBIN", "timeout after 3 retries")` is raised and caught
- **THEN** `exc.reason == "timeout after 3 retries"`

#### Scenario: str(MetricsFetchError) includes ticker and reason
- **WHEN** `MetricsFetchError("TCS", "missing P/E field")` is converted to string
- **THEN** the result contains both `"TCS"` and `"missing P/E field"`

#### Scenario: MetricsFetchError does not propagate raw yfinance exceptions
- **WHEN** `YahooFinanceAdapter` catches a raw `yfinance` exception and re-raises
- **THEN** the raised exception is `MetricsFetchError`, not the original `yfinance` exception
  (the ACL boundary is enforced)
