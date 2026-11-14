## MODIFIED Requirements

### Requirement: ValuationStrategy defines an abstract interface for assessment logic

The system SHALL provide a `ValuationStrategy` abstract base class (ABC) that declares a
single `@abstractmethod assess(request: ValuationRequest) -> ValuationAssessment`. All
concrete strategy implementations MUST inherit from this ABC and implement `assess()`. The
`ValuationRequest` MUST carry the `FinancialMetrics` snapshot, the `StockProfile`
(sector, industry, market capitalisation), the resolved `PeerGroup`, and the
`MarketEnvironment`, so that a strategy has every input required for intrinsic value, growth
adjustment, sector benchmarking and weighting. The method SHALL never return `None`; it MUST
always return a fully populated `ValuationAssessment` instance, including when every
discount-rate-dependent method is unavailable.

The ABC MUST remain free of I/O: a strategy MUST NOT fetch data. Peers and the market
environment are resolved by the orchestrating application service and passed in.

#### Scenario: Incomplete subclass raises TypeError on instantiation

- **WHEN** a class inherits from `ValuationStrategy` but does not implement `assess()`
- **THEN** attempting to instantiate the subclass raises a `TypeError`

#### Scenario: assess is declared as an abstract method

- **WHEN** the `ValuationStrategy` ABC is inspected
- **THEN** `assess` is listed in `ValuationStrategy.__abstractmethods__`

#### Scenario: assess always returns a ValuationAssessment, never None

- **WHEN** a concrete `ValuationStrategy` subclass calls `assess(request)` with a valid
  `ValuationRequest`
- **THEN** the return value is a `ValuationAssessment` instance and is not `None`

#### Scenario: assess accepts the full request rather than bare metrics

- **WHEN** the `ValuationStrategy` ABC signature is inspected
- **THEN** the `assess` parameter is named `request` and is annotated as `ValuationRequest`

#### Scenario: ValuationRequest exposes every input a strategy may need

- **WHEN** a `ValuationRequest` is inspected
- **THEN** it exposes `metrics`, `stock_profile`, `peer_group`, and `market_environment`

#### Scenario: assess returns an assessment even with no market environment

- **WHEN** `assess(request)` is called with a `MarketEnvironment` of `None`
- **THEN** a `ValuationAssessment` is returned
- **THEN** the assessment records that the discount-rate-dependent methods were skipped

---

## REMOVED Requirements

### Requirement: A single canonical NormalValuationStrategy exists in the consolidated context

**Reason**: The requirement mandated exactly one production strategy with four fixed absolute
thresholds (P/E < 15, P/B < 1.0, P/CF < 5.0, absolute debt < INR 5,000,000,000) and
confidence defined as `round((aligned_metrics / total_metrics) * 100)`. Absolute thresholds
are scale-blind, growth is unpriced, and sector is unavailable to the strategy because
`sector` and `marketCap` are dropped in `_build_metrics`. A single hardcoded strategy cannot
express sector or industry comparison, and a boolean pass count cannot express weighting.
These behaviours are superseded by `FundamentalValuationStrategy` with a request-based
composite, `sector-benchmarking` for relative scoring, `growth-adjustment` for the growth
premium, and `valuation-weighting` for evidence-weighted aggregation.

**Migration**: Delete `NormalValuationStrategy`. `ValuationService` (the application-layer
orchestrator at `src/valuation_context/service.py`) MUST default to
`FundamentalValuationStrategy`. Callers that referenced `NormalValuationStrategy` by name
MUST be updated; callers that only call `ValuationService.assess_stock` or
`ValuationService.assess` are unaffected apart from the changed `ValuationAssessment`
fields. Tests asserting the four-threshold table, the `passing_count / total_metrics`
confidence formula, or the `"P/E <v> (< <t>) + ..."` reason format MUST be rewritten.

---

### Requirement: NormalValuationStrategy scores each metric individually

**Reason**: The requirement fixed P/E < 15, P/B < 1.0, P/CF < 5.0 as pass/fail boundaries
and required `confidence = round((passing_count / total_metrics) * 100)` with
`total_metrics` fixed at 4. This yields only the values 0, 25, 50, 75 and 100, so a stock
that passes three of four metrics is reported identically to one that barely clears the same
boundaries, and a P/E of 15.0 is treated identically to a P/E of 200. It also fixes the debt
check to an absolute rupee amount, which compares a micro-cap's debt against a mega-cap's
debt on the same scale. Per-signal pass/fail is replaced by per-signal relative scoring with
weights and a signed composite.

**Migration**: Remove the per-metric threshold table and the boolean pass/fail aggregation.
The boundary scenarios for P/E, P/B, P/CF and debt no longer hold; replace them with tests
for the relative percentile and z-score scoring in `sector-benchmarking`, the leverage ratio
in `sector-benchmarking`, and the composite aggregation in `valuation-weighting`.

---

## MODIFIED Requirements

### Requirement: Valuation edge cases are handled without false assurances

The strategy SHALL document and handle, without fabricating inputs and without asserting a
directional claim it cannot support: negative or near-zero EPS (earnings-dependent signals
are skipped, the assessment is still produced), missing cash-flow data (weight
renormalization plus a proportional confidence reduction), extreme leverage (an unfavourable
leverage signal that is scale-relative), a thin peer sample (relative signals unavailable
rather than scored against an unstable distribution), and a missing market environment
(discount-rate-dependent methods skipped). None of these cases SHALL yield `UNDERVALUED` with
confidence `100` when evidence is missing, and none SHALL cause the assessment to be omitted
altogether.

#### Scenario: Missing P/CF yields a confidence penalty and redistributes weight

- **WHEN** a stock has strong P/E, P/B, and low leverage but no P/CF data
- **THEN** the stock is not flagged `UNDERVALUED` with confidence 100
- **THEN** the P/CF contribution is reported as unavailable with a reason explaining that
  P/CF evidence is missing
- **THEN** the remaining signals' effective weights are renormalized to sum to one
- **THEN** `data_coverage` is below 1.0

#### Scenario: Negative EPS does not discard the assessment

- **WHEN** a ticker has negative EPS but valid P/B, market capitalisation and leverage
- **THEN** an assessment is produced
- **THEN** earnings-dependent signals are unavailable with a reason identifying non-positive
  earnings
- **THEN** P/B and leverage are still evaluated

#### Scenario: Extreme leverage is judged relative to size

- **WHEN** a ticker has a debt to market capitalisation ratio above the sector benchmark
- **THEN** the leverage signal is unfavourable
- **THEN** no absolute rupee debt threshold was consulted

#### Scenario: Thin peer sample does not produce a confident relative call

- **WHEN** the resolved peer group has fewer peers than the configured minimum
- **THEN** the relative multiple signals are unavailable
- **THEN** confidence is reduced through the reduced data coverage

#### Scenario: Missing market environment does not produce a fabricated discount rate

- **WHEN** the market environment is unavailable
- **THEN** the DCF and justified multiple are unavailable
- **THEN** the DCF assumptions report no discount rate
- **THEN** the assessment is still produced from the remaining signals

---

## REMOVED Requirements

### Requirement: BankingStockValuationStrategy is a Phase 1 stub

**Reason**: The requirement mandated that `BankingStockValuationStrategy` exist as a
concrete subclass of `ValuationStrategy` whose `assess()` raises `NotImplementedError` with
a Phase 1 message, with the P/B threshold of 1.5 documented on the class. A
`NotImplementedError` stub is a placeholder, and it is a bad one: banking is precisely the
sector where the generic model is most wrong, because P/CF and raw total debt are both
meaningless for a bank, P/B must be read against ROE, and regulatory capital makes leverage
norms sector-specific. Sector behaviour belongs in configuration data so that adding a
sector does not require a new class.

**Migration**: Delete `BankingStockValuationStrategy`. Register a `SectorValuationProfile`
for the financial services sector carrying the banking benchmarks (P/B versus ROE via the
Gordon relationship, a leverage benchmark appropriate to a balance-sheet business, a
required-applicable signal list that excludes P/CF and free-cash-flow signals, and sector
signal weights). The composite strategy selects the profile from the stock's sector, so no
factory branch and no strategy subclass is needed. Update the tests that assert
`issubclass(BankingStockValuationStrategy, ValuationStrategy)` and that assert
`NotImplementedError` is raised; replace them with tests that a financial-services ticker is
assessed using the registered profile and that its P/B is scored against the sector benchmark
rather than the generic 1.0 threshold.
