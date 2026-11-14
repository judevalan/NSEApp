# intrinsic-valuation Specification

## Purpose
Defines the absolute-value half of the valuation model: a two-stage discounted cash flow with a
sensitivity grid, an independent Graham number floor, and a peer-implied fair value built from
the resolved peer set's median multiple, combined by method weights into a single intrinsic
value, its range, and the upside against the current market price. No missing input is ever
substituted with a default, zero, or placeholder: every unavailable method propagates as an
unavailable contribution and is recorded in `data_coverage`.
## Requirements

### Requirement: Two-stage DCF produces a per-share value with an explicit range

The system SHALL provide a discounted cash flow valuation that discounts a projected free
cash flow stream at a cost of equity and returns a per-share value together with a range.
The projection MUST use two stages: an explicit high-growth stage whose growth rate decays
linearly from the issuer's growth rate to the terminal growth rate over the configured
high-growth horizon, followed by a perpetuity stage growing at the terminal rate. The
discount rate MUST be supplied by the caller (see `market-environment`) and MUST NOT be
hardcoded inside the DCF. The terminal growth rate MUST be strictly less than the discount
rate; if it is not, the DCF MUST return an unavailable result rather than a negative or
infinite value. All arithmetic MUST use `Decimal`.

The DCF MUST return a `DcfResult` carrying `value_per_share`, `low`, `high`, the projection
periods, the discount rate, the terminal growth rate, the high-growth rate, and the free
cash flow used. `low` and `high` MUST be derived from a sensitivity grid over the discount
rate and terminal growth rate, not from an arbitrary margin.

#### Scenario: DCF of a stable compounder returns a positive per-share value

- **WHEN** the DCF is evaluated with base free cash flow of 100, discount rate 0.12,
  high-growth rate 0.10, terminal growth rate 0.04, and 5 high-growth years followed by
  perpetuity
- **THEN** `value_per_share` is positive
- **THEN** `low` is less than or equal to `value_per_share` and `high` is greater than or
  equal to `value_per_share`

#### Scenario: Sensitivity grid widens the range as assumptions vary

- **WHEN** the DCF is evaluated across a discount rate grid and a terminal growth grid
- **THEN** `low` equals the minimum grid cell value and `high` equals the maximum grid cell
  value
- **THEN** `low` is strictly less than `high` whenever the grid spans more than one
  discount rate value

#### Scenario: Terminal growth at or above the discount rate yields no value

- **WHEN** the DCF is evaluated with discount rate 0.10 and terminal growth rate 0.10
- **THEN** the result is unavailable (`value_per_share is None`)
- **THEN** no exception is raised and no negative or infinite value is returned

#### Scenario: Zero free cash flow yields no value

- **WHEN** the DCF is evaluated with base free cash flow of 0
- **THEN** the result is unavailable (`value_per_share is None`)

#### Scenario: Negative free cash flow is treated as unavailable

- **WHEN** the DCF is evaluated with base free cash flow of -50
- **THEN** the result is unavailable and the reason identifies negative cash flow

---

### Requirement: Graham number provides an independent book-and-earnings floor

The system SHALL provide a Graham number valuation computing
`sqrt(22.5 × EPS × BVPS)`. The computation MUST return an unavailable result when EPS or
BVPS is non-positive, and MUST NOT substitute zero for a missing input. The Graham number
MUST be computed independently of the DCF so that it can serve as a triangulation component
and a downside sanity bound.

#### Scenario: Positive EPS and BVPS produce a valid Graham number

- **WHEN** the Graham number is computed with EPS 20 and BVPS 100
- **THEN** the result equals `sqrt(22.5 × 20 × 100)` = `sqrt(45000)` within `Decimal`
  tolerance

#### Scenario: Loss-making issuer yields no Graham number

- **WHEN** the Graham number is computed with EPS -5 and BVPS 100
- **THEN** the result is unavailable

#### Scenario: Negative book value yields no Graham number

- **WHEN** the Graham number is computed with EPS 10 and BVPS -20
- **THEN** the result is unavailable

---

### Requirement: Peer-implied fair value uses the sector median multiple

The system SHALL provide a peer-implied fair value that multiplies a forward earnings per
share estimate by the resolved peer set's median P/E. The peer median MUST be computed from
the peer set supplied by `sector-benchmarking` and MUST NOT fall back to a hardcoded
constant. When the peer set contains fewer than the configured minimum number of peers with
a usable P/E, the peer-implied value MUST be reported as unavailable. The result MUST be
marked as a *relative* estimate so it is never presented as an absolute intrinsic value.

#### Scenario: Peer-implied value applies the peer median P/E

- **WHEN** the peer-implied value is computed with forward EPS 30 and a peer set whose
  median P/E is 20
- **THEN** the implied fair value is `600`
- **THEN** the result is flagged as a relative estimate

#### Scenario: Insufficient peers yields no peer-implied value

- **WHEN** the peer-implied value is computed with fewer than the configured minimum number
  of peers carrying a usable P/E
- **THEN** the result is unavailable

#### Scenario: Negative forward EPS yields no peer-implied P/E value

- **WHEN** the peer-implied value is computed with forward EPS -4
- **THEN** the P/E based result is unavailable

---

### Requirement: Intrinsic value triangulates methods and publishes upside

The system SHALL combine the available intrinsic value methods into a single intrinsic value
using the method weights supplied by the active `SectorValuationProfile`. The combination
MUST use only the methods that produced a value, and the weights of the unavailable methods
MUST be redistributed proportionally across the remaining methods so that the available
weights sum to one. If no method produced a value, the intrinsic value MUST be reported as
unavailable. The result MUST publish `intrinsic_value`, `intrinsic_low`, `intrinsic_high`,
`upside_pct`, and the per-method contributions.

`upside_pct` MUST be computed as `(intrinsic_value - price) / price` and MUST be unavailable
when either the intrinsic value or the current price is unavailable or non-positive. The
intrinsic range MUST be the union of each contributing method's own range, so the published
low and high are never narrower than the widest contributing method.

#### Scenario: Available methods are combined with redistributed weights

- **WHEN** the DCF returns 100, the Graham number returns 140, the peer-implied value is
  unavailable, and the method weights are DCF 0.5 / Graham 0.2 / Peer 0.3
- **THEN** `intrinsic_value` equals `(100 × 0.5 + 140 × 0.2) / (0.5 + 0.2)` = `114.28…`
- **THEN** the method contributions report DCF 0.625, Graham 0.375, and Peer 0.0

#### Scenario: No available methods yields no intrinsic value

- **WHEN** the DCF, the Graham number, and the peer-implied value are all unavailable
- **THEN** `intrinsic_value` is `None` and `upside_pct` is `None`
- **THEN** the assessment is still produced, carrying the relative signals only

#### Scenario: Upside is computed against the current price

- **WHEN** the intrinsic value is 120 and the current price is 100
- **THEN** `upside_pct` equals `0.2`

#### Scenario: Missing price yields no upside

- **WHEN** the intrinsic value is 120 and the current price is unavailable
- **THEN** `upside_pct` is `None`

#### Scenario: Published range is at least as wide as the widest contributing method

- **WHEN** the DCF range is 80 to 130 and the Graham number has no range
- **THEN** `intrinsic_low` is at most 80 and `intrinsic_high` is at least 130

---

### Requirement: Intrinsic value never fabricates inputs

The intrinsic value subsystem MUST NOT substitute a default, zero, or placeholder value for
any missing financial input. Every unavailable input MUST propagate as an unavailable
contribution, and the assessment's `data_coverage` MUST record which inputs were missing.
This requirement exists because the prior model substituted `Debt(0)` for missing debt
(`src/clients/yahoo_finance.py:507`) and dropped the whole aggregate rather than scoring the
evidence it did have.

#### Scenario: Missing free cash flow does not become zero free cash flow

- **WHEN** the intrinsic value is requested and `free_cash_flow` is unavailable
- **THEN** the DCF contribution is unavailable
- **THEN** `data_coverage` lists `free_cash_flow` as missing

#### Scenario: Missing market capitalisation is not treated as zero

- **WHEN** leverage-based signals are evaluated and `market_cap` is unavailable
- **THEN** the leverage signal is unavailable rather than evaluated against a zero denominator
