# Spec: valuation-strategy (delta)

**Capability**: `valuation-strategy` (DELTA — modifying existing spec)
**Change**: `valuation-analysis-context`
**Existing Spec**: `openspec/specs/valuation-strategy/spec.md`

---

## ADDED Requirements

---

### Requirement: valuation_analysis package also satisfies the ValuationStrategy contract

The `valuation_analysis` package SHALL provide a `ValuationStrategy` ABC and a
`NormalValuationStrategy` implementation that satisfy the same behavioural contract
already defined in `openspec/specs/valuation-strategy/spec.md`. The thresholds
(P/E < 15, P/B < 1.0, P/CF < 10.0, debt == 0) and confidence formula
(`round((passing / 4) * 100)`) SHALL be identical across both `valuation_analysis`
and `valuation_context` implementations.

#### Scenario: valuation_analysis NormalValuationStrategy produces UNDERVALUED at 100 for all-pass metrics
- **WHEN** `valuation_analysis.NormalValuationStrategy().assess(metrics)` is called
  with metrics where P/E = 12, P/B = 0.8, P/CF = 6, debt = 0
- **THEN** the result has `score == ValuationScore.UNDERVALUED` and `confidence == 100`

#### Scenario: valuation_analysis and valuation_context strategies agree on the same inputs
- **WHEN** both `valuation_analysis.NormalValuationStrategy` and
  `valuation_context.NormalValuationStrategy` assess equivalent metrics
  (same numeric values, same threshold results)
- **THEN** both return the same `score` and `confidence` value

#### Scenario: valuation_analysis BankingStockValuationStrategy raises NotImplementedError
- **WHEN** `valuation_analysis.BankingStockValuationStrategy().assess(any_metrics)` is called
- **THEN** `NotImplementedError` is raised (matching the Phase 1 stub behaviour already
  specced in `openspec/specs/valuation-strategy/spec.md`)
