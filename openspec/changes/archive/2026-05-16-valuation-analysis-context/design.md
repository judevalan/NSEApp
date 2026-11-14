# Design: Complete Valuation Analysis Context

## Context

`src/valuation_analysis/` is a mature, granular domain package with 143 passing tests. It
uses individual files per value object (`pe_ratio.py`, `pb_ratio.py`, etc.), a
`(Ticker, Exchange)`-keyed `MetricsRepository`, and a rich `FinancialMetrics` with
`count_green_signals()`. It differs from `valuation_context` (consolidated files,
`ticker_symbol` string keys) but both represent the same bounded context.

**Current gaps** driving this change:

| Gap | Impact |
|-----|--------|
| Valuation thresholds hardcoded in `ValuationService._compute_assessment()` | Violates `plan.md:2.2` Strategy pattern; can't swap rules per stock type |
| No `ValuationStrategy` ABC | Can't inject mock strategy in `ValuationService` tests |
| No `InfluxDBMetricsRepository` stub | Infrastructure layer incomplete vs. `valuation_context` |
| No `YahooFinanceAdapter` | ACL missing; no path to live data for `valuation_analysis` |
| No domain exceptions | Infrastructure errors surface as raw `yfinance` exceptions |
| `FakeMetricsRepository` only tested via `ValuationService` | No isolation tests for the repository itself |

**Constraints**:
- Python 3.10+; DDD principles enforced
- `valuation_analysis` value objects use `Decimal` throughout (not `float`)
- `MetricTimestamp` uses naive UTC `datetime`; adapter must match
- `DebtMetric(MoneyAmount(...))` wrapping pattern (unlike `valuation_context`'s flat `Debt`)
- No breaking changes to existing public interfaces — `ValuationService.__init__` signature
  must remain backward-compatible (strategy is optional)
- `yfinance` already installed (added in `implement-valuation-context`)

**Stakeholders**: Epic-2 Stories 2.3–2.6; Story-3.4 (`StockQueryService`) which will
instantiate `ValuationService` with the appropriate strategy.

---

## Goals / Non-Goals

**Goals:**
- Extract valuation thresholds from `ValuationService` into `NormalValuationStrategy`
- Define `ValuationStrategy(ABC)` with `@abstractmethod assess(metrics) -> ValuationAssessment`
- Add `BankingStockValuationStrategy` stub (Phase 1 placeholder)
- Refactor `ValuationService` to accept optional injected strategy (default: `NormalValuationStrategy`)
- Add `ValuationAnalysisError` + `MetricsFetchError` exception hierarchy
- Add `InfluxDBMetricsRepository` stub with schema docstring
- Add `YahooFinanceAdapter` ACL translating `yfinance` data to `valuation_analysis` domain objects
- Add `test_fake_metrics_repository.py` and `test_valuation_strategy.py`
- Bring all `valuation_analysis` tests to green (was 141/143; 2 fixed in prior step)

**Non-Goals:**
- Consolidating `valuation_analysis` and `valuation_context` into a single package (Phase 1)
- Implementing `InfluxDBMetricsRepository` fully (Story-2.2 infrastructure dependency)
- Live polling / background job (Story-3.6)
- REST API changes (Story-3.5)
- Changing the `(Ticker, Exchange)` key model — this is a deliberate design choice in
  `valuation_analysis` and must not be changed here

---

## Decisions

### Decision 1: Copy the ValuationStrategy ABC shape from `valuation_context` exactly

**Choice**: `ValuationStrategy(ABC)` in `valuation_analysis/domain/valuation_strategy.py`
with `@abstractmethod assess(metrics: FinancialMetrics) -> ValuationAssessment` — identical
interface signature to `valuation_context`.

**Rationale**:
- Same bounded context; same interface contract; Phase 1 consolidation becomes trivial
  (both already satisfy the same ABC shape)
- `StockQueryService` (Story-3.4) can type-hint against either package's strategy
  interchangeably once the interface is identical
- No need for a cross-package ABC — both packages import from their own local `ValuationStrategy`

**Alternative considered**: A shared `src/shared/valuation_strategy_base.py` ABC imported by
both packages. Rejected — premature abstraction; creates cross-context coupling that ADR-3
explicitly prohibits. Phase 1 will resolve this via microservices extraction.

---

### Decision 2: `NormalValuationStrategy` reuses `valuation_analysis` value objects' threshold methods

**Choice**: `NormalValuationStrategy.assess()` calls `metrics.pe_ratio.is_undervalued()`,
`metrics.pb_ratio.is_undervalued()`, `metrics.price_to_cash_flow.is_undervalued()`, and
`metrics.debt.is_debt_free() or metrics.debt.is_low_debt()` — using the business logic
methods already on the value objects rather than re-implementing threshold comparisons.

**Rationale**:
- `PERatio.is_undervalued()`, `PBRatio.is_undervalued()`, `PriceToCashFlow.is_undervalued()`
  already encode the correct thresholds (< 15, < 1.0, < 10.0) — extracting the strategy
  should not duplicate this knowledge
- `DebtMetric.is_debt_free()` checks `amount == 0`; `is_low_debt()` checks against a
  configurable threshold — strategy uses `is_debt_free()` for Phase 0 strictness
- Confidence formula: `round((passing_count / 4) * 100)` — same as `valuation_context`

**Note**: `valuation_analysis` currently uses `positive_signals >= 3` for UNDERVALUED scoring
in `ValuationService._compute_assessment()`. The extracted `NormalValuationStrategy` adopts the
stricter spec-compliant formula (all 4 must pass = UNDERVALUED). Existing `test_services.py`
fixtures already satisfy all 4 criteria when they expect UNDERVALUED, so no test changes needed.

---

### Decision 3: `ValuationService` backward-compatible refactor via optional strategy parameter

**Choice**: Change `ValuationService.__init__` signature to:
```
def __init__(self, repository: MetricsRepository, strategy: ValuationStrategy = None)
```
Default `None` → instantiate `NormalValuationStrategy()` internally. All existing call sites
(`FakeMetricsRepository` + no-strategy instantiation) continue to work without modification.

**Rationale**:
- All 19 existing `test_services.py` tests call `ValuationService(repository)` with no
  strategy argument — must not break
- Existing `_compute_assessment()` is replaced by `self._strategy.assess(metrics)`
- The class-level threshold constants (`PE_UNDERVALUED`, etc.) are removed; they move to
  `NormalValuationStrategy`

**Alternative considered**: Keep `_compute_assessment()` and add a parallel `assess_with_strategy()`.
Rejected — leaves dead code; confuses callers; doesn't complete the architectural gap.

---

### Decision 4: `YahooFinanceAdapter` translates to `valuation_analysis` domain objects (not `valuation_context`)

**Choice**: `YahooFinanceAdapter` in `valuation_analysis/infrastructure/` constructs
`PERatio`, `PBRatio`, `PriceToCashFlow`, `EPS`, `DebtMetric(MoneyAmount(...))`,
`MetricTimestamp(datetime.utcnow())` from `valuation_analysis` domain.

**Rationale**:
- Each bounded context owns its own domain objects (ADR-3)
- `valuation_analysis` uses `DebtMetric(MoneyAmount(Decimal(...)))` wrapping — the adapter
  must respect this; it cannot use `valuation_context`'s flat `Debt` class
- `MetricTimestamp` in `valuation_analysis` requires a naive UTC `datetime` (not timezone-aware)
  — adapter must pass `datetime.utcnow()` not `datetime.now(timezone.utc)`
- Retry logic (max 3, exponential backoff 1s → 2s → 4s) and `MetricsFetchError` are
  identical to `valuation_context` — same external API, same failure modes

---

### Decision 5: Exception hierarchy mirrors `valuation_context` naming convention

**Choice**: `ValuationAnalysisError(Exception)` as base; `MetricsFetchError(ValuationAnalysisError)`
stores `ticker` and `reason` attributes.

**Rationale**:
- Parallel to `ValuationContextError` / `MetricsFetchError` in `valuation_context`
- Callers can `except ValuationAnalysisError` to catch all errors from this context
- `MetricsFetchError` must NOT propagate raw `yfinance` exceptions (ACL boundary)

---

### Decision 6: `test_fake_metrics_repository.py` uses `(Ticker, Exchange)` keyed fixtures

**Choice**: Repository tests use `Ticker("SBIN")` + `Exchange.NSE` as keys (matching
`FakeMetricsRepository.save(ticker, exchange, metrics)` signature) rather than the
`ticker_symbol` string pattern used in `valuation_context` tests.

**Rationale**:
- `valuation_analysis.FakeMetricsRepository` has a fundamentally different key model from
  `valuation_context.InMemoryMetricsRepository` — tests must reflect the actual interface
- Using correct types prevents false confidence from tests that pass for wrong reasons

---

## Package Layout (changes only)

```
src/valuation_analysis/
├── domain/
│   ├── exceptions.py          ← NEW: ValuationAnalysisError, MetricsFetchError
│   └── valuation_strategy.py  ← NEW: ValuationStrategy ABC, NormalValuationStrategy,
│                                      BankingStockValuationStrategy stub
│   └── services.py            ← MODIFIED: inject strategy, remove inline thresholds
└── infrastructure/
    ├── influxdb_repository.py  ← NEW: InfluxDBMetricsRepository stub
    └── yahoo_finance_adapter.py ← NEW: YahooFinanceAdapter ACL

tests/unit/valuation_analysis/
├── test_fake_metrics_repository.py  ← NEW
└── test_valuation_strategy.py       ← NEW
```

---

## Risks / Trade-offs

| Risk | Mitigation |
|------|-----------|
| `NormalValuationStrategy` scoring (all-4-must-pass) differs from existing `ValuationService._compute_assessment()` (3-of-4 positive signals) | Existing `test_services.py` UNDERVALUED fixtures satisfy all 4 criteria — no test changes needed; FAIRLY_VALUED and OVERVALUED fixtures also align. Verify all 143 tests still pass after refactor. |
| `MetricTimestamp` rejects future timestamps — `datetime.utcnow()` in adapter may occasionally fail under extreme clock skew | Use `datetime.utcnow() - timedelta(seconds=1)` as a safe offset if needed; log and surface as `MetricsFetchError` |
| Removing class-level threshold constants from `ValuationService` may break external code that imports them (e.g. `from src.valuation_analysis.domain.services import ValuationService; ValuationService.PE_UNDERVALUED`) | Search codebase for references before deletion; constants move to `NormalValuationStrategy.PE_THRESHOLD` |
| `yfinance` returns field names that differ between tickers (some return `None` for `priceToFreeCashflow`) | Adapter must probe multiple field name variants with fallback; raise `MetricsFetchError` if all are `None` |

---

## Migration Plan

1. Add `domain/exceptions.py` (no dependencies)
2. Add `domain/valuation_strategy.py` (depends on `FinancialMetrics`, `ValuationAssessment`, `ValuationScore`)
3. Refactor `domain/services.py` — add strategy injection, replace `_compute_assessment()` call
4. Run existing 143 tests → all green
5. Add `infrastructure/influxdb_repository.py` stub
6. Add `infrastructure/yahoo_finance_adapter.py`
7. Add `test_fake_metrics_repository.py` and `test_valuation_strategy.py`
8. Run full test suite → all green

**Rollback**: Each step is additive or a safe refactor with preserved interface.
Removing `domain/valuation_strategy.py` and reverting `services.py` fully restores prior state.

---

## Open Questions

| # | Question | Owner | Target |
|---|----------|-------|--------|
| 1 | Should `NormalValuationStrategy` in `valuation_analysis` use `DebtMetric.is_debt_free()` (amount == 0) or `is_low_debt(threshold)` for the debt signal? Current `_compute_assessment()` uses `debt_value <= 0`. | Domain team | Before implementation |
| 2 | Should `valuation_analysis.ValuationService` expose the strategy as a public property for inspection by `StockQueryService`? Useful for logging which strategy was applied. | Architecture | Before Story-3.4 |
| 3 | Phase 1 consolidation: which package wins — `valuation_analysis` or `valuation_context`? The granular per-file structure of `valuation_analysis` vs. consolidated structure of `valuation_context`. | Architecture | Phase 1 planning |

---

## References

- **Proposal**: [`proposal.md`](./proposal.md)
- **Existing specs**: [`valuation-strategy`](../../specs/valuation-strategy/spec.md) | [`financial-metrics`](../../specs/financial-metrics/spec.md)
- **Architecture**: [`nseapp-architecture.md`](../../specs/nseapp-architecture.md) §1 ADR-3, §2.2
- **Constitution**: [`spec.md`](../../../spec.md) §3.2–3.3 | [`plan.md`](../../../plan.md) §2.2
- **Source**: `src/valuation_analysis/domain/services.py` (to be refactored)
