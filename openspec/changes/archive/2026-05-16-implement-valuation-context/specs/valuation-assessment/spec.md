# valuation-assessment Specification

**Constitution refs**: `spec.md §3.3` (ValuationAssessment aggregate)

## ADDED Requirements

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
(`str`), and `confidence` (`int`, 0–100 inclusive). `reason` MUST be non-empty; an empty
string MUST raise `ValueError`. `confidence` MUST be between 0 and 100 inclusive; any value
outside that range MUST raise `ValueError`. All three attributes MUST be read-only after
construction; mutation MUST raise `AttributeError`.

#### Scenario: ValuationAssessment is created with valid inputs
- **WHEN** a `ValuationAssessment` is instantiated with `score=ValuationScore.UNDERVALUED`,
  a non-empty `reason`, and `confidence=85`
- **THEN** all three attributes are accessible and match the provided values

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

---

### Requirement: Confidence level reflects metric alignment

The system SHALL interpret `confidence` as the percentage of assessed metrics that support
the recorded `score`. A `confidence` of `100` SHALL mean all metrics align with the score.
A `confidence` of `0` SHALL mean no metrics support the score (all metrics conflict), and
MUST still be a valid `ValuationAssessment`. Fractional confidence values computed during
scoring MUST be rounded to the nearest integer before being stored.

#### Scenario: Confidence of 100 represents full metric alignment
- **WHEN** a `ValuationAssessment` is instantiated with `confidence=100`
- **THEN** `assessment.confidence` equals `100`, representing that all metrics align with the score

#### Scenario: Confidence of 0 is valid despite full metric conflict
- **WHEN** a `ValuationAssessment` is instantiated with `score=ValuationScore.UNDERVALUED`,
  a non-empty `reason`, and `confidence=0`
- **THEN** the object is created successfully with `confidence` equal to `0`

#### Scenario: Confidence of 75 represents three-quarter metric alignment
- **WHEN** a `ValuationAssessment` is instantiated with `confidence=75`
- **THEN** `assessment.confidence` equals `75`, representing 75% of metrics supporting the assessment

#### Scenario: Fractional confidence is rounded to nearest integer
- **WHEN** a scoring computation yields a raw confidence of `66.7` (e.g. 2 out of 3 metrics align)
  and the result is rounded before constructing `ValuationAssessment`
- **THEN** the `ValuationAssessment` is created with `confidence=67`

---

### Requirement: ScoringReason is human-readable and auditable

The system SHALL require that the `reason` field of `ValuationAssessment` is a human-readable
string that includes each metric value alongside its threshold comparison, making the
assessment fully auditable without requiring access to raw data. The `reason` string MUST
follow the format pattern:
`"P/E <value> (< <threshold>) + P/B <value> (< <threshold>) + P/CF <value> (< <threshold>) = <SCORE>"`.
The `reason` string MUST NOT exceed 500 characters; any `reason` longer than 500 characters
MUST raise `ValueError`.

#### Scenario: Reason string follows the prescribed auditable format
- **WHEN** a `ValuationAssessment` is instantiated with
  `reason="P/E 12 (< 15) + P/B 0.8 (< 1) + P/CF 6 (< 10) = UNDERVALUED"`
- **THEN** the object is created successfully and `assessment.reason` equals that string verbatim

#### Scenario: Reason string includes metric values and threshold comparisons
- **WHEN** a `ValuationAssessment` reason is inspected after construction
- **THEN** it contains at least one metric value paired with a threshold comparison
  (e.g. a substring matching the pattern `"P/E <number> (< <number>)"`)

#### Scenario: Reason string within 500 characters is accepted
- **WHEN** a `ValuationAssessment` is instantiated with a `reason` string of exactly 500 characters
- **THEN** the object is created successfully

#### Scenario: Reason string exceeding 500 characters is rejected
- **WHEN** a `ValuationAssessment` is instantiated with a `reason` string of 501 characters
- **THEN** a `ValueError` is raised indicating the reason must not exceed 500 characters
