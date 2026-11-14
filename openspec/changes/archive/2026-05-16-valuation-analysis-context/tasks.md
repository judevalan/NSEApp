# Tasks: valuation-analysis-context

**Change**: `valuation-analysis-context`
**Schema**: `spec-driven`
**Story References**: `tasks.md` §Epic-2 Stories 2.3–2.6 | `plan.md` §2.2 (Strategy Pattern)

---

## 1. Domain Exceptions

- [ ] 1.1 Create `src/valuation_analysis/domain/exceptions.py`
- [ ] 1.2 Implement `ValuationAnalysisError(Exception)` base class with docstring
- [ ] 1.3 Implement `MetricsFetchError(ValuationAnalysisError)` storing `.ticker` and `.reason` attributes; message includes both
- [ ] 1.4 Verify `MetricsFetchError` is catchable as `ValuationAnalysisError` and as `Exception`

---

## 2. ValuationStrategy + NormalValuationStrategy

- [ ] 2.1 Create `src/valuation_analysis/domain/valuation_strategy.py`
- [ ] 2.2 Implement `ValuationStrategy(ABC)` with `@abstractmethod assess(metrics: FinancialMetrics) -> ValuationAssessment`
- [ ] 2.3 Implement `NormalValuationStrategy(ValuationStrategy)`:
  - Call `metrics.pe_ratio.is_undervalued()`, `metrics.pb_ratio.is_undervalued()`, `metrics.price_to_cash_flow.is_undervalued()`, `metrics.debt.is_debt_free()` for the four pass/fail checks
  - Compute `confidence = round((passing / 4) * 100)`
  - Score: `UNDERVALUED` if confidence == 100, `OVERVALUED` if confidence == 0, else `FAIRLY_VALUED`
  - Build reason string referencing each metric value and its threshold
- [ ] 2.4 Implement `BankingStockValuationStrategy(ValuationStrategy)` stub:
  - `PB_THRESHOLD = Decimal("1.5")` as class constant
  - `assess()` raises `NotImplementedError` with Phase 1 message
- [ ] 2.5 Write failing tests in `tests/unit/valuation_analysis/test_valuation_strategy.py` covering:
  - Incomplete subclass raises `TypeError`
  - `NormalValuationStrategy` returns `ValuationAssessment` (never None)
  - All 4 pass → `UNDERVALUED`, confidence 100
  - All 4 fail → `OVERVALUED`, confidence 0
  - 2 of 4 pass → `FAIRLY_VALUED`, confidence 50
  - 3 of 4 pass → `FAIRLY_VALUED`, confidence 75
  - Reason string contains "P/E", "P/B", "P/CF"
  - `BankingStockValuationStrategy.assess()` raises `NotImplementedError` referencing Phase 1
  - `BankingStockValuationStrategy` is subclass of `ValuationStrategy`
  - `BankingStockValuationStrategy.PB_THRESHOLD == Decimal("1.5")`
- [ ] 2.6 Confirm all `test_valuation_strategy.py` tests pass

---

## 3. ValuationService Refactor

- [ ] 3.1 Search codebase for any external references to `ValuationService.PE_UNDERVALUED`, `PB_UNDERVALUED`, `PCF_UNDERVALUED`, `PE_FAIRLY_VALUED`, `PB_FAIRLY_VALUED`, `PCF_FAIRLY_VALUED`, `DEBT_THRESHOLD` — note any found
- [ ] 3.2 Refactor `src/valuation_analysis/domain/services.py`:
  - Add `from .valuation_strategy import ValuationStrategy, NormalValuationStrategy` import
  - Change `__init__` signature to `def __init__(self, repository: MetricsRepository, strategy: ValuationStrategy = None)`
  - Assign `self._strategy = strategy or NormalValuationStrategy()` in `__init__`
  - Replace `self._compute_assessment(metrics)` call in `assess_valuation()` with `self._strategy.assess(metrics)`
  - Remove the class-level threshold constants (`PE_UNDERVALUED`, etc.)
  - Remove the `_compute_assessment()` private method entirely
- [ ] 3.3 Run existing `tests/unit/valuation_analysis/test_services.py` — all 143 tests must remain green
- [ ] 3.4 Confirm `ValuationService(repository)` (no strategy) still works in all existing test fixtures

---

## 4. FakeMetricsRepository Dedicated Tests

- [ ] 4.1 Create `tests/unit/valuation_analysis/test_fake_metrics_repository.py`
- [ ] 4.2 Write pytest fixtures: `fresh_metrics(ticker, exchange, timestamp)` helper using `valuation_analysis` domain objects; `repo` fixture returning fresh `FakeMetricsRepository()`
- [ ] 4.3 Write tests covering:
  - `save()` + `find_latest()` round-trip: saved metrics are retrievable
  - Saving same `(ticker, exchange, timestamp)` key twice overwrites
  - `find_latest()` returns `None` for unknown ticker
  - `find_latest()` returns most recent when multiple snapshots saved
  - `find_latest()` is scoped by exchange: `(SBIN, NSE)` and `(SBIN, BSE)` are independent
  - `find_timeseries()` returns `[]` for empty repo
  - `find_timeseries()` returns snapshots in ascending timestamp order
  - `find_timeseries()` honours inclusive start and end bounds
  - `find_timeseries()` raises `ValueError` for inverted date range
  - `find_by_timestamp()` returns exact match
  - `find_by_timestamp()` returns `None` for no match
  - `delete()` returns `True` and removes the snapshot
  - `delete()` returns `False` for nonexistent key
  - `clear()` empties the repository
  - Two `FakeMetricsRepository` instances do not share state
- [ ] 4.4 Confirm all `test_fake_metrics_repository.py` tests pass

---

## 5. InfluxDB Repository Stub

- [ ] 5.1 Create `src/valuation_analysis/infrastructure/influxdb_repository.py`
- [ ] 5.2 Implement `InfluxDBMetricsRepository(MetricsRepository)` with all methods raising `NotImplementedError("InfluxDB implementation pending Story-2.2")`
- [ ] 5.3 Add class docstring documenting the InfluxDB schema:
  - Measurement: `stock_metrics`
  - Tags: `ticker`, `exchange`, `sector`
  - Fields: `pe_ratio`, `pb_ratio`, `price_to_cash_flow`, `eps_inr`, `debt_inr`, `market_cap_inr`
  - Timestamp: Unix epoch (nanosecond precision)
- [ ] 5.4 Verify `issubclass(InfluxDBMetricsRepository, MetricsRepository)` is `True`
- [ ] 5.5 Verify `save()`, `find_latest()`, `find_timeseries()` all raise `NotImplementedError`

---

## 6. YahooFinanceAdapter ACL

- [ ] 6.1 Create `src/valuation_analysis/infrastructure/yahoo_finance_adapter.py`
- [ ] 6.2 Implement `YahooFinanceAdapter` with public method `fetch_metrics(ticker: Ticker, exchange: Exchange) -> FinancialMetrics`
- [ ] 6.3 Implement `_fetch_once()` private method:
  - Import `yfinance`; call `yf.Ticker(ticker.symbol).info`
  - Map fields to `valuation_analysis` domain objects:
    - `trailingPE` → `PERatio(Decimal(str(value)))`
    - `priceToBook` → `PBRatio(Decimal(str(value)))`
    - `priceToFreeCashflow` or `priceToCashflow` → `PriceToCashFlow(Decimal(str(value)))`
    - `trailingEps` → `EPS(Decimal(str(value)))`
    - `totalDebt` or `0` → `DebtMetric(MoneyAmount(Decimal(str(value or 0))))`
    - `datetime.utcnow()` → `MetricTimestamp(datetime.utcnow())`
  - Raise `MetricsFetchError` (not retry) on `None` required field or domain validation error
  - Catch all raw `yfinance` exceptions and re-raise as plain `Exception` for retry loop
- [ ] 6.4 Implement exponential backoff retry in `fetch_metrics()`: max 3 attempts, waits `[1, 2, 4]` seconds; on final failure raise `MetricsFetchError`
- [ ] 6.5 Ensure `MetricsFetchError` is always the exception type surfaced to callers (never raw `yfinance` exceptions)
- [ ] 6.6 Add `src/valuation_analysis/infrastructure/__init__.py` export for `InfluxDBMetricsRepository` and `YahooFinanceAdapter`

---

## 7. Final Validation

- [ ] 7.1 Run full `valuation_analysis` test suite and confirm all tests pass:
  ```
  pytest tests/unit/valuation_analysis/ -v
  ```
- [ ] 7.2 Run all three context suites together to confirm no regressions:
  ```
  pytest tests/unit/ -q
  ```
- [ ] 7.3 Confirm `NormalValuationStrategy` in `valuation_analysis` and `valuation_context` produce the same `score` and `confidence` for equivalent metric inputs
- [ ] 7.4 Confirm domain layer has no infrastructure imports in `valuation_analysis/domain/` (no `yfinance`, `influxdb_client`, `redis`)
- [ ] 7.5 Confirm no cross-context internal imports from `valuation_context` inside `valuation_analysis/` (ADR-3 boundary)
- [ ] 7.6 Review all spec scenarios across all 5 spec files — confirm every scenario has a corresponding passing test or documented stub
