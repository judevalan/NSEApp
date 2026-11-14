# stock-repository Specification

## Purpose
Defines the storage-neutral `StockRepository` contract used by the stock context. Callers
depend on `find_by_ticker`, `find_all`, `exists`, `save`, `delete`, and `clear` rather than
any concrete backend, so the live Yahoo Finance adapter, in-memory fakes, and future
persistence adapters are interchangeable.
## Requirements
### Requirement: StockRepository defines an abstract interface for stock data access

The system SHALL provide a `StockRepository` abstract base class that declares the full
contract for stock persistence without coupling callers to any specific storage technology.
Concrete implementations (MongoDB, in-memory) SHALL satisfy this interface.

#### Scenario: Concrete class missing an abstract method cannot be instantiated
- **WHEN** a class inherits from `StockRepository` but does not implement `find_by_ticker()`
- **THEN** instantiating the subclass raises a `TypeError`

#### Scenario: Interface declares find_by_ticker
- **WHEN** the `StockRepository` ABC is inspected
- **THEN** `find_by_ticker(ticker, exchange)` is listed as an abstract method

#### Scenario: Interface declares find_all
- **WHEN** the `StockRepository` ABC is inspected
- **THEN** `find_all()` is listed as an abstract method returning `List[Stock]`

#### Scenario: Interface declares exists
- **WHEN** the `StockRepository` ABC is inspected
- **THEN** `exists(ticker, exchange)` is listed as an abstract method returning `bool`

#### Scenario: Interface declares save
- **WHEN** the `StockRepository` ABC is inspected
- **THEN** `save(stock)` is listed as an abstract method returning `None`

---

### Requirement: find_by_ticker returns a Stock when found and None when not found

The system SHALL implement `find_by_ticker(ticker: Ticker, exchange: Exchange) -> Optional[Stock]`
such that it returns the matching `Stock` when a record exists, and `None` when no record matches.

#### Scenario: Stock found by ticker and exchange
- **WHEN** a `Stock` with `Ticker("SBIN")` and `Exchange.NSE` has been saved to the repository
  and `find_by_ticker(Ticker("SBIN"), Exchange.NSE)` is called
- **THEN** the returned object is a `Stock` with `stock_id.ticker.value == "SBIN"`

#### Scenario: Stock not found returns None
- **WHEN** no stock with `Ticker("UNKNOWN")` exists in the repository
  and `find_by_ticker(Ticker("UNKNOWN"), Exchange.NSE)` is called
- **THEN** the method returns `None`

#### Scenario: Ticker and exchange must both match
- **WHEN** a `Stock` with `Ticker("SBIN")` and `Exchange.NSE` is saved
  and `find_by_ticker(Ticker("SBIN"), Exchange.BSE)` is called
- **THEN** the method returns `None` (different exchange = different identity)

---

### Requirement: find_all returns every Stock in the repository

The system SHALL implement `find_all() -> List[Stock]` such that it returns all stored
`Stock` objects. An empty repository SHALL return an empty list.

#### Scenario: Empty repository returns empty list
- **WHEN** no stocks have been saved and `find_all()` is called
- **THEN** the return value is an empty list `[]`

#### Scenario: All saved stocks are returned
- **WHEN** three `Stock` objects have been saved and `find_all()` is called
- **THEN** the returned list contains exactly those three stocks

---

### Requirement: exists returns True when a stock is present and False otherwise

The system SHALL implement `exists(ticker: Ticker, exchange: Exchange) -> bool` such that
it returns `True` if a matching stock is stored and `False` if not.

#### Scenario: Exists returns True for a stored stock
- **WHEN** a `Stock` with `Ticker("TCS")` and `Exchange.NSE` has been saved
  and `exists(Ticker("TCS"), Exchange.NSE)` is called
- **THEN** the method returns `True`

#### Scenario: Exists returns False for an absent stock
- **WHEN** no stock with `Ticker("MISSING")` is stored
  and `exists(Ticker("MISSING"), Exchange.NSE)` is called
- **THEN** the method returns `False`

---

### Requirement: save persists a Stock and makes it retrievable

The system SHALL implement `save(stock: Stock) -> None` such that after the call,
the stock is retrievable via `find_by_ticker()`, `find_all()`, and `exists()`.

#### Scenario: Saved stock is retrievable by ticker
- **WHEN** a `Stock` is saved via `save(stock)`
- **THEN** `find_by_ticker(stock.stock_id.ticker, stock.stock_id.exchange)` returns that stock

#### Scenario: Saving the same StockId twice overwrites the previous record
- **WHEN** a `Stock` with `Ticker("INFY")` and `Exchange.NSE` is saved twice with different `company_name` values
- **THEN** `find_by_ticker(Ticker("INFY"), Exchange.NSE)` returns the second (most recent) stock

---

### Requirement: InMemoryStockRepository provides a fully functional fake for unit testing

The system SHALL provide an `InMemoryStockRepository` that implements `StockRepository`
using an in-memory dictionary. Each instance SHALL start with an empty store, with no
shared state between instances.

#### Scenario: New instance starts empty
- **WHEN** a new `InMemoryStockRepository()` is instantiated
- **THEN** `find_all()` returns `[]` and `exists()` returns `False` for any ticker

#### Scenario: Two instances do not share state
- **WHEN** a stock is saved to `repo_a` (an `InMemoryStockRepository` instance)
  and `repo_b` is a separate `InMemoryStockRepository` instance
- **THEN** `repo_b.find_all()` returns `[]`

#### Scenario: InMemoryStockRepository satisfies the StockRepository interface
- **WHEN** `InMemoryStockRepository` is inspected
- **THEN** it is a concrete subclass of `StockRepository` with all abstract methods implemented

