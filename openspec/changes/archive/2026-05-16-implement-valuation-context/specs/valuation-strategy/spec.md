# Spec: valuation-strategy

**Capability**: `valuation-strategy`
**Change**: `implement-valuation-context`
**Linked Spec**: `nseapp-domain-model` §3 (Valuation Analysis Context)
**Constitution**: `spec.md` §3.3 (Valuation thresholds) | `plan.md` §2.2 (Strategy pattern)

---

## ADDED Requirements

---

### Requirement: ValuationStrategy defines an abstract interface for assessment logic

The system SHALL provide a `ValuationStrategy` abstract base class (ABC) that declares a
single `@abstractmethod assess(metrics: FinancialMetrics) -> ValuationAssessment`. All
concrete strategy implementations MUST inherit from this ABC and implement `assess()`.
The method SHALL never return `None`; it MUST always return a fully populated
`ValuationAssessment` instance.

#### Scenario: Incomplete subclass raises TypeError on instantiation
- **WHEN** a class inherits from `ValuationStrategy` but does not implement `assess()`
- **THEN** attempting to instantiate the subclass raises a `TypeError`

#### Scenario: assess is declared as an abstract method
- **WHEN** the `ValuationStrategy` ABC is inspected
- **THEN** `assess` is listed in `ValuationStrategy.__abstractmethods__`

#### Scenario: assess always returns a ValuationAssessment, never None
- **WHEN** a concrete `ValuationStrategy` subclass calls `assess(metrics)` with valid
  `FinancialMetrics`
- **THEN** the return value is a `ValuationAssessment` instance and is not `None`

---

### Requirement: NormalValuationStrategy implements MVP thresholds

The system SHALL provide a `NormalValuationStrategy` that implements the MVP valuation
thresholds defined in `spec.md §3.3`. It MUST classify a stock as `UNDERVALUED` when all
of P/E < 15, P/B < 1.0, P/CF < 10, and debt equals zero pass simultaneously;
`OVERVALUED` when the majority of metrics exceed their thresholds; and `FAIRLY_VALUED`
when signals are mixed. Confidence SHALL be 100 when all metrics align perfectly and lower
when only a subset pass. The `ScoringReason` MUST include each metric's actual value and
its corresponding threshold.

#### Scenario: All metrics below threshold produces UNDERVALUED at 100% confidence
- **WHEN** `NormalValuationStrategy.assess()` is called with `FinancialMetrics` where
  P/E = 12, P/B = 0.8, P/CF = 6, and debt = 0
- **THEN** the returned `ValuationAssessment` has `score == ValuationScore.UNDERVALUED`
  and `confidence == 100`

#### Scenario: Majority of metrics exceed thresholds produces OVERVALUED
- **WHEN** `NormalValuationStrategy.assess()` is called with `FinancialMetrics` where
  P/E = 25, P/B = 2.5, P/CF = 18, and debt > 0
- **THEN** the returned `ValuationAssessment` has `score == ValuationScore.OVERVALUED`

#### Scenario: Mixed signals produce FAIRLY_VALUED
- **WHEN** `NormalValuationStrategy.assess()` is called with `FinancialMetrics` where
  P/E = 12 (passes) and P/B = 1.8 (fails) and P/CF = 8 (passes) and debt > 0 (fails)
- **THEN** the returned `ValuationAssessment` has `score == ValuationScore.FAIRLY_VALUED`

#### Scenario: ScoringReason includes each metric value and its threshold
- **WHEN** `NormalValuationStrategy.assess()` returns a `ValuationAssessment`
- **THEN** the `reason` string contains the actual numeric value and threshold for each
  of P/E, P/B, P/CF, and debt (e.g. `"P/E 12 (< 15)"`)

---

### Requirement: NormalValuationStrategy scores each metric individually

The system SHALL evaluate each of the four metrics — P/E, P/B, P/CF, and debt — as an
independent pass/fail check. P/E < 15 SHALL pass; P/E >= 15 SHALL fail. P/B < 1.0 SHALL
pass; P/B >= 1.0 SHALL fail. P/CF < 10 SHALL pass; P/CF >= 10 SHALL fail. Debt == 0
SHALL pass; debt > 0 SHALL fail. Confidence SHALL be calculated as
`round((passing_count / total_metrics) * 100)` where `total_metrics` is 4.

#### Scenario: P/E boundary — value below threshold passes
- **WHEN** `NormalValuationStrategy.assess()` is called with P/E = 14.9 and all other
  metrics also passing
- **THEN** the P/E metric is counted as passing and confidence reflects 4 of 4 passing

#### Scenario: P/E boundary — value at threshold fails
- **WHEN** `NormalValuationStrategy.assess()` is called with P/E = 15 and all other
  metrics also passing
- **THEN** the P/E metric is counted as failing and confidence reflects 3 of 4 passing (75)

#### Scenario: P/B boundary — value below threshold passes
- **WHEN** `NormalValuationStrategy.assess()` is called with P/B = 0.99 and all other
  metrics also passing
- **THEN** the P/B metric is counted as passing and confidence reflects 4 of 4 passing

#### Scenario: P/B boundary — value at threshold fails
- **WHEN** `NormalValuationStrategy.assess()` is called with P/B = 1.0 and all other
  metrics also passing
- **THEN** the P/B metric is counted as failing and confidence reflects 3 of 4 passing (75)

#### Scenario: P/CF boundary — value below threshold passes
- **WHEN** `NormalValuationStrategy.assess()` is called with P/CF = 9.9 and all other
  metrics also passing
- **THEN** the P/CF metric is counted as passing and confidence reflects 4 of 4 passing

#### Scenario: P/CF boundary — value at threshold fails
- **WHEN** `NormalValuationStrategy.assess()` is called with P/CF = 10 and all other
  metrics also passing
- **THEN** the P/CF metric is counted as failing and confidence reflects 3 of 4 passing (75)

#### Scenario: Debt of zero passes; any positive debt fails
- **WHEN** `NormalValuationStrategy.assess()` is called once with debt = 0 and once with
  debt = 1 (all other metrics passing in both cases)
- **THEN** the zero-debt call yields confidence 100 and the positive-debt call yields
  confidence 75

#### Scenario: Confidence is the ratio of passing metrics rounded to nearest integer
- **WHEN** `NormalValuationStrategy.assess()` is called with exactly 2 of 4 metrics passing
- **THEN** the returned `confidence` equals 50

---

### Requirement: BankingStockValuationStrategy is a Phase 1 stub

The system SHALL provide a `BankingStockValuationStrategy` class that is a concrete
subclass of `ValuationStrategy`. In Phase 0 it MUST raise `NotImplementedError` with a
message indicating that this strategy is not yet implemented (Phase 1). The P/B threshold
of 1.5 (per `spec.md §3.2`) MUST be documented in the class (e.g. as a class-level
constant or docstring) even though it is not yet enforced.

#### Scenario: BankingStockValuationStrategy is a subclass of ValuationStrategy
- **WHEN** `BankingStockValuationStrategy` is inspected
- **THEN** `issubclass(BankingStockValuationStrategy, ValuationStrategy)` is `True`

#### Scenario: Calling assess raises NotImplementedError with a Phase 1 message
- **WHEN** `BankingStockValuationStrategy().assess(metrics)` is called with any
  `FinancialMetrics` instance
- **THEN** a `NotImplementedError` is raised and its message references Phase 1
  (e.g. `"BankingStockValuationStrategy.assess() is not implemented until Phase 1"`)

#### Scenario: P/B threshold of 1.5 is documented on the class
- **WHEN** `BankingStockValuationStrategy` is inspected
- **THEN** a class-level attribute or docstring records the P/B threshold value of 1.5
