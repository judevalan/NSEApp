# Tasks: implement-stock-domain-model

**Change**: `implement-stock-domain-model`
**Schema**: `spec-driven`
**Story Reference**: `tasks.md` §Story-1.1 | Epic-1: Stock Information Context

---

## 1. Package Structure Setup

- [ ] 1.1 Create `src/stock_context/__init__.py` package init file
- [ ] 1.2 Create `src/stock_context/domain/__init__.py` package init file
- [ ] 1.3 Create empty placeholder files: `ticker.py`, `exchange.py`, `stock_id.py`, `stock.py`, `exceptions.py` inside `src/stock_context/domain/`
- [ ] 1.4 Create `src/stock_context/factory.py` (empty)
- [ ] 1.5 Create `src/stock_context/repository.py` (empty)
- [ ] 1.6 Create `tests/unit/stock_context/__init__.py`
- [ ] 1.7 Create `tests/unit/stock_context/domain/__init__.py`

---

## 2. Domain Exceptions

- [ ] 2.1 Implement `StockDomainError` base exception class in `domain/exceptions.py`
- [ ] 2.2 Implement `InvalidTickerError(StockDomainError)` with a message that includes the invalid ticker value and reason
- [ ] 2.3 Implement `InvalidExchangeError(StockDomainError)` with a message that includes the invalid exchange value and reason

---

## 3. Ticker Value Object

- [ ] 3.1 Write failing tests in `tests/unit/stock_context/domain/test_ticker.py`:
  - Valid ticker is accepted
  - Lowercase ticker is rejected (`ValueError`)
  - Ticker exceeding 5 characters is rejected (`ValueError`)
  - Empty ticker is rejected (`ValueError`)
  - Ticker with special characters is rejected (`ValueError`)
  - Two tickers with same symbol are equal (value equality + hash)
  - Ticker mutation raises `FrozenInstanceError`
- [ ] 3.2 Implement `Ticker` as `@dataclass(frozen=True)` in `domain/ticker.py` with a single `value: str` field
- [ ] 3.3 Implement `__post_init__` validation: non-empty, max 5 chars, matches `^[A-Z0-9]{1,5}$`
- [ ] 3.4 Confirm all `test_ticker.py` tests pass

---

## 4. Exchange Enum

- [ ] 4.1 Write failing tests in `tests/unit/stock_context/domain/test_exchange.py`:
  - `Exchange.NSE` value equals string `"NSE"`
  - Invalid exchange string raises `ValueError`
  - Exchange is usable as a dict key (hashable)
- [ ] 4.2 Implement `Exchange(str, Enum)` in `domain/exchange.py` with members: `NSE`, `BSE`, `NYSE`, `NASDAQ`, `LSE`
- [ ] 4.3 Confirm all `test_exchange.py` tests pass

---

## 5. StockId Value Object

- [ ] 5.1 Write failing tests in `tests/unit/stock_context/domain/test_stock_id.py`:
  - StockId equality by value (same ticker + exchange = equal, same hash)
  - StockId with different exchange is not equal
  - StockId mutation raises `FrozenInstanceError`
- [ ] 5.2 Implement `StockId` as `@dataclass(frozen=True)` in `domain/stock_id.py` with fields: `ticker: Ticker`, `exchange: Exchange`
- [ ] 5.3 Confirm all `test_stock_id.py` tests pass

---

## 6. Stock Aggregate Root

- [ ] 6.1 Write failing tests in `tests/unit/stock_context/domain/test_stock.py`:
  - Stock is created with all required attributes and they are accessible
  - Empty `company_name` raises `ValueError`
  - Empty `sector` raises `ValueError`
  - Negative `market_cap` raises `ValueError`
  - `stock.stock_id.ticker.value` and `stock.stock_id.exchange` are correct
  - `stock.ticker` convenience property returns the ticker symbol string
- [ ] 6.2 Implement `Stock` as `@dataclass` in `domain/stock.py` with fields:
  - `stock_id: StockId`
  - `company_name: str`
  - `sector: str`
  - `market_cap: float`
  - `last_update: datetime`
- [ ] 6.3 Implement `__post_init__` validation: non-empty `company_name`, non-empty `sector`, `market_cap >= 0`
- [ ] 6.4 Implement `ticker` as a `@property` returning `self.stock_id.ticker.value`
- [ ] 6.5 Confirm all `test_stock.py` tests pass

---

## 7. StockRepository Interface + In-Memory Fake

- [ ] 7.1 Write failing tests in `tests/unit/stock_context/domain/test_stock_repository.py`:
  - Incomplete subclass (missing `find_by_ticker`) cannot be instantiated (`TypeError`)
  - `find_by_ticker` returns a `Stock` when found
  - `find_by_ticker` returns `None` when not found
  - `find_by_ticker` returns `None` when exchange does not match
  - `find_all` returns `[]` on empty repo
  - `find_all` returns all saved stocks
  - `exists` returns `True` for a stored stock
  - `exists` returns `False` for an absent stock
  - `save` makes a stock retrievable via `find_by_ticker`
  - Saving same `StockId` twice overwrites the previous record
  - New `InMemoryStockRepository` instance starts empty
  - Two instances do not share state
  - `InMemoryStockRepository` is a subclass of `StockRepository`
- [ ] 7.2 Implement `StockRepository(ABC)` in `repository.py` with `@abstractmethod` decorators for: `find_by_ticker`, `find_all`, `exists`, `save`
- [ ] 7.3 Implement `InMemoryStockRepository(StockRepository)` in `repository.py` using `dict[StockId, Stock]` as internal store; keyed by `StockId`
- [ ] 7.4 Confirm all `test_stock_repository.py` tests pass

---

## 8. StockFactory

- [ ] 8.1 Write failing tests in `tests/unit/stock_context/domain/test_stock_factory.py`:
  - Lowercase ticker `"sbin"` is normalised to `"SBIN"` in returned `Stock`
  - Valid uppercase ticker `"TCS"` is accepted unchanged
  - Ticker `"SB-IN"` raises `InvalidTickerError`
  - Ticker `"TOOLONG"` raises `InvalidTickerError`
  - Empty ticker `""` raises `InvalidTickerError`
  - Lowercase exchange `"nse"` is normalised to `Exchange.NSE`
  - Unknown exchange `"UNKNOWN"` raises `InvalidExchangeError`
  - Empty exchange `""` raises `InvalidExchangeError`
  - `InvalidTickerError` is catchable as `StockDomainError`
  - `InvalidExchangeError` is catchable as `StockDomainError`
  - Exception message for `InvalidTickerError` contains the invalid value and reason
  - Factory callable directly on class without instantiation (`StockFactory.create(...)`)
- [ ] 8.2 Implement `StockFactory` class in `factory.py` with a single `@staticmethod create(ticker: str, exchange: str, company_name: str, sector: str, market_cap: float, last_update: datetime) -> Stock`
- [ ] 8.3 Implement normalisation: `ticker.strip().upper()`, `exchange.strip().upper()`
- [ ] 8.4 Implement ticker validation: catch `ValueError` from `Ticker(...)` and re-raise as `InvalidTickerError`
- [ ] 8.5 Implement exchange validation: catch `ValueError` from `Exchange(...)` and re-raise as `InvalidExchangeError`
- [ ] 8.6 Confirm all `test_stock_factory.py` tests pass

---

## 9. Final Validation

- [ ] 9.1 Run full unit test suite and confirm all tests pass with no errors:
  ```
  pytest tests/unit/stock_context/ -v
  ```
- [ ] 9.2 Confirm no cross-context imports exist in `src/stock_context/` (no imports from `valuation_context` or `news_context`)
- [ ] 9.3 Confirm domain layer has no infrastructure imports (no `pymongo`, `fastapi`, `redis`, `influxdb`)
- [ ] 9.4 Confirm `StockFactory` is the only construction path used in all tests (no direct `Stock(...)` calls from outside the domain package)
- [ ] 9.5 Review all spec scenarios in `specs/stock-aggregate/spec.md`, `specs/stock-factory/spec.md`, and `specs/stock-repository/spec.md` — confirm every scenario has a corresponding passing test
