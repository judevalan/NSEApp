# Tasks: implement-valuation-context

**Change**: `implement-valuation-context`
**Schema**: `spec-driven`
**Story References**: `tasks.md` §Epic-2 (Stories 2.1–2.6)

---

## 1. Package Structure Setup

- [ ] 1.1 Create `src/valuation_context/__init__.py`
- [ ] 1.2 Create `src/valuation_context/domain/__init__.py`
- [ ] 1.3 Create empty placeholder files in `src/valuation_context/domain/`: `value_objects.py`, `financial_metrics.py`, `valuation_score.py`, `valuation_assessment.py`, `valuation_strategy.py`, `exceptions.py`
- [ ] 1.4 Create `src/valuation_context/repository.py` (empty)
- [ ] 1.5 Create `src/valuation_context/service.py` (empty)
- [ ] 1.6 Create `src/valuation_context/infrastructure/__init__.py`
- [ ] 1.7 Create empty placeholder files in `src/valuation_context/infrastructure/`: `yahoo_finance_adapter.py`, `caching_repository.py`, `influxdb_repository.py`
- [ ] 1.8 Create `tests/unit/valuation_context/__init__.py`
- [ ] 1.9 Create `tests/integration/__init__.py` and `tests/integration/valuation_context/__init__.py`

---

## 2. Domain Exceptions

- [ ] 2.1 Implement `ValuationContextError` base exception in `domain/exceptions.py`
- [ ] 2.2 Implement `MetricsFetchError(ValuationContextError)` — stores `ticker` and `reason`; message includes both
- [ ] 2.3 Implement `MetricsNotFoundError(ValuationContextError)` — raised when no metrics exist for a ticker

---

## 3. Financial Metric Value Objects

- [ ] 3.1 Write failing tests in `tests/unit/valuation_context/test_value_objects.py` covering:
  - `PERatio`: valid, zero/negative rejected, outlier (>= 500) rejected, `is_undervalued()` boundaries (< 15), `is_acceptable()` boundaries (< 25), mutation rejected
  - `PBRatio`: valid, zero/negative rejected, outlier (>= 100) rejected, `is_undervalued()` (< 1.0), `is_acceptable_for_banking()` (< 1.5), mutation rejected
  - `PriceToCashFlow`: valid, zero/negative rejected, outlier (>= 100) rejected, `is_highly_undervalued()` (< 5.0), `is_undervalued()` (< 10.0), mutation rejected
  - `MoneyAmount`: valid, zero allowed, negative rejected, default currency "INR", `is_low_debt()` (amount == 0), equality by value + currency, mutation rejected
  - `MetricTimestamp`: fresh, stale, boundary at `max_age_minutes`, custom `max_age_minutes`, mutation rejected
- [ ] 3.2 Implement `PERatio` in `domain/value_objects.py`: `__slots__`, `__setattr__` guard, `__post_init__`-style validation in `__init__`, `is_undervalued()`, `is_acceptable()`
- [ ] 3.3 Implement `PBRatio`: same pattern, `is_undervalued()` (< 1.0), `is_acceptable_for_banking()` (< 1.5)
- [ ] 3.4 Implement `PriceToCashFlow`: same pattern, `is_highly_undervalued()` (< 5.0), `is_undervalued()` (< 10.0)
- [ ] 3.5 Implement `MoneyAmount`: `amount: Decimal`, `currency: str = "INR"`, `is_low_debt()`, equality by (amount, currency)
- [ ] 3.6 Implement `MetricTimestamp`: wraps `datetime`, `is_stale(max_age_minutes: int = 5) -> bool`
- [ ] 3.7 Confirm all `test_value_objects.py` tests pass

---

## 4. FinancialMetrics Aggregate

- [ ] 4.1 Write failing tests in `tests/unit/valuation_context/test_financial_metrics.py` covering:
  - Valid construction with all fields accessible
  - Mutation raises `AttributeError`
  - `is_stale()` delegates to `timestamp.is_stale()`
  - Equality by `(ticker, timestamp)`
- [ ] 4.2 Implement `FinancialMetrics` in `domain/financial_metrics.py` as `@dataclass` with `__setattr__` override; fields: `ticker: Ticker`, `pe_ratio: PERatio`, `pb_ratio: PBRatio`, `price_to_cash_flow: PriceToCashFlow`, `eps: MoneyAmount`, `debt: MoneyAmount`, `timestamp: MetricTimestamp`
- [ ] 4.3 Implement `is_stale()` delegating to `self.timestamp.is_stale()`
- [ ] 4.4 Implement `__eq__` based on `(ticker, timestamp)`; implement `__hash__`
- [ ] 4.5 Confirm all `test_financial_metrics.py` tests pass

---

## 5. ValuationScore Enum

- [ ] 5.1 Implement `ValuationScore(str, Enum)` in `domain/valuation_score.py` with members: `UNDERVALUED`, `FAIRLY_VALUED`, `OVERVALUED`
- [ ] 5.2 Confirm `Exchange`-style pattern: `str` mixin, `__str__` returns value, invalid string raises `ValueError`

---

## 6. ValuationAssessment Aggregate

- [ ] 6.1 Write failing tests in `tests/unit/valuation_context/test_valuation_assessment.py` covering:
  - Valid construction: score, reason, confidence all accessible
  - Empty reason raises `ValueError`
  - Confidence < 0 raises `ValueError`
  - Confidence > 100 raises `ValueError`
  - Confidence 0 and 100 are valid boundary values
  - Mutation of score, reason, confidence raises `AttributeError`
  - reason exceeding 500 characters raises `ValueError`
- [ ] 6.2 Implement `ValuationAssessment` in `domain/valuation_assessment.py`: `score: ValuationScore`, `reason: str`, `confidence: int`; validate all fields in `__init__`; `__setattr__` guard for immutability
- [ ] 6.3 Confirm all `test_valuation_assessment.py` tests pass

---

## 7. ValuationStrategy + NormalValuationStrategy

- [ ] 7.1 Write failing tests in `tests/unit/valuation_context/test_valuation_strategy.py` covering:
  - Incomplete subclass raises `TypeError`
  - `NormalValuationStrategy.assess()` returns `ValuationAssessment` (never None)
  - All metrics pass → `UNDERVALUED` with confidence 100
  - All metrics fail → `OVERVALUED` with confidence 0
  - Mixed metrics → `FAIRLY_VALUED` with partial confidence
  - P/E boundary: < 15 passes, >= 15 fails
  - P/B boundary: < 1.0 passes, >= 1.0 fails
  - P/CF boundary: < 10.0 passes, >= 10.0 fails
  - Debt boundary: == 0 passes, > 0 fails
  - Reason string includes metric values and thresholds
  - `BankingStockValuationStrategy.assess()` raises `NotImplementedError`
  - `BankingStockValuationStrategy` is subclass of `ValuationStrategy`
- [ ] 7.2 Implement `ValuationStrategy(ABC)` in `domain/valuation_strategy.py` with `@abstractmethod assess(metrics: FinancialMetrics) -> ValuationAssessment`
- [ ] 7.3 Implement `NormalValuationStrategy(ValuationStrategy)`:
  - Score each metric: P/E < 15, P/B < 1.0, P/CF < 10.0, debt == 0
  - `confidence = round((passing / 4) * 100)`
  - `UNDERVALUED` if confidence == 100; `OVERVALUED` if confidence == 0; `FAIRLY_VALUED` otherwise
  - Build reason string: `"P/E {val} (< 15) + P/B {val} (< 1.0) + P/CF {val} (< 10) + Debt {val} = {score}"`
- [ ] 7.4 Implement `BankingStockValuationStrategy(ValuationStrategy)` stub: `assess()` raises `NotImplementedError("BankingStockValuationStrategy is planned for Phase 1")`; document `PB_THRESHOLD = 1.5` as class constant
- [ ] 7.5 Confirm all `test_valuation_strategy.py` tests pass

---

## 8. MetricsRepository Interface + In-Memory Fake

- [ ] 8.1 Write failing tests in `tests/unit/valuation_context/test_metrics_repository.py` covering:
  - Incomplete subclass raises `TypeError`
  - `get_latest()` returns `FinancialMetrics` when metrics exist
  - `get_latest()` returns `None` when no metrics exist
  - `get_latest()` returns most recent when multiple exist
  - `get_timeseries()` returns ascending-ordered list
  - `get_timeseries()` returns `[]` when no metrics in range
  - `get_timeseries()` honours inclusive start/end bounds
  - `save()` makes metrics retrievable via `get_latest()`
  - `save()` appends (does not overwrite); all snapshots retained
  - New `InMemoryMetricsRepository` starts empty
  - Two instances do not share state
- [ ] 8.2 Implement `MetricsRepository(ABC)` in `repository.py` with `@abstractmethod` for `get_latest`, `get_timeseries`, `save`
- [ ] 8.3 Implement `InMemoryMetricsRepository(MetricsRepository)` using `dict[str, List[FinancialMetrics]]` keyed by ticker symbol; `get_latest()` returns max by timestamp; `get_timeseries()` filters by range and sorts ascending
- [ ] 8.4 Confirm all `test_metrics_repository.py` tests pass

---

## 9. ValuationService

- [ ] 9.1 Write failing tests in `tests/unit/valuation_context/test_valuation_service.py` covering:
  - `assess_stock(ticker)` returns a `ValuationAssessment`
  - Uses `MetricsRepository.get_latest()` to fetch metrics
  - Raises `MetricsNotFoundError` when `get_latest()` returns `None`
  - Passes fetched metrics to the injected `ValuationStrategy`
  - Returns the assessment produced by the strategy
  - Uses `NormalValuationStrategy` by default when no strategy is injected
- [ ] 9.2 Implement `ValuationService` in `service.py`: `__init__(repository: MetricsRepository, strategy: ValuationStrategy = None)`; default strategy is `NormalValuationStrategy()`
- [ ] 9.3 Implement `assess_stock(ticker: Ticker) -> ValuationAssessment`: fetch → guard None → assess → return
- [ ] 9.4 Confirm all `test_valuation_service.py` tests pass

---

## 10. YahooFinanceAdapter (ACL)

- [ ] 10.1 Add `yfinance` to `requirements.txt`
- [ ] 10.2 Implement `YahooFinanceAdapter` in `infrastructure/yahoo_finance_adapter.py`:
  - `fetch_metrics(ticker: Ticker) -> FinancialMetrics`
  - Use `yfinance.Ticker(symbol).info` to retrieve raw data
  - Map raw fields to domain value objects: `pe_ratio`, `priceToBook`, `price_to_cash_flow`, `trailingEps`, `totalDebt`, timestamp = `datetime.now()`
  - Validate no field is `None` or out-of-range; raise `MetricsFetchError` if invalid
- [ ] 10.3 Implement exponential backoff retry decorator (max 3 attempts: 1s → 2s → 4s); wrap `fetch_metrics`; on final failure raise `MetricsFetchError`
- [ ] 10.4 Ensure raw `yfinance` exceptions do not propagate beyond the adapter (catch and re-raise as `MetricsFetchError`)
- [ ] 10.5 Write integration tests in `tests/integration/valuation_context/test_yahoo_finance_adapter.py` marked `@pytest.mark.integration` (skipped in CI); test with a known liquid ticker (e.g. `TCS` or `AAPL`)

---

## 11. CachingMetricsRepository (Redis Cache-Aside)

- [ ] 11.1 Add `redis` to `requirements.txt`
- [ ] 11.2 Implement `CachingMetricsRepository(MetricsRepository)` in `infrastructure/caching_repository.py`:
  - `__init__(delegate: MetricsRepository, redis_client)`
  - `get_latest(ticker)`: check Redis key `stock_metrics:{ticker.value}:latest`; on hit deserialise and return; on miss call delegate, serialise result, `SET` with `ex=300`, return result
  - `save(metrics)`: delegate directly; no cache interaction
  - `get_timeseries(ticker, start, end)`: delegate directly; no cache interaction
- [ ] 11.3 Implement graceful Redis degradation: wrap all Redis calls in `try/except redis.RedisError`; on error log warning and fall back to delegate; never propagate Redis errors to caller
- [ ] 11.4 Implement serialisation/deserialisation of `FinancialMetrics` to/from JSON for Redis storage
- [ ] 11.5 Write integration tests in `tests/integration/valuation_context/test_caching_repository.py` marked `@pytest.mark.integration`; verify cache hit skips delegate, TTL is set to 300s, Redis unavailability falls back gracefully

---

## 12. InfluxDB Repository Stub

- [ ] 12.1 Implement `InfluxDBMetricsRepository(MetricsRepository)` stub in `infrastructure/influxdb_repository.py`; all methods raise `NotImplementedError("InfluxDB implementation pending Story-2.2")`
- [ ] 12.2 Document the InfluxDB schema in a docstring: measurement `stock_metrics`, tags `ticker/exchange/sector`, fields `pe_ratio/pb_ratio/price_to_cash_flow/eps_inr/debt_inr/market_cap_inr`

---

## 13. Final Validation

- [ ] 13.1 Run full unit test suite and confirm all tests pass:
  ```
  pytest tests/unit/valuation_context/ -v
  ```
- [ ] 13.2 Run stock context tests to confirm no regressions:
  ```
  pytest tests/unit/stock_context/ -v
  ```
- [ ] 13.3 Confirm no cross-context internal imports (no `from stock_context.domain.ticker import` — use only public interface `from stock_context.domain import Ticker`)
- [ ] 13.4 Confirm domain layer has no infrastructure imports (no `yfinance`, `redis`, `influxdb_client` in `domain/`)
- [ ] 13.5 Review all spec scenarios across all 6 spec files — confirm every scenario has a corresponding passing test
- [ ] 13.6 Confirm `ValuationService` is injectable from Story-3.4 (`StockQueryService` can call `valuation_service.assess_stock(ticker)`)
