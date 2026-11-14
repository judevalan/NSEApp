# Spec: valuation-analysis-strategy

**Capability**: `valuation-analysis-strategy`
**Change**: `valuation-analysis-context`
**Constitution**: `spec.md` §3.3 | `plan.md` §2.2 (Strategy Pattern)

---

## ADDED Requirements

---

### Requirement: valuation_analysis ValuationStrategy defines an abstract interface

The `valuation_analysis` package SHALL provide a `ValuationStrategy` ABC in
`valuation_analysis/domain/valuation_strategy.py` with a single
`@abstractmethod assess(metrics: FinancialMetrics) -> ValuationAssessment`.
The interface SHALL be identical in shape to the one in `valuation_context`
to enable Phase 1 consolidation without interface changes.

#### Scenario: Incomplete subclass cannot be instantiated
- **WHEN** a class inherits from `valuation_analysis.ValuationStrategy` but omits `assess()`
- **THEN** instantiating the subclass raises `TypeError`

#### Scenario: assess is declared abstract
- **WHEN** `ValuationStrategy.__abstractmethods__` is inspected
- **THEN** `"assess"` is present in the set

#### Scenario: assess always returns ValuationAssessment
- **WHEN** a concrete subclass implements `assess()` and is called with valid `FinancialMetrics`
- **THEN** the return value is a `ValuationAssessment` instance and is not `None`

---

### Requirement: valuation_analysis NormalValuationStrategy uses value-object threshold methods

The `valuation_analysis` `NormalValuationStrategy` SHALL delegate threshold comparisons to
value-object methods already on `FinancialMetrics`: `pe_ratio.is_undervalued()`,
`pb_ratio.is_undervalued()`, `price_to_cash_flow.is_undervalued()`, and
`debt.is_debt_free()`. It SHALL NOT re-implement threshold constants.
Confidence SHALL be `round((passing / 4) * 100)`.
Score SHALL be `UNDERVALUED` when confidence == 100, `OVERVALUED` when confidence == 0,
and `FAIRLY_VALUED` otherwise.

#### Scenario: All value-object methods return True yields UNDERVALUED at 100
- **WHEN** all four value-object threshold methods return `True` for a given `FinancialMetrics`
- **THEN** `NormalValuationStrategy.assess()` returns `ValuationAssessment` with
  `score == UNDERVALUED` and `confidence == 100`

#### Scenario: All value-object methods return False yields OVERVALUED at 0
- **WHEN** all four value-object threshold methods return `False`
- **THEN** `NormalValuationStrategy.assess()` returns `ValuationAssessment` with
  `score == OVERVALUED` and `confidence == 0`

#### Scenario: Two passing methods yields FAIRLY_VALUED at 50
- **WHEN** exactly two of four value-object threshold methods return `True`
- **THEN** `NormalValuationStrategy.assess()` returns `ValuationAssessment` with
  `score == FAIRLY_VALUED` and `confidence == 50`

#### Scenario: ScoringReason is built from valuation_analysis domain object representations
- **WHEN** `NormalValuationStrategy.assess()` is called on `valuation_analysis.FinancialMetrics`
- **THEN** the `reason` string references P/E, P/B, P/CF and debt values drawn from those
  domain objects (not from `valuation_context` objects)

---

### Requirement: valuation_analysis ValuationService accepts an optional injected strategy

The `valuation_analysis.ValuationService` SHALL be refactored so that `__init__` accepts
an optional `strategy: ValuationStrategy = None` parameter. When no strategy is provided
it SHALL default to `NormalValuationStrategy()`. When a strategy is injected it SHALL use
that strategy exclusively for all `assess_valuation()` calls.
All existing call sites using `ValuationService(repository)` SHALL continue to work
without modification.

#### Scenario: ValuationService with no strategy defaults to NormalValuationStrategy
- **WHEN** `ValuationService(repository)` is constructed with no strategy argument
- **THEN** `assess_valuation()` applies `NormalValuationStrategy` thresholds

#### Scenario: ValuationService with injected strategy uses it
- **WHEN** `ValuationService(repository, strategy=mock_strategy)` is constructed with a
  mock strategy and `assess_valuation()` is called
- **THEN** `mock_strategy.assess()` is called exactly once with the fetched metrics

#### Scenario: Existing test fixtures remain green after refactor
- **WHEN** all existing `test_services.py` tests are run without modification
- **THEN** all 143 previously-passing tests continue to pass

---

### Requirement: valuation_analysis BankingStockValuationStrategy is a Phase 1 stub

The `valuation_analysis` package SHALL provide a `BankingStockValuationStrategy` that is a
subclass of `ValuationStrategy`. Calling `assess()` SHALL raise `NotImplementedError` with
a message referencing Phase 1. The class SHALL document `PB_THRESHOLD = Decimal("1.5")`
as a class-level constant.

#### Scenario: BankingStockValuationStrategy is a subclass of ValuationStrategy
- **WHEN** `BankingStockValuationStrategy` is inspected
- **THEN** `issubclass(BankingStockValuationStrategy, ValuationStrategy)` is `True`

#### Scenario: assess raises NotImplementedError with Phase 1 message
- **WHEN** `BankingStockValuationStrategy().assess(any_metrics)` is called
- **THEN** a `NotImplementedError` is raised whose message references Phase 1

#### Scenario: PB_THRESHOLD class constant equals 1.5
- **WHEN** `BankingStockValuationStrategy.PB_THRESHOLD` is accessed
- **THEN** its value equals `Decimal("1.5")`
