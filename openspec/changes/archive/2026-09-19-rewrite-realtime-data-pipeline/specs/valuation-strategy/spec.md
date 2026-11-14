# Capability: valuation-strategy

## MODIFIED Requirements

### Requirement: A single canonical NormalValuationStrategy exists in the consolidated context

The system SHALL provide exactly ONE production `NormalValuationStrategy` implementation.
It MUST define the MVP thresholds: P/E < 15, P/B < 1.0, P/CF < 5.0, and debt below the
high-leverage threshold, all four required simultaneously for `UNDERVALUED`. Confidence
SHALL be `round((aligned_metrics / total_metrics) * 100)`. The old duplicate contract
lived in `src.valuation_analysis`; that package SHALL be removed and MUST NOT be
referenced by production code.

#### Scenario: All four thresholds aligned yields UNDERVALUED at 100

- **WHEN** the canonical strategy assesses metrics with P/E=12, P/B=0.8, P/CF=4, low debt
- **THEN** the score is `UNDERVALUED` and confidence is `100`

#### Scenario: The consolidated package is the only production source

- **WHEN** production code is imported and scanned for the strategy class
- **THEN** `src.valuation_analysis` is not importable and no production module references it

### Requirement: Valuation edge cases are handled without false assurances

The strategy SHALL document and handle: negative or near-zero EPS (skip P/E signal),
fresh IPOs with no P/CF history (P/CF aligned is unknown, not aligned), and extreme debt.
None of these edge cases SHALL yield `UNDERVALUED` with confidence `100` when evidence is
missing.

#### Scenario: Missing P/CF yields a confidence penalty

- **WHEN** a stock has strong P/E, P/B, and low debt but no P/CF data
- **THEN** the stock is not flagged `UNDERVALUED` at confidence 100
- **THEN** the reason text explains that P/CF evidence is missing