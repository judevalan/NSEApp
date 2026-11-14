# StockFactory Validation Specification

## Purpose
Verify that StockFactory implements proper input validation and normalisation for constructing Stock aggregates.

## Requirements

### Requirement: StockFactory normalises and validates raw input before constructing a Stock

The system SHALL provide a `StockFactory` with a `create()` static method that accepts raw
string inputs, normalises them, enforces all business invariants, and returns a valid `Stock`
aggregate. `StockFactory.create()` SHALL be the sole authorised path for constructing `Stock`
objects from external or user-supplied input.

#### Scenario: Factory accepts a valid lowercase ticker and normalises it to uppercase
- **WHEN** `StockFactory.create()` is called with `ticker="sbin"` and a valid exchange
- **THEN** the returned `Stock` has `stock_id.ticker.value == "SBIN"`

#### Scenario: Factory accepts a valid uppercase ticker unchanged
- **WHEN** `StockFactory.create()` is called with `ticker="TCS"` and a valid exchange
- **THEN** the returned `Stock` has `stock_id.ticker.value == "TCS"`

#### Scenario: Factory rejects a ticker with special characters
- **WHEN** `StockFactory.create()` is called with `ticker="SB-IN"`
- **THEN** an `InvalidTickerError` is raised with a descriptive message

#### Scenario: Factory rejects a ticker that exceeds 5 characters
- **WHEN** `StockFactory.create()` is called with `ticker="TOOLONG"`
- **THEN** an `InvalidTickerError` is raised

#### Scenario: Factory rejects an empty ticker
- **WHEN** `StockFactory.create()` is called with `ticker=""`
- **THEN** an `InvalidTickerError` is raised

---

### Requirement: StockFactory validates the exchange against known supported values

The system SHALL reject any `exchange` string that does not correspond to a supported
`Exchange` enum member. Supported exchanges are: `NSE`, `BSE`, `NYSE`, `NASDAQ`, `LSE`.

#### Scenario: Factory accepts a valid exchange string (case-insensitive)
- **WHEN** `StockFactory.create()` is called with `exchange="nse"` (lowercase)
- **THEN** the returned `Stock` has `stock_id.exchange == Exchange.NSE`

#### Scenario: Factory rejects an unknown exchange
- **WHEN** `StockFactory.create()` is called with `exchange="UNKNOWN"`
- **THEN** an `InvalidExchangeError` is raised with a descriptive message

#### Scenario: Factory rejects an empty exchange
- **WHEN** `StockFactory.create()` is called with `exchange=""`
- **THEN** an `InvalidExchangeError` is raised

---

### Requirement: StockFactory raises domain-specific exceptions on validation failure

The system SHALL raise `InvalidTickerError` for ticker validation failures and
`InvalidExchangeError` for exchange validation failures. Both SHALL be subclasses of a
common `StockDomainError` base exception to allow callers to catch either individually
or both together.

#### Scenario: InvalidTickerError is catchable as StockDomainError
- **WHEN** `StockFactory.create()` raises an `InvalidTickerError`
- **THEN** the exception can be caught with `except StockDomainError`

#### Scenario: InvalidExchangeError is catchable as StockDomainError
- **WHEN** `StockFactory.create()` raises an `InvalidExchangeError`
- **THEN** the exception can be caught with `except StockDomainError`

#### Scenario: Exception message is human-readable
- **WHEN** an `InvalidTickerError` is raised for ticker `"SB-IN"`
- **THEN** `str(exception)` contains the invalid ticker value and the reason for rejection

---

### Requirement: StockFactory is stateless and requires no instantiation

The system SHALL implement `StockFactory.create()` as a `@staticmethod` so that no
`StockFactory` instance is required by callers.

#### Scenario: Factory is called without instantiation
- **WHEN** `StockFactory.create(ticker="SBIN", exchange="NSE", ...)` is called directly
  on the class (not on an instance)
- **THEN** it executes successfully and returns a valid `Stock`

---

## Implementation Notes

### Existing Implementation
The `StockFactory` class is already fully implemented in `src/stock_context/factory.py`:
- `create()` static method with full validation
- `InvalidTickerError` and `InvalidExchangeError` domain exceptions
- `StockDomainError` base class for exception hierarchy
- Case normalisation for ticker and exchange inputs

### Test Coverage
25 unit tests in `tests/unit/stock_context/domain/test_stock_factory.py` cover:
- Ticker validation (length, special chars, whitespace)
- Exchange validation (case-insensitivity, unknown values)
- Exception hierarchy (catchable as base class)
- Stateless operation (no instantiation required)

### Validation
All 25 factory tests pass, confirming the implementation meets all requirements.