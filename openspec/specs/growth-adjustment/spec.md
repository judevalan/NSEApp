# growth-adjustment Specification

## Purpose
Defines the growth half of the valuation model: a justified P/E derived as `payout_ratio × (1 +
g) / (ke - g)`, a PEG screen compared against the sector benchmark, and the economic-quality
gate (`ROIC > WACC`) that decides whether a growth premium is earned at all. Growth-adjusted
multiples are available only for issuers with positive earnings, so a loss-maker is still
assessed on the earnings-independent evidence rather than being dropped from the model
entirely.
## Requirements

### Requirement: Justified multiple is derived from growth, payout and cost of equity

The system SHALL compute a justified P/E as `payout_ratio × (1 + g) / (ke - g)`, where `g`
is the sustainable growth rate, `ke` is the cost of equity, and `payout_ratio` is
`1 - reinvestment_rate`. The justified multiple MUST be reported alongside the sector
benchmark multiple so the growth premium or discount is explicit. When `ke` is less than or
equal to `g`, the justified multiple MUST be reported as unavailable rather than as a
negative or infinite number. When the payout ratio is unavailable, the sector profile's
default payout ratio MUST be used and the fact that it was defaulted MUST be recorded in the
growth adjustment result.

#### Scenario: Justified multiple exceeds the sector benchmark for a high-growth issuer

- **WHEN** the cost of equity is 0.12, the sustainable growth rate is 0.10, and the payout
  ratio is 0.4
- **THEN** the justified P/E is `0.4 × 1.10 / (0.12 - 0.10)` = `22`
- **THEN** a sector benchmark P/E of 18 yields a positive growth premium

#### Scenario: Cost of equity at or below growth yields no justified multiple

- **WHEN** the cost of equity is 0.10 and the sustainable growth rate is 0.10
- **THEN** the justified P/E is unavailable
- **THEN** no exception is raised

#### Scenario: Missing payout ratio falls back to the profile default and is recorded

- **WHEN** the payout ratio is unavailable and the active profile's default payout ratio is
  0.35
- **THEN** the justified P/E is computed using 0.35
- **THEN** the result records that the payout ratio was defaulted

#### Scenario: High growth with high payout is inconsistent and reported

- **WHEN** the sustainable growth rate is 0.20 and the payout ratio is 0.9
- **THEN** the implied reinvestment rate is recorded as 0.1
- **THEN** the implied internal growth rate `0.1 × return_on_equity` is compared against the
  supplied growth rate and the inconsistency is flagged on the result

---

### Requirement: Growth premium is gated on economic quality

The system SHALL grant a growth premium only when the issuer's return on invested capital
exceeds its weighted average cost of capital. When `ROIC` is unavailable, or when
`ROIC <= WACC`, the growth premium MUST be capped at the sector benchmark multiple — the
system MUST NOT pay for growth that destroys or fails to create value. The gate MUST be
applied before the justified multiple is used as a valuation anchor, and the outcome of the
gate MUST be reported so a capped premium is not mistaken for an uncapped one.

#### Scenario: Growth premium is granted when ROIC exceeds WACC

- **WHEN** `ROIC` is 0.18 and `WACC` is 0.11
- **THEN** the growth premium is granted
- **THEN** the justified multiple may exceed the sector benchmark

#### Scenario: Growth premium is capped when ROIC does not exceed WACC

- **WHEN** `ROIC` is 0.08 and `WACC` is 0.12
- **THEN** the growth premium is capped at the sector benchmark multiple
- **THEN** the result records that the quality gate capped the premium

#### Scenario: Missing ROIC caps the growth premium conservatively

- **WHEN** `ROIC` is unavailable
- **THEN** the growth premium is capped at the sector benchmark multiple
- **THEN** the result records that the quality gate could not be evaluated

#### Scenario: ROIC equal to WACC does not earn a premium

- **WHEN** `ROIC` is 0.11 and `WACC` is 0.11
- **THEN** the growth premium is capped at the sector benchmark multiple

---

### Requirement: PEG screen compares growth-adjusted multiple to the sector

The system SHALL compute the PEG ratio as the stock's P/E divided by its growth rate, in
percent form, and compare it against the active sector profile's PEG benchmark. The PEG
comparison MUST be unavailable when either the P/E or the growth rate is unavailable or
non-positive. A PEG below the sector benchmark MUST be favourable and a PEG above it MUST be
unfavourable. PEG MUST be reported as a relative signal and MUST NOT be combined with the
justified-multiple signal to double-count growth.

#### Scenario: Low PEG is favourable relative to the sector

- **WHEN** the P/E is 15 and the growth rate is 0.20 and the sector PEG benchmark is 1.0
- **THEN** the PEG is `0.75`
- **THEN** the PEG signal is favourable

#### Scenario: High PEG is unfavourable relative to the sector

- **WHEN** the P/E is 40 and the growth rate is 0.10 and the sector PEG benchmark is 1.0
- **THEN** the PEG is `4.0`
- **THEN** the PEG signal is unfavourable

#### Scenario: Negative growth yields no PEG signal

- **WHEN** the P/E is 20 and the growth rate is -0.05
- **THEN** the PEG signal is unavailable

#### Scenario: Zero growth yields no PEG signal

- **WHEN** the P/E is 20 and the growth rate is 0
- **THEN** the PEG signal is unavailable and is not treated as favourably or unfavourably

---

### Requirement: Growth adjustment is skipped for issuers without meaningful earnings

The system SHALL skip every growth-adjusted multiple for an issuer whose trailing earnings
per share is non-positive. When earnings per share is non-positive, the system MUST NOT
compute a justified P/E, a PEG ratio, or a peer-implied P/E value; those signals MUST be
reported as unavailable with a reason identifying non-positive earnings. Other signals that
do not depend on earnings — leverage, P/B, dividend yield, free cash flow, sector
percentiles of other multiples — MUST still be evaluated so the issuer is assessed on the
evidence that exists.

This requirement makes the prior spec intent reachable: the previous model rejected
non-positive P/E at the value-object level, which caused the entire `FinancialMetrics`
aggregate to be discarded and the company to receive no assessment at all.

#### Scenario: Loss-making issuer is still assessed on non-earnings signals

- **WHEN** a ticker has EPS -5, a valid P/B, positive market capitalisation and a low
  leverage ratio
- **THEN** the assessment is produced rather than being omitted
- **THEN** the P/B and leverage signals are evaluated
- **THEN** the justified P/E, PEG, and peer-implied P/E signals are unavailable with a
  reason identifying non-positive earnings

#### Scenario: Justified multiple is skipped for negative earnings

- **WHEN** the growth adjustment is evaluated for a ticker with EPS -5
- **THEN** no justified P/E is produced
- **THEN** the result records the non-positive earnings reason

#### Scenario: Zero earnings is treated like negative earnings

- **WHEN** a ticker has EPS 0
- **THEN** the growth-adjusted multiple signals are unavailable
- **THEN** the assessment is still produced from the remaining signals
