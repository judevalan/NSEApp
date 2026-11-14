# stock-aggregate Specification

## Purpose
Defines the `Stock` aggregate and the identity value objects for the stock context. A `Stock`
is identified by a `StockId` built from a validated `Ticker` and `Exchange`, carries company
metadata (name, sector, market capitalisation), and enforces immutability and value equality.
Ticker validation accepts 1-10 uppercase alphanumeric characters, covering short symbols such
as `TCS` and longer ones such as `HDFCBANK`.
## Requirements
### Requirement: Ticker value object is immutable and validated

The system SHALL provide a `Ticker` value object that is immutable, compares by value, and
validates that the symbol is uppercase alphanumeric between 1 and 10 characters on construction.

#### Scenario: Valid ticker is accepted
- **WHEN** a `Ticker` is constructed with a valid uppercase alphanumeric symbol (e.g. `"SBIN"`)
- **THEN** the `Ticker` object is created successfully with `value` equal to the input symbol

#### Scenario: Lowercase ticker is rejected
- **WHEN** a `Ticker` is constructed with a lowercase symbol (e.g. `"sbin"`)
- **THEN** a `ValueError` is raised with a message indicating the ticker must be uppercase alphanumeric

#### Scenario: Ticker exceeding 10 characters is rejected
- **WHEN** a `Ticker` is constructed with a symbol longer than 10 characters (e.g. `"TOOLONGERTICKER"`)
- **THEN** a `ValueError` is raised with a message indicating the maximum ticker length is 10

#### Scenario: Empty ticker is rejected
- **WHEN** a `Ticker` is constructed with an empty string `""`
- **THEN** a `ValueError` is raised with a message indicating the ticker must not be empty

#### Scenario: Ticker with special characters is rejected
- **WHEN** a `Ticker` is constructed with special characters (e.g. `"SB-IN"`)
- **THEN** a `ValueError` is raised indicating only alphanumeric characters are allowed

#### Scenario: Two tickers with the same symbol are equal
- **WHEN** two `Ticker` objects are constructed with the same symbol (e.g. both `"TCS"`)
- **THEN** they are equal (`ticker_a == ticker_b`) and share the same hash value

#### Scenario: Ticker mutation is prevented
- **WHEN** code attempts to change the `value` attribute of an existing `Ticker`
- **THEN** a `FrozenInstanceError` (or equivalent immutability error) is raised

---

### Requirement: Exchange enum is type-safe and serialisable

The system SHALL provide an `Exchange` enum covering supported stock exchanges.
Supported values SHALL be: `NSE`, `BSE`, `NYSE`, `NASDAQ`, `LSE`.
The enum SHALL be directly comparable to its string representation.

#### Scenario: Valid exchange is resolved
- **WHEN** code accesses `Exchange.NSE`
- **THEN** the value equals the string `"NSE"`

#### Scenario: Invalid exchange string is rejected
- **WHEN** code attempts to construct an `Exchange` from an unknown string (e.g. `"INVALID"`)
- **THEN** a `ValueError` is raised

#### Scenario: Exchange is usable as a dict key
- **WHEN** an `Exchange` value is used as a dictionary key
- **THEN** the dict lookup succeeds without error (enum is hashable)

---

### Requirement: StockId is an immutable composite identity

The system SHALL provide a `StockId` value object that combines a `Ticker` and an `Exchange`
into a single immutable aggregate identity. Two `StockId` objects with the same `Ticker` and
`Exchange` SHALL be considered equal.

#### Scenario: StockId equality by value
- **WHEN** two `StockId` objects are constructed with the same `Ticker` and `Exchange`
- **THEN** they are equal (`id_a == id_b`) and share the same hash

#### Scenario: StockId with different exchange is not equal
- **WHEN** two `StockId` objects share the same `Ticker` but have different `Exchange` values
- **THEN** they are not equal (`id_a != id_b`)

#### Scenario: StockId mutation is prevented
- **WHEN** code attempts to change the `ticker` or `exchange` attribute of an existing `StockId`
- **THEN** a `FrozenInstanceError` (or equivalent) is raised

---

### Requirement: Stock aggregate root encapsulates company identity and metadata

The system SHALL provide a `Stock` aggregate root that holds the full identity and metadata
of a publicly traded equity. The `Stock` SHALL carry: `stock_id` (`StockId`), `company_name`
(`str`), `sector` (`str`), `market_cap` (`float`), and `last_update` (`datetime`).
The `stock_id` SHALL be immutable throughout the `Stock` lifecycle.

#### Scenario: Stock is created with all required attributes
- **WHEN** a `Stock` is instantiated with valid `stock_id`, `company_name`, `sector`,
  `market_cap`, and `last_update`
- **THEN** all attributes are accessible and match the provided values

#### Scenario: Stock without a company name is rejected
- **WHEN** a `Stock` is instantiated with an empty `company_name`
- **THEN** a `ValueError` is raised indicating `company_name` must not be empty

#### Scenario: Stock without a sector is rejected
- **WHEN** a `Stock` is instantiated with an empty `sector`
- **THEN** a `ValueError` is raised indicating `sector` must not be empty

#### Scenario: Stock with a negative market cap is rejected
- **WHEN** a `Stock` is instantiated with a `market_cap` value less than zero
- **THEN** a `ValueError` is raised indicating `market_cap` must be non-negative

#### Scenario: Stock ticker is accessible via stock_id
- **WHEN** a `Stock` is created with a `StockId` composed of `Ticker("INFY")` and `Exchange.NSE`
- **THEN** `stock.stock_id.ticker.value` equals `"INFY"` and `stock.stock_id.exchange` equals `Exchange.NSE`

#### Scenario: Stock exposes a convenience property for its ticker symbol
- **WHEN** `stock.ticker` is accessed on a valid `Stock` instance
- **THEN** it returns the string symbol (e.g. `"INFY"`) without requiring the caller to
  navigate `stock.stock_id.ticker.value`

