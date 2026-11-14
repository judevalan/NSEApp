# valuation-assessment Specification

## Purpose
Defines the `ValuationAssessment` produced by the valuation context: the final score
(undervalued, fairly valued, overvalued), the evidence and reasons behind it, confidence and
data coverage, plus the intrinsic-value and assumption detail. The assessment is the stable
output contract between the valuation domain and the API layer, so a change to its fields is
a cross-context change.
## Requirements

### Requirement: ValuationScore enum represents three assessment outcomes

The system SHALL provide a `ValuationScore` enum with exactly three members: `UNDERVALUED`,
`FAIRLY_VALUED`, and `OVERVALUED`. `ValuationScore` MUST inherit from both `str` and `Enum`
so that each member is directly comparable to its string representation without extra
conversion. Constructing a `ValuationScore` from an unknown string MUST raise `ValueError`.

#### Scenario: UNDERVALUED member compares equal to its string
- **WHEN** `ValuationScore.UNDERVALUED` is compared to the string `"UNDERVALUED"`
- **THEN** the comparison returns `True` (`ValuationScore.UNDERVALUED == "UNDERVALUED"`)

#### Scenario: FAIRLY_VALUED member compares equal to its string
- **WHEN** `ValuationScore.FAIRLY_VALUED` is compared to the string `"FAIRLY_VALUED"`
- **THEN** the comparison returns `True` (`ValuationScore.FAIRLY_VALUED == "FAIRLY_VALUED"`)

#### Scenario: OVERVALUED member compares equal to its string
- **WHEN** `ValuationScore.OVERVALUED` is compared to the string `"OVERVALUED"`
- **THEN** the comparison returns `True` (`ValuationScore.OVERVALUED == "OVERVALUED"`)

#### Scenario: Invalid string raises ValueError
- **WHEN** code attempts to construct a `ValuationScore` from an unrecognised string
  (e.g. `ValuationScore("UNKNOWN")`)
- **THEN** a `ValueError` is raised

#### Scenario: ValuationScore is usable as a dict key
- **WHEN** a `ValuationScore` member is used as a dictionary key
- **THEN** the dict lookup succeeds without error (enum is hashable)

---

### Requirement: ValuationAssessment aggregate encapsulates a complete valuation judgment

The system SHALL provide a `ValuationAssessment` aggregate that holds a complete valuation
judgment for a stock. `ValuationAssessment` MUST hold: `score` (`ValuationScore`), `reason`
(`str`), `confidence` (`int`, 0–100 inclusive), `intrinsic_value`, `intrinsic_low`,
`intrinsic_high`, `upside_pct`, `composite_score`, `contributions` (list of `Contribution`),
`method_weights`, `peer_percentiles`, `data_coverage`, and `dcf_assumptions`. All of these
MUST be read-only after construction; mutation MUST raise `AttributeError`. Numeric fields
MUST be `Decimal` or `None`, and `None` MUST mean "not available" rather than zero — no
missing input may be represented as `0`, `0.0`, or an empty string.

`reason` MUST be non-empty; an empty string MUST raise `ValueError`. `confidence` MUST be
between 0 and 100 inclusive; any value outside that range MUST raise `ValueError`. When both
the composite score and the upside are unavailable, the assessment MUST still be produced and
MUST NOT claim a directional valuation.

#### Scenario: ValuationAssessment is created with valid inputs

- **WHEN** a `ValuationAssessment` is instantiated with `score=ValuationScore.UNDERVALUED`,
  a non-empty `reason`, and `confidence=85`
- **THEN** `score`, `reason`, and `confidence` are accessible and match the provided values
- **THEN** the intrinsic value, composite, contributions, weights, coverage, and DCF
  assumption fields are also present

#### Scenario: Intrinsic value, upside and composite are exposed

- **WHEN** an assessment is produced for a stock with a computed intrinsic value
- **THEN** `intrinsic_value`, `intrinsic_low`, `intrinsic_high`, and `upside_pct` are
  populated
- **THEN** `composite_score` is populated with a value in `[-1, +1]`
- **THEN** `contributions` is a non-empty list when any signal was available

#### Scenario: Unavailable numeric fields are None, never zero

- **WHEN** no intrinsic value method produced a value
- **THEN** `intrinsic_value`, `intrinsic_low`, `intrinsic_high`, and `upside_pct` are `None`
- **THEN** none of them is `0` or `Decimal(0)`

#### Scenario: Empty reason is rejected

- **WHEN** a `ValuationAssessment` is instantiated with an empty string as `reason`
- **THEN** a `ValueError` is raised indicating `reason` must not be empty

#### Scenario: Confidence below zero is rejected

- **WHEN** a `ValuationAssessment` is instantiated with `confidence=-1`
- **THEN** a `ValueError` is raised indicating `confidence` must be between 0 and 100

#### Scenario: Confidence above 100 is rejected

- **WHEN** a `ValuationAssessment` is instantiated with `confidence=101`
- **THEN** a `ValueError` is raised indicating `confidence` must be between 0 and 100

#### Scenario: Confidence of exactly 0 is accepted

- **WHEN** a `ValuationAssessment` is instantiated with `confidence=0`
- **THEN** the object is created successfully with `confidence` equal to `0`

#### Scenario: Confidence of exactly 100 is accepted

- **WHEN** a `ValuationAssessment` is instantiated with `confidence=100`
- **THEN** the object is created successfully with `confidence` equal to `100`

#### Scenario: score attribute mutation is prevented

- **WHEN** code attempts to set the `score` attribute on an existing `ValuationAssessment`
- **THEN** an `AttributeError` is raised

#### Scenario: reason attribute mutation is prevented

- **WHEN** code attempts to set the `reason` attribute on an existing `ValuationAssessment`
- **THEN** an `AttributeError` is raised

#### Scenario: confidence attribute mutation is prevented

- **WHEN** code attempts to set the `confidence` attribute on an existing `ValuationAssessment`
- **THEN** an `AttributeError` is raised

#### Scenario: intrinsic value attribute mutation is prevented

- **WHEN** code attempts to set the `intrinsic_value` attribute on an existing
  `ValuationAssessment`
- **THEN** an `AttributeError` is raised

#### Scenario: No directional claim without evidence

- **WHEN** both the composite score and the upside are unavailable
- **THEN** the assessment is still produced
- **THEN** `score` is not `UNDERVALUED` and is not `OVERVALUED`
- **THEN** `reason` states that insufficient data was available to judge direction

---

### Requirement: Confidence level reflects evidence strength and peer dispersion

The system SHALL interpret `confidence` as the strength of the evidence supporting the
recorded `score`, derived from the availability-weighted data coverage, the agreement in
direction among independent evidence sources, and the tightness of the peer distribution the
relative signals were scored against. A `confidence` of `100` SHALL mean full data coverage,
unanimous agreement among available signals, and zero peer dispersion. A `confidence` of `0`
SHALL mean the evidence provides no support for the recorded score, and MUST still be a valid
`ValuationAssessment`. Confidence MUST be discounted by peer dispersion via
`1 - interquartile_range / peer_median` clamped to `[0, 1]`, so the same signal scored against
a noisy peer group earns strictly less confidence than against a tight one. Fractional
confidence values computed during scoring MUST be rounded to the nearest integer before being
stored. A `confidence` of `100` MUST NOT be reachable while any evidence is missing.

#### Scenario: Confidence of 100 requires full coverage and tight dispersion

- **WHEN** a `ValuationAssessment` is instantiated with `confidence=100`
- **THEN** `assessment.confidence` equals `100`, representing full coverage with unanimous
  agreement and no peer dispersion

#### Scenario: Confidence of 0 is valid despite absent supporting evidence

- **WHEN** a `ValuationAssessment` is instantiated with `score=ValuationScore.UNDERVALUED`,
  a non-empty `reason`, and `confidence=0`
- **THEN** the object is created successfully with `confidence` equal to `0`

#### Scenario: Missing evidence makes 100 unreachable

- **WHEN** at least one signal is unavailable, or `data_coverage` is below 1.0
- **THEN** the computed confidence is strictly less than 100
- **THEN** the assessment cannot carry confidence 100

#### Scenario: Wide peer dispersion reduces confidence

- **WHEN** two otherwise identical assessments are scored against peer groups with
  interquartile range over median of 0.6 and 0.1 respectively
- **THEN** the assessment scored against the wider dispersion has strictly lower confidence

#### Scenario: Fractional confidence is rounded to nearest integer

- **WHEN** a scoring computation yields a raw confidence of `66.6` and the result is rounded
  before constructing `ValuationAssessment`
- **THEN** the `ValuationAssessment` is created with `confidence=67`

#### Scenario: Confidence is clamped to the valid range

- **WHEN** the dispersion discount or the coverage factor would drive confidence outside
  `[0, 100]`
- **THEN** the stored confidence is within `[0, 100]`

---

### Requirement: ScoringReason is human-readable and auditable

The system SHALL require that the `reason` field of `ValuationAssessment` is a
human-readable, non-empty summary of the judgment, and that the *numeric* evidence backing it
is carried in structured fields rather than packed into the string. `reason` MUST NOT exceed
500 characters; any `reason` longer than 500 characters MUST raise `ValueError`. Each
`Contribution` in `contributions` MUST carry the signal name, the raw value, the normalised
score, the base weight, the availability flag, the effective weight, and the weighted
contribution; `method_weights` MUST report the weight actually applied to each intrinsic
value method including the zero applied to unavailable methods; `peer_percentiles` MUST
report each multiple's percentile against its peer distribution; and `dcf_assumptions` MUST
report the discount rate, high-growth rate, terminal growth rate, and projection horizon used,
or record that no discount rate was available.

The mandated `"P/E <value> (< <threshold>) + P/B <value> (< <threshold>) + ..."` format is
replaced by: relative multiples are described against their **peer** distribution rather than
a fixed threshold, leverage is described as a **ratio to market capitalisation** against the
sector benchmark, and skipped signals are named explicitly. A reader MUST be able to audit
every number in the judgment from the structured fields alone.

#### Scenario: Reason is a non-empty generated summary

- **WHEN** an assessment is produced
- **THEN** `reason` is a non-empty string within 500 characters
- **THEN** the reason names the sectors/peers and the intrinsic value where available

#### Scenario: Relative multiples are described against the peer distribution

- **WHEN** a P/E relative signal is reported
- **THEN** the reported basis is the peer median and percentile, not a fixed absolute
  threshold
- **THEN** `peer_percentiles` carries the P/E percentile and the peer sample size

#### Scenario: Leverage is described as a ratio, not an absolute amount

- **WHEN** the leverage signal is reported
- **THEN** the leverage ratio and the sector benchmark are reported
- **THEN** no absolute rupee debt threshold appears as the decision basis

#### Scenario: Skipped signals are named explicitly

- **WHEN** a signal was unavailable
- **THEN** its `Contribution` has `availability` false and a non-empty reason
- **THEN** the reason string names the skipped evidence

#### Scenario: Method weights report zero for unavailable methods

- **WHEN** the peer-implied method was unavailable
- **THEN** `method_weights` reports a weight of `0` for that method
- **THEN** the DCF and Graham weights are reported renormalized to sum to one

#### Scenario: DCF assumptions are reported or explicitly absent

- **WHEN** a DCF was computed
- **THEN** `dcf_assumptions` reports the discount rate, high-growth rate, terminal growth
  rate, and horizon
- **WHEN** no DCF was computed
- **THEN** `dcf_assumptions` reports that no discount rate was available rather than a
  placeholder rate

#### Scenario: Reason string within 500 characters is accepted

- **WHEN** a `ValuationAssessment` is instantiated with a `reason` string of exactly 500
  characters
- **THEN** the object is created successfully

#### Scenario: Reason string exceeding 500 characters is rejected

- **WHEN** a `ValuationAssessment` is instantiated with a `reason` string of 501 characters
- **THEN** a `ValueError` is raised indicating the reason must not exceed 500 characters
