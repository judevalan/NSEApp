# market-environment Specification

## Purpose
Defines the sourced, dated macro inputs the discount-rate-dependent methods require: a
`MarketEnvironment` carrying the risk-free rate, the equity risk premium, the index-level
median P/E, and the `as_of` date and source of each value, with the cost of equity computed per
issuer from its own beta via CAPM. A provider resolves and TTL-caches these values, and returns
`None` when nothing has ever resolved so that the assessment degrades explicitly instead of
reporting a fabricated discount rate.
## Requirements

### Requirement: Market environment supplies the discount rate inputs

The system SHALL provide a `MarketEnvironment` value object carrying the risk-free rate, the
equity risk premium, the index-level median P/E, the as-of date, and the source of each
value. The cost of equity MUST be computed from these inputs as
`risk_free_rate + beta × equity_risk_premium`. The `MarketEnvironment` MUST be immutable, and
MUST carry an `as_of` date so that a stale macro input is visible rather than silently
current. The cost of equity MUST be recomputed per issuer because it depends on that
issuer's beta; the environment itself supplies the shared inputs.

#### Scenario: Cost of equity follows CAPM from the environment and the issuer beta

- **WHEN** the risk-free rate is 0.07, the equity risk premium is 0.055, and the issuer's
  beta is 1.2
- **THEN** the cost of equity is `0.136`

#### Scenario: Unlevered beta may be used when the issuer is debt-free

- **WHEN** the issuer's total debt is zero and its unlevered beta is available
- **THEN** the unlevered beta is used for the cost of equity
- **THEN** the result records that no relevering was required

#### Scenario: Cost of equity respects the sector profile adjustment

- **WHEN** the active sector profile specifies a cost-of-equity adjustment of -0.01 and the
  CAPM cost of equity is 0.136
- **THEN** the adjusted cost of equity is `0.126`

#### Scenario: Environment inputs are immutable

- **WHEN** code attempts to set the risk-free rate on a `MarketEnvironment`
- **THEN** an `AttributeError` is raised

#### Scenario: Each input records its own source

- **WHEN** a `MarketEnvironment` is inspected
- **THEN** each of the risk-free rate, equity risk premium, and index P/E records the source
  it was read from

---

### Requirement: Market environment is sourced, dated and cached

The system SHALL provide a `MarketEnvironmentProvider` that resolves the market environment,
caches it for a configurable TTL, and records the `as_of` date of every value it returns. A
cached environment that has passed its TTL MUST be refreshed. When the environment cannot be
refreshed, the provider MUST return the most recent cached environment with a staleness
indicator rather than fabricating values. When no environment has ever been resolved, the
provider MUST return `None` so that the caller degrades explicitly.

The provider MUST be an infrastructure concern; the domain MUST NOT perform I/O to obtain
macro inputs.

#### Scenario: Environment is cached across calls within the TTL

- **WHEN** the provider is called twice within the configured TTL
- **THEN** only one resolution is performed
- **THEN** both calls return an equal `MarketEnvironment`

#### Scenario: Expired cache triggers a refresh

- **WHEN** the provider is called after the cached environment's TTL has elapsed
- **THEN** a fresh resolution is performed
- **THEN** the returned environment carries the new `as_of` date

#### Scenario: Failed refresh falls back to the stale cached environment

- **WHEN** a refresh fails and a previously cached environment exists
- **THEN** the cached environment is returned
- **THEN** the result is flagged stale
- **THEN** the `as_of` date of the cached values is preserved

#### Scenario: No environment ever resolved yields None

- **WHEN** the provider has never resolved an environment and resolution fails
- **THEN** the provider returns `None`
- **THEN** no default risk-free rate or equity risk premium is invented

#### Scenario: Domain layer performs no market data I/O

- **WHEN** the valuation domain modules are statically analysed
- **THEN** no module performs an HTTP call or imports an infrastructure market data client

---

### Requirement: Absent market environment degrades the assessment explicitly

When the market environment is unavailable, the system MUST NOT compute a DCF or a
capitalised-growth justified multiple, because both require a cost of equity. In that case
the assessment MUST still be produced from the signals that do not require a discount rate —
relative peer percentiles, leverage, dividend yield, and the Graham number — and MUST record
that the discount-rate-dependent methods were skipped for want of a market environment. The
assessment MUST NOT be reported with a fabricated discount rate.

#### Scenario: Missing environment skips DCF and justified multiple

- **WHEN** the market environment is unavailable
- **THEN** the DCF contribution is unavailable with a reason identifying the missing
  environment
- **THEN** the justified P/E is unavailable
- **THEN** the assessment is still produced

#### Scenario: Remaining signals still score the issuer

- **WHEN** the market environment is unavailable and peer data, leverage, and P/B are
  available
- **THEN** the relative and leverage signals are evaluated
- **THEN** the composite score is computed from those signals

#### Scenario: No fabricated discount rate appears in the output

- **WHEN** the market environment is unavailable
- **THEN** the assessment's DCF assumptions report no discount rate rather than a default
