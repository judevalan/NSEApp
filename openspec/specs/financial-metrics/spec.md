# financial-metrics Specification

## Purpose
Defines the typed value objects (PERatio, PBRatio, PriceToCashFlow, MoneyAmount,
MetricTimestamp, and the EarningsData / DebtData aggregates) that make up the
`FinancialMetrics` health/valuation aggregate. Every field is an immutable, validated
domain value, never a bare float; an aggregate built from live data also carries
confidence and missing-field metadata for degraded-data surfacing.
## Requirements

### Requirement: PERatio value object is immutable and validated

The system SHALL provide a `PERatio` value object that is immutable and validates its value
on construction. `PERatio` MUST accept positive values. Values greater than or equal to 500
MUST be rejected with a `ValueError` as implausible outliers. Non-positive and absent
multiples MUST NOT be represented by a `PERatio` at all: `PERatio` MUST expose a class-level
`unavailable()` factory that returns `None` together with a reason, so that a loss-making
issuer's P/E is modelled as *not available* rather than as an invalid object. This reverses
the previous behaviour in which a non-positive P/E raised `ValueError`, which caused
`_build_metrics` to discard the entire `FinancialMetrics` aggregate for any loss-making
company and left it with no assessment at all.

`PERatio` MUST expose `is_undervalued()` and `is_acceptable()` only as convenience predicates
over the absolute legacy thresholds; the valuation model MUST NOT depend on them, and all
valuation decisions MUST be made against the sector profile's benchmark multiples.

#### Scenario: Valid positive PERatio is accepted

- **WHEN** a `PERatio` is constructed with a positive float (e.g. `12.5`)
- **THEN** the object is created successfully and its `value` attribute equals `12.5`

#### Scenario: Outlier PERatio at boundary is rejected

- **WHEN** a `PERatio` is constructed with `500` (at or above the outlier threshold)
- **THEN** a `ValueError` is raised indicating the P/E ratio is an implausible outlier

#### Scenario: PERatio below outlier boundary is accepted

- **WHEN** a `PERatio` is constructed with `499.9`
- **THEN** the object is created successfully

#### Scenario: Absent P/E is represented as unavailable, not invalid

- **WHEN** a loss-making issuer has no meaningful P/E and `PERatio.unavailable()` is called
- **THEN** the result is `None` with a reason identifying non-positive or absent earnings
- **THEN** no `ValueError` is raised
- **THEN** the reason is preserved on the calling aggregate

#### Scenario: Zero P/E is represented as unavailable, not invalid

- **WHEN** a `PERatio` is constructed with `0`
- **THEN** the aggregate records P/E as unavailable with a reason
- **THEN** the aggregate is still constructed from the remaining ratios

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
all financial ratios for a stock at a point in time. `FinancialMetrics` MUST hold:
`ticker_symbol` (non-empty `str`, normalised to uppercase), `pe_ratio` (`PERatio` or `None`),
`pb_ratio` (`PBRatio` or `None`), `price_to_cash_flow` (`PriceToCashFlow` or `None`),
`eps` (`EPS`, which MAY be negative), `debt` (`Debt`), `market_cap` (`MarketCap` or `None`),
`sector` (`Sector` or `None`), `industry` (`Industry` or `None`), `price` (`SharePrice` or
`None`), `shares_outstanding` (`ShareCount` or `None`), `free_cash_flow`
(`FreeCashFlow` or `None`), `book_value_per_share` (`BookValuePerShare` or `None`),
`dividend_yield` (`DividendYield` or `None`), `beta` (`Beta` or `None`), `return_on_equity`
(`ReturnOnEquity` or `None`), `profit_margin` (`ProfitMargin` or `None`), `revenue_growth`
(`GrowthRate` or `None`), `earnings_growth` (`GrowthRate` or `None`), and `timestamp`
(`MetricTimestamp`).

The previously required `ticker` (`Ticker`), `eps` (`MoneyAmount`), and mandatory
`price_to_cash_flow` are replaced as stated above, matching the implemented contract where
`ticker_symbol` is a string and P/CF is optional because some issuers publish no cash-flow
figures. P/E, P/B and P/CF MUST all be optional so that a partially-populated snapshot is
still usable and the assessment can renormalise weights rather than dropping the company.

Every field MUST be a typed domain value object read-only after construction; mutation MUST
raise `AttributeError`. An untyped `additional` dict MUST NOT be used to carry any of these
fields — the `dividendYield`, `beta`, `returnOnEquity`, `profitMargins`, `revenueGrowth` and
`price` keys currently parked there MUST be promoted to typed attributes. The `additional`
dict MAY be retained for forward-compatible passthrough only. `is_stale()` MUST delegate
directly to `timestamp.is_stale()`. Two `FinancialMetrics` instances with the same
`ticker_symbol` and the same `timestamp` MUST be considered equal.

Missing debt MUST NOT be substituted with `Debt(0)`: when `total_debt` is unavailable the
aggregate MUST record debt as unavailable with a reason, so a missing value is never
indistinguishable from a genuinely debt-free issuer.

#### Scenario: FinancialMetrics is created with all required attributes

- **WHEN** a `FinancialMetrics` is instantiated with valid `ticker_symbol`, `pe_ratio`,
  `pb_ratio`, `price_to_cash_flow`, `eps`, `debt`, and `timestamp`
- **THEN** all attributes are accessible and match the provided values

#### Scenario: Size, sector and industry fields are first-class attributes

- **WHEN** a `FinancialMetrics` is constructed with `market_cap`, `sector`, and `industry`
- **THEN** each is accessible as a typed attribute on the aggregate
- **THEN** none of them is read from the untyped `additional` dict

#### Scenario: Previously untyped additional keys are promoted

- **WHEN** a `FinancialMetrics` is constructed with dividend yield, beta, return on equity,
  profit margin, and revenue growth
- **THEN** each is accessible as a typed attribute
- **THEN** the `additional` dict no longer carries the `dividendYield`, `beta`,
  `returnOnEquity`, `profitMargins`, `revenueGrowth`, or `price` keys

#### Scenario: P/E, P/B and P/CF are all optional

- **WHEN** a `FinancialMetrics` is constructed with `pe_ratio=None` and a valid P/B, EPS and
  debt
- **THEN** the aggregate is created successfully
- **THEN** the absence of P/E is recorded with a reason

#### Scenario: A snapshot with only EPS and debt is still usable

- **WHEN** a `FinancialMetrics` is constructed with `pe_ratio=None`, `pb_ratio=None`,
  `price_to_cash_flow=None`, and valid `eps` and `debt`
- **THEN** the aggregate is created successfully
- **THEN** the assessment pipeline can still evaluate the earnings and leverage signals

#### Scenario: Missing debt is not coerced to zero

- **WHEN** a `FinancialMetrics` is constructed from a quote with no `totalDebt` field
- **THEN** debt is recorded as unavailable with a reason
- **THEN** the aggregate is distinguishable from one for a genuinely debt-free issuer

#### Scenario: FinancialMetrics mutation is prevented

- **WHEN** code attempts to set the `pe_ratio` attribute on an existing `FinancialMetrics`
- **THEN** an `AttributeError` is raised

#### Scenario: New field mutation is prevented

- **WHEN** code attempts to set the `sector` or `market_cap` attribute on an existing
  `FinancialMetrics`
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

- **WHEN** two `FinancialMetrics` instances are constructed with the same `ticker_symbol` and
  the same `MetricTimestamp` (but potentially different ratio values)
- **THEN** they are equal (`metrics_a == metrics_b`)

#### Scenario: Two FinancialMetrics with different tickers are not equal

- **WHEN** two `FinancialMetrics` instances share the same `MetricTimestamp` but have
  different `ticker_symbol` values
- **THEN** they are not equal (`metrics_a != metrics_b`)

---

### Requirement: Typed value objects exist for size, market and classification data

The system SHALL provide immutable, validated value objects for the financial data required
by intrinsic value, growth adjustment and sector benchmarking, and each MUST reject invalid
input at construction with `TypeError` or `ValueError` as appropriate. The required objects
are: `MarketCap` (non-negative amount, currency-tagged), `SharePrice` (positive amount),
`ShareCount` (non-negative count), `FreeCashFlow` (signed amount — negative cash flow is
valid data, not an error), `BookValuePerShare` (signed amount), `DividendYield` (non-negative
rate), `Beta` (non-negative volatility measure), `ReturnOnEquity` (signed rate),
`ProfitMargin` (signed rate), `GrowthRate` (signed rate, MUST permit negative values),
`Sector` (non-empty string, case-insensitive equality), and `Industry` (non-empty string,
case-insensitive equality). `GrowthRate` and `FreeCashFlow` MUST accept negative values
because contraction and cash burn are meaningful facts that the model must be able to
represent.

#### Scenario: Free cash flow accepts negative values

- **WHEN** a `FreeCashFlow` is constructed with `-5000000`
- **THEN** the object is created successfully with a negative amount
- **THEN** no `ValueError` is raised

#### Scenario: Growth rate accepts negative values

- **WHEN** a `GrowthRate` is constructed with `-0.08`
- **THEN** the object is created successfully representing an 8% contraction
- **THEN** no `ValueError` is raised

#### Scenario: Market cap rejects negative amounts

- **WHEN** a `MarketCap` is constructed with a negative amount
- **THEN** a `ValueError` is raised

#### Scenario: Share price rejects zero

- **WHEN** a `SharePrice` is constructed with `0`
- **THEN** a `ValueError` is raised, because a zero price makes upside undefined

#### Scenario: Sector and industry are case-insensitive

- **WHEN** two `Sector` instances are constructed with `"Technology"` and `"technology"`
- **THEN** they compare equal
- **THEN** the same holds for `Industry`

#### Scenario: Empty sector is rejected

- **WHEN** a `Sector` is constructed with an empty or whitespace-only string
- **THEN** a `ValueError` is raised

#### Scenario: Every new value object is immutable

- **WHEN** code attempts to set an attribute on any of the new value objects
- **THEN** an `AttributeError` is raised
