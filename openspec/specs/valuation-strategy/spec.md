# valuation-strategy Specification

## Purpose
Defines the bounded-context policy for turning financial metrics into a valuation
judgment. A single `ValuationStrategy` ABC with one `assess(request)` method contracts all
strategies; a composite, evidence-weighted decision procedure applied to the relative,
intrinsic-value and growth signals of a fully resolved `ValuationRequest` is the canonical
strategy applied to live data, consolidated into a single `valuation_context` bounded
context. Per-sector behaviour is carried by `SectorValuationProfile` configuration data
rather than by strategy subclasses.
## Requirements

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
