# financial-metrics Specification

**Constitution refs**: `spec.md §3.2` (FinancialMetrics aggregate) | `plan.md §2.2` (Valuation Analysis Context patterns)

## ADDED Requirements

### Requirement: PERatio value object is immutable and validated

The system SHALL provide a `PERatio` value object that is immutable and validates its value
on construction. `PERatio` MUST only accept positive floats (> 0). Values of zero, negative
values, and outlier values greater than or equal to 500 MUST be rejected with a `ValueError`.
The object MUST expose `is_undervalued() -> bool` (True when value < 15) and
`is_acceptable() -> bool` (True when value < 25). Mutation of the value after construction
MUST raise `AttributeError`.

#### Scenario: Valid positive PERatio is accepted
- **WHEN** a `PERatio` is constructed with a positive float (e.g. `12.5`)
- **THEN** the object is created successfully and its `value` attribute equals `12.5`

#### Scenario: Zero PERatio is rejected
- **WHEN** a `PERatio` is constructed with `0`
- **THEN** a `ValueError` is raised indicating the P/E ratio must be positive

#### Scenario: Negative PERatio is rejected
- **WHEN** a `PERatio` is constructed with a negative float (e.g. `-3.0`)
- **THEN** a `ValueError` is raised indicating the P/E ratio must be positive

#### Scenario: Outlier PERatio at boundary is rejected
- **WHEN** a `PERatio` is constructed with `500` (at or above the outlier threshold)
- **THEN** a `ValueError` is raised indicating the P/E ratio is an implausible outlier

#### Scenario: PERatio below outlier boundary is accepted
- **WHEN** a `PERatio` is constructed with `499.9`
- **THEN** the object is created successfully

#### Scenario: is_undervalued returns True for low P/E
- **WHEN** a `PERatio` is constructed with `14.9`
- **THEN** `pe_ratio.is_undervalued()` returns `True`

#### Scenario: is_undervalued returns False for P/E at threshold
- **WHEN** a `PERatio` is constructed with `15.0`
- **THEN** `pe_ratio.is_undervalued()` returns `False`

#### Scenario: is_acceptable returns True for second-tier P/E
- **WHEN** a `PERatio` is constructed with `24.9`
- **THEN** `pe_ratio.is_acceptable()` returns `True`

#### Scenario: is_acceptable returns False for P/E at or above threshold
- **WHEN** a `PERatio` is constructed with `25.0`
- **THEN** `pe_ratio.is_acceptable()` returns `False`

#### Scenario: PERatio mutation is prevented
- **WHEN** code attempts to set the `value` attribute on an existing `PERatio`
- **THEN** an `AttributeError` is raised

---

### Requirement: PBRatio value object is immutable and validated

The system SHALL provide a `PBRatio` value object that is immutable and validates its value
on construction. `PBRatio` MUST only accept positive floats (> 0). Values of zero, negative
values, and outlier values greater than or equal to 100 MUST be rejected with a `ValueError`.
The object MUST expose `is_undervalued() -> bool` (True when value < 1.0) and
`is_acceptable_for_banking() -> bool` (True when value < 1.5). Mutation after construction
MUST raise `AttributeError`.

#### Scenario: Valid positive PBRatio is accepted
- **WHEN** a `PBRatio` is constructed with a positive float (e.g. `0.8`)
- **THEN** the object is created successfully and its `value` attribute equals `0.8`

#### Scenario: Zero PBRatio is rejected
- **WHEN** a `PBRatio` is constructed with `0`
- **THEN** a `ValueError` is raised indicating the P/B ratio must be positive

#### Scenario: Negative PBRatio is rejected
- **WHEN** a `PBRatio` is constructed with a negative float (e.g. `-0.5`)
- **THEN** a `ValueError` is raised indicating the P/B ratio must be positive

#### Scenario: Outlier PBRatio at boundary is rejected
- **WHEN** a `PBRatio` is constructed with `100` (at or above the outlier threshold)
- **THEN** a `ValueError` is raised indicating the P/B ratio is an implausible outlier

#### Scenario: PBRatio below outlier boundary is accepted
- **WHEN** a `PBRatio` is constructed with `99.9`
- **THEN** the object is created successfully

#### Scenario: is_undervalued returns True when P/B is below 1.0
- **WHEN** a `PBRatio` is constructed with `0.95`
- **THEN** `pb_ratio.is_undervalued()` returns `True`

#### Scenario: is_undervalued returns False when P/B equals 1.0
- **WHEN** a `PBRatio` is constructed with `1.0`
- **THEN** `pb_ratio.is_undervalued()` returns `False`

#### Scenario: is_acceptable_for_banking returns True for banking-threshold P/B
- **WHEN** a `PBRatio` is constructed with `1.4`
- **THEN** `pb_ratio.is_acceptable_for_banking()` returns `True`

#### Scenario: is_acceptable_for_banking returns False at banking threshold
- **WHEN** a `PBRatio` is constructed with `1.5`
- **THEN** `pb_ratio.is_acceptable_for_banking()` returns `False`

#### Scenario: PBRatio mutation is prevented
- **WHEN** code attempts to set the `value` attribute on an existing `PBRatio`
- **THEN** an `AttributeError` is raised

---

### Requirement: PriceToCashFlow value object is immutable and validated

The system SHALL provide a `PriceToCashFlow` value object that is immutable and validates
its value on construction. `PriceToCashFlow` MUST only accept positive floats (> 0). Values
of zero, negative values, and outlier values greater than or equal to 100 MUST be rejected
with a `ValueError`. The object MUST expose `is_highly_undervalued() -> bool` (True when
value < 5.0) and `is_undervalued() -> bool` (True when value < 10.0). Mutation after
construction MUST raise `AttributeError`.

#### Scenario: Valid positive PriceToCashFlow is accepted
- **WHEN** a `PriceToCashFlow` is constructed with a positive float (e.g. `7.5`)
- **THEN** the object is created successfully and its `value` attribute equals `7.5`

#### Scenario: Zero PriceToCashFlow is rejected
- **WHEN** a `PriceToCashFlow` is constructed with `0`
- **THEN** a `ValueError` is raised indicating the P/CF ratio must be positive

#### Scenario: Negative PriceToCashFlow is rejected
- **WHEN** a `PriceToCashFlow` is constructed with a negative float (e.g. `-2.0`)
- **THEN** a `ValueError` is raised indicating the P/CF ratio must be positive

#### Scenario: Outlier PriceToCashFlow at boundary is rejected
- **WHEN** a `PriceToCashFlow` is constructed with `100` (at or above the outlier threshold)
- **THEN** a `ValueError` is raised indicating the P/CF ratio is an implausible outlier

#### Scenario: PriceToCashFlow below outlier boundary is accepted
- **WHEN** a `PriceToCashFlow` is constructed with `99.9`
- **THEN** the object is created successfully

#### Scenario: is_highly_undervalued returns True for P/CF below 5.0
- **WHEN** a `PriceToCashFlow` is constructed with `4.9`
- **THEN** `pcf.is_highly_undervalued()` returns `True`

#### Scenario: is_highly_undervalued returns False at 5.0
- **WHEN** a `PriceToCashFlow` is constructed with `5.0`
- **THEN** `pcf.is_highly_undervalued()` returns `False`

#### Scenario: is_undervalued returns True for P/CF below 10.0
- **WHEN** a `PriceToCashFlow` is constructed with `9.9`
- **THEN** `pcf.is_undervalued()` returns `True`

#### Scenario: is_undervalued returns False at 10.0
- **WHEN** a `PriceToCashFlow` is constructed with `10.0`
- **THEN** `pcf.is_undervalued()` returns `False`

#### Scenario: PriceToCashFlow mutation is prevented
- **WHEN** code attempts to set the `value` attribute on an existing `PriceToCashFlow`
- **THEN** an `AttributeError` is raised

---

### Requirement: MoneyAmount value object is immutable and validated

The system SHALL provide a `MoneyAmount` value object that holds a `Decimal` amount and a
currency string, defaulting to `"INR"`. `MoneyAmount` MUST reject negative amounts with a
`ValueError`. Zero amounts MUST be allowed (representing debt-free companies). The object
MUST expose `is_low_debt() -> bool` that returns `True` when the amount equals zero.
Two `MoneyAmount` instances with the same amount and currency MUST be considered equal.
Mutation after construction MUST raise `AttributeError`.

#### Scenario: Valid non-negative MoneyAmount is accepted
- **WHEN** a `MoneyAmount` is constructed with `Decimal("5000")` and currency `"INR"`
- **THEN** the object is created successfully with `amount` equal to `Decimal("5000")` and `currency` equal to `"INR"`

#### Scenario: Default currency is INR
- **WHEN** a `MoneyAmount` is constructed with only an amount (e.g. `Decimal("100")`) and no explicit currency
- **THEN** the `currency` attribute equals `"INR"`

#### Scenario: Zero amount is accepted for debt-free companies
- **WHEN** a `MoneyAmount` is constructed with `Decimal("0")`
- **THEN** the object is created successfully without raising any error

#### Scenario: Negative amount is rejected
- **WHEN** a `MoneyAmount` is constructed with `Decimal("-1")`
- **THEN** a `ValueError` is raised indicating the amount must be non-negative

#### Scenario: is_low_debt returns True for zero amount
- **WHEN** a `MoneyAmount` is constructed with `Decimal("0")`
- **THEN** `money_amount.is_low_debt()` returns `True`

#### Scenario: is_low_debt returns False for non-zero amount
- **WHEN** a `MoneyAmount` is constructed with `Decimal("10000")`
- **THEN** `money_amount.is_low_debt()` returns `False`

#### Scenario: Two MoneyAmounts with same amount and currency are equal
- **WHEN** two `MoneyAmount` objects are constructed with `Decimal("2500")` and `"INR"`
- **THEN** they are equal (`amount_a == amount_b`)

#### Scenario: Two MoneyAmounts with different currencies are not equal
- **WHEN** one `MoneyAmount` is `Decimal("100")` / `"INR"` and another is `Decimal("100")` / `"USD"`
- **THEN** they are not equal (`amount_a != amount_b`)

#### Scenario: MoneyAmount mutation is prevented
- **WHEN** code attempts to set the `amount` attribute on an existing `MoneyAmount`
- **THEN** an `AttributeError` is raised

---

### Requirement: MetricTimestamp value object is immutable and validated

The system SHALL provide a `MetricTimestamp` value object that wraps a `datetime`. The object
MUST expose `is_stale(max_age_minutes: int = 5) -> bool` that returns `True` when the wrapped
datetime is older than `max_age_minutes` relative to the current time, and `False` when the
datetime is within the allowed age. Mutation of the wrapped datetime after construction
MUST raise `AttributeError`.

#### Scenario: Fresh timestamp is not stale
- **WHEN** a `MetricTimestamp` is constructed with a `datetime` that is 2 minutes in the past
- **THEN** `timestamp.is_stale(max_age_minutes=5)` returns `False`

#### Scenario: Timestamp exactly at max age is stale
- **WHEN** a `MetricTimestamp` is constructed with a `datetime` that is exactly 5 minutes in the past
- **THEN** `timestamp.is_stale(max_age_minutes=5)` returns `True`

#### Scenario: Old timestamp is stale
- **WHEN** a `MetricTimestamp` is constructed with a `datetime` that is 10 minutes in the past
- **THEN** `timestamp.is_stale(max_age_minutes=5)` returns `True`

#### Scenario: Custom max_age_minutes is respected
- **WHEN** a `MetricTimestamp` is constructed with a `datetime` that is 3 minutes in the past
  and `is_stale` is called with `max_age_minutes=2`
- **THEN** `timestamp.is_stale(max_age_minutes=2)` returns `True`

#### Scenario: MetricTimestamp mutation is prevented
- **WHEN** code attempts to set the `value` attribute on an existing `MetricTimestamp`
- **THEN** an `AttributeError` is raised

---

### Requirement: FinancialMetrics aggregate is an immutable snapshot

The system SHALL provide a `FinancialMetrics` aggregate that holds an immutable snapshot of
all financial ratios for a stock at a point in time. `FinancialMetrics` MUST hold: `ticker`
(`Ticker`), `pe_ratio` (`PERatio`), `pb_ratio` (`PBRatio`), `price_to_cash_flow`
(`PriceToCashFlow`), `eps` (`MoneyAmount`), `debt` (`MoneyAmount`), and `timestamp`
(`MetricTimestamp`). All attributes MUST be read-only after construction; mutation MUST raise
`AttributeError`. `is_stale()` MUST delegate directly to `timestamp.is_stale()`. Two
`FinancialMetrics` instances with the same `ticker` and the same `timestamp` MUST be
considered equal.

#### Scenario: FinancialMetrics is created with all required attributes
- **WHEN** a `FinancialMetrics` is instantiated with valid `ticker`, `pe_ratio`, `pb_ratio`,
  `price_to_cash_flow`, `eps`, `debt`, and `timestamp`
- **THEN** all attributes are accessible and match the provided values

#### Scenario: FinancialMetrics mutation is prevented
- **WHEN** code attempts to set the `pe_ratio` attribute on an existing `FinancialMetrics`
- **THEN** an `AttributeError` is raised

#### Scenario: is_stale delegates to timestamp
- **WHEN** a `FinancialMetrics` is constructed with a `MetricTimestamp` representing a
  datetime 10 minutes in the past
- **THEN** `metrics.is_stale()` returns `True`, consistent with `timestamp.is_stale()`

#### Scenario: is_stale returns False for fresh metrics
- **WHEN** a `FinancialMetrics` is constructed with a `MetricTimestamp` representing a
  datetime 1 minute in the past
- **THEN** `metrics.is_stale()` returns `False`

#### Scenario: Two FinancialMetrics with same ticker and timestamp are equal
- **WHEN** two `FinancialMetrics` instances are constructed with the same `Ticker` value
  and the same `MetricTimestamp` value (but potentially different ratio values)
- **THEN** they are equal (`metrics_a == metrics_b`)

#### Scenario: Two FinancialMetrics with different tickers are not equal
- **WHEN** two `FinancialMetrics` instances share the same `MetricTimestamp` but have
  different `Ticker` values
- **THEN** they are not equal (`metrics_a != metrics_b`)
