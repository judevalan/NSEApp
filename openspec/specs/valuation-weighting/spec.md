# valuation-weighting Specification

## Purpose
Defines how individual valuation signals become a single judgment. Each signal carries a
normalised score in `[-1, +1]` and a base weight; effective weights are renormalized across the
available signals so that missing evidence dilutes rather than silently vanishes, and the
signed composite is banded into the three `ValuationScore` outcomes using per-sector band
boundaries. Confidence is derived from data coverage, agreement among independent evidence
sources, and a peer-dispersion discount, so a score of `100` is unreachable while any evidence
is missing.
## Requirements

### Requirement: Composite score is a weighted sum of signed signals

The system SHALL aggregate all available valuation signals into a single `composite_score` in
the closed interval `[-1, +1]`, where `-1` is maximally overvalued and `+1` is maximally
undervalued. Each signal MUST carry a normalised score in `[-1, +1]` and a weight. The
composite score MUST be the weight-normalised sum of the effective weighted signal scores,
and the effective weights of the contributing signals MUST sum to exactly one. The composite
score MUST NOT be derived from a count of boolean passes.

Every signal MUST contribute a `Contribution` recording the signal name, its raw value, its
normalised score, its base weight, its availability, its effective weight, and its weighted
contribution, so that the aggregate is fully auditable without re-running the calculation.

#### Scenario: Composite is the normalised weighted sum of available signals

- **WHEN** three signals with normalised scores 1.0, 0.0 and -1.0 carry equal base weights
  and are all available
- **THEN** the composite score is `0.0`
- **THEN** the three contributions each report an effective weight of one third

#### Scenario: Composite is bounded to the closed unit interval

- **WHEN** every available signal has a normalised score of 1.0
- **THEN** the composite score is `1.0`
- **WHEN** every available signal has a normalised score of -1.0
- **THEN** the composite score is `-1.0`
- **THEN** the composite score never falls outside `[-1, +1]`

#### Scenario: Contributions sum to the composite score

- **WHEN** any assessment is produced
- **THEN** the sum of every contribution's `weighted_contribution` equals the
  `composite_score` within `Decimal` tolerance

#### Scenario: Every contribution records its own audit trail

- **WHEN** any contribution is inspected
- **THEN** it carries the signal name, raw value, normalised score, base weight, availability
  flag, effective weight, and weighted contribution

---

### Requirement: Missing evidence dilutes through weight renormalization, not silent drop

The system SHALL compute each signal's effective weight as
`base_weight × availability_weight`, then renormalize so that the effective weights of the
*available* signals sum to one. A signal whose required input is unavailable MUST be excluded
from the numerator and MUST NOT be counted as a failure — its base weight is redistributed
across the remaining signals. Unavailable signals MUST still be reported in the
contributions list with `availability` false and a reason, so their absence is visible.

Data coverage MUST be reported as the fraction of total base weight that was available, and
MUST cap the confidence: when coverage falls below the configured floor, confidence MUST be
reduced proportionally. This satisfies the existing requirement that a stock with strong
P/E, P/B and low debt but no P/CF data must not be flagged `UNDERVALUED` at confidence 100,
without resorting to counting the missing signal as a failing one.

#### Scenario: Missing signal redistributes its weight

- **WHEN** P/CF is unavailable and the base weights are P/E 0.4, P/B 0.3, P/CF 0.2,
  leverage 0.1
- **THEN** the effective weights of P/E, P/B and leverage are `0.5714…`, `0.4285…` and
  `0.1428…` respectively
- **THEN** the P/CF contribution reports `availability` false with a reason
- **THEN** the available effective weights sum to one

#### Scenario: Missing signal is not counted as a failure

- **WHEN** the P/CF signal is unavailable and every other available signal is favourable
- **THEN** the composite score is computed only from the available signals
- **THEN** the P/CF signal contributes nothing to the composite score
- **THEN** the composite score is not penalised by the absence

#### Scenario: Low coverage reduces confidence proportionally

- **WHEN** the available base weight totals 0.55 and the coverage floor is 0.6
- **THEN** `data_coverage` equals 0.55
- **THEN** confidence is reduced below the value it would take at full coverage

#### Scenario: All signals unavailable yields no composite score

- **WHEN** every signal is unavailable
- **THEN** `composite_score` is `None`
- **THEN** the assessment is still produced, carrying the score derived from the intrinsic
  value upside or, absent that, an `INSUFFICIENT_DATA` treatment that MUST NOT be reported
  as `UNDERVALUED`

---

### Requirement: Score bands map the composite to the three valuation outcomes

The system SHALL map the composite score onto the three `ValuationScore` outcomes using
configurable band boundaries on the active sector profile. `UNDERVALUED` MUST be assigned for
a composite at or above the undervalued band, `OVERVALUED` for a composite at or below the
overvalued band, and `FAIRLY_VALUED` in between. The band boundaries MUST be reported on the
assessment so the mapping is inspectable. When the composite score is unavailable, the score
MUST be derived from the intrinsic value upside band, and when that is also unavailable, the
score MUST NOT be reported as an undervaluation or overvaluation.

#### Scenario: Composite at the undervalued boundary yields UNDERVALUED

- **WHEN** the composite score is 0.30 and the undervalued band is 0.30
- **THEN** the score is `UNDERVALUED`

#### Scenario: Composite inside the neutral band yields FAIRLY_VALUED

- **WHEN** the composite score is 0.05 and the bands are 0.30 and -0.30
- **THEN** the score is `FAIRLY_VALUED`

#### Scenario: Composite at the overvalued boundary yields OVERVALUED

- **WHEN** the composite score is -0.30 and the overvalued band is -0.30
- **THEN** the score is `OVERVALUED`

#### Scenario: Bands come from the sector profile

- **WHEN** a sector profile sets an undervalued band of 0.45 and a ticker in that sector has
  a composite score of 0.35
- **THEN** the score is `FAIRLY_VALUED` even though 0.35 would be `UNDERVALUED` under the
  default bands

#### Scenario: Missing composite falls back to upside banding

- **WHEN** the composite score is unavailable and the intrinsic value upside is 0.40
- **THEN** the score is derived from the upside band and the assessment records that the
  composite was unavailable

#### Scenario: Neither composite nor upside available yields no directional claim

- **WHEN** both the composite score and the intrinsic value upside are unavailable
- **THEN** the score is not `UNDERVALUED` and not `OVERVALUED`
- **THEN** the reason states that insufficient data was available to judge direction

---

### Requirement: Confidence reflects evidence strength and peer dispersion, not boolean agreement

The system SHALL compute confidence as a percentage in `[0, 100]` derived from: the
availability-weighted data coverage, the number of independent evidence sources that agree in
direction, and the tightness of the peer distribution the relative signals were scored
against. Confidence MUST be discounted by peer dispersion via
`1 - interquartile_range / peer_median` (clamped to `[0, 1]`) so that a signal scored against
a wide, noisy peer group earns lower confidence than the same signal against a tight group.
Confidence MUST be rounded to the nearest integer before storage. Under this definition a
confidence of `100` means full coverage with tight peer dispersion and unanimous agreement —
it MUST NOT be reachable while any evidence is missing.

#### Scenario: Full coverage with tight dispersion and agreement yields 100

- **WHEN** data coverage is 1.0, every available signal agrees in direction, and the peer
  interquartile range is 0 relative to the peer median
- **THEN** confidence is 100

#### Scenario: Missing evidence prevents a confidence of 100

- **WHEN** data coverage is less than 1.0
- **THEN** confidence is strictly less than 100

#### Scenario: Wide peer dispersion reduces confidence

- **WHEN** two assessments have identical coverage and agreement but one is scored against a
  peer group whose interquartile range over median is 0.6 and the other against 0.1
- **THEN** the assessment scored against the wider dispersion has strictly lower confidence

#### Scenario: Conflicting evidence reduces confidence

- **WHEN** available signals are split between favourable and unfavourable directions
- **THEN** confidence is strictly lower than when all available signals agree

#### Scenario: Fractional confidence is rounded to the nearest integer

- **WHEN** the computed confidence is 66.6
- **THEN** the stored confidence is 67

#### Scenario: Confidence is clamped to the valid range

- **WHEN** a dispersion term or coverage factor would drive confidence below 0 or above 100
- **THEN** the stored confidence is within `[0, 100]`
