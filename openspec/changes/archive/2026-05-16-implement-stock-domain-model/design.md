# Design: Implement Stock Domain Model

## Context

NSEApp is a Phase 0 Python monolith with bounded context separation via packages (ADR-1).
The Stock Information Context is the foundational context — every other context (Valuation, News)
depends on a valid, resolved `Stock` aggregate to operate.

**Current State**: No domain code exists. The `src/stock_context/` package is empty. This design
covers the pure domain layer only — no database, no framework, no I/O.

**Constraints**:
- Python 3.10+ with strict type hints
- DDD principles: no domain logic in repositories; no infrastructure imports in domain layer
- Value objects must be immutable (enforced via `__slots__` or frozen dataclasses)
- Package boundaries must be clean — no cross-context internal imports (ADR-3)
- Design must be extraction-ready for Phase 1 microservices split (ADR-1 mitigation)

**Stakeholders**: Story-1.1 (domain model), Story-1.2 (repository), Story-1.4 (factory),
all Epic-2 valuation stories (consume `Stock` as entry point).

---

## Goals / Non-Goals

**Goals:**
- Define `Ticker`, `Exchange`, `StockId` as immutable, validated value objects
- Define `Stock` aggregate root with correct attributes and business invariants
- Define `StockRepository` abstract interface (no implementation in this change)
- Define `StockFactory` for validated construction of `Stock` aggregates
- Provide an in-memory fake `StockRepository` for unit testing
- Write TDD unit tests for all value objects, the aggregate, and the factory

**Non-Goals:**
- MongoDB implementation of `StockRepository` (Story-1.2)
- Database seeding / NSE stock list import (Story-1.3)
- Application service / use case orchestration (Story-3.4)
- REST API endpoints (Story-3.5)
- Any valuation or news domain code
- Redis caching (Story-2.6)

---

## Decisions

### Decision 1: Use Frozen Dataclasses for Value Objects

**Choice**: `@dataclass(frozen=True)` for `Ticker`, `StockId`, and numeric value objects.

**Rationale**:
- Immutability enforced at runtime by Python (raises `FrozenInstanceError` on mutation attempt)
- `__eq__` and `__hash__` generated automatically — value objects compare by value, not identity
- Clean, readable syntax; no boilerplate `__init__` needed
- Compatible with type checkers (mypy, pyright)

**Alternative considered**: Plain classes with `__slots__` and manual `__setattr__` override.
Rejected — more boilerplate, no auto-generated `__eq__`/`__hash__`.

**Alternative considered**: Pydantic `BaseModel`. Rejected for the domain layer — Pydantic is an
infrastructure concern; domain objects must not depend on a serialisation framework.

---

### Decision 2: Use Python `Enum` for Exchange

**Choice**: `class Exchange(str, Enum)` with values: `NSE`, `BSE`, `NYSE`, `NASDAQ`, `LSE`.

**Rationale**:
- Type-safe; prevents invalid exchange strings from entering the domain
- `str` mixin enables direct JSON serialisation and string comparison without adapters
- Extensible — new exchanges added without touching business logic
- Enums are hashable; can be used in sets and dict keys

**Alternative considered**: Validated string value object. Rejected — enum gives exhaustive
matching and IDE autocomplete; string offers no static guarantees.

---

### Decision 3: StockId as Composite Value Object (Ticker + Exchange)

**Choice**: `StockId` is a frozen dataclass composing `Ticker` and `Exchange`.

**Rationale**:
- Same ticker symbol exists on multiple exchanges (e.g., `SBIN` on NSE and BSE)
- Composite identity prevents collision; uniqueness is (ticker, exchange) pair per `spec.md:3.1`
- Immutable by definition — aggregate root ID must never change

**Alternative considered**: MongoDB `ObjectId` as the identity. Rejected — domain identity
should be business-meaningful, not infrastructure-assigned. ObjectId belongs in the repository layer.

---

### Decision 4: Validation in Value Object Constructors via `__post_init__`

**Choice**: All validation logic lives in `__post_init__` of frozen dataclasses.
Raises `ValueError` with a descriptive message on invariant violation.

**Rationale**:
- Domain invariants enforced at construction time — impossible to create invalid objects
- Consistent with DDD principle: value objects are always valid
- `ValueError` is idiomatic Python; no custom exception hierarchy needed at this layer
- `StockFactory` catches `ValueError` and translates to domain-level exceptions if needed

**Alternative considered**: Separate `validate()` class method called externally.
Rejected — callers could forget to call it; construction-time validation is safer.

---

### Decision 5: StockRepository as Abstract Base Class (ABC)

**Choice**: `StockRepository` defined as `abc.ABC` with `@abstractmethod` decorators.

**Rationale**:
- Enforces the interface contract at class definition time; missing implementations raise `TypeError`
- Enables dependency inversion — services depend on the interface, not the MongoDB implementation
- Fake in-memory implementation used in unit tests; MongoDB implementation in Story-1.2
- Extraction-ready: the interface does not change when MongoDB impl is swapped for a microservice HTTP client

**Methods**:
```
find_by_ticker(ticker: Ticker, exchange: Exchange) -> Optional[Stock]
find_all() -> List[Stock]
exists(ticker: Ticker, exchange: Exchange) -> bool
save(stock: Stock) -> None
```

---

### Decision 6: StockFactory as Static Method Class

**Choice**: `StockFactory` with a single `@staticmethod create(...)` method.

**Rationale**:
- Encapsulates all construction-time validation away from the `Stock` constructor
- `Stock.__init__` remains simple (dataclass-generated); factory enforces business rules
- Static method — no instance needed; natural for a pure function that maps raw inputs → domain object
- Centralises the creation path: all code that creates a `Stock` goes through the factory

**Factory responsibilities**:
1. Normalise ticker to uppercase
2. Validate ticker format (regex: `^[A-Z0-9]{1,5}$`)
3. Validate exchange is a known `Exchange` enum value
4. Construct and return `Stock` aggregate

---

## Package Layout

```
src/
└── stock_context/
    ├── __init__.py
    ├── domain/
    │   ├── __init__.py
    │   ├── ticker.py         ← Ticker value object
    │   ├── exchange.py       ← Exchange enum
    │   ├── stock_id.py       ← StockId composite value object
    │   ├── stock.py          ← Stock aggregate root
    │   └── exceptions.py     ← InvalidTickerError, InvalidExchangeError
    ├── factory.py            ← StockFactory
    └── repository.py         ← StockRepository ABC + InMemoryStockRepository (fake)

tests/
└── unit/
    └── stock_context/
        └── domain/
            ├── test_ticker.py
            ├── test_exchange.py
            ├── test_stock_id.py
            ├── test_stock.py
            └── test_stock_factory.py
```

---

## Risks / Trade-offs

| Risk | Mitigation |
|------|-----------|
| Frozen dataclasses cannot use mutable defaults (e.g., `list` fields) | Use `field(default_factory=...)` where needed; `Stock` has no collection fields in Phase 0 |
| `str` mixin on `Exchange` enum may cause confusion (enum member == string comparison) | Document clearly in docstrings; add type hints throughout |
| `StockFactory` validation duplicates `Ticker.__post_init__` validation | Accept duplication — factory normalises raw input (e.g., lowercase ticker); value object re-validates after normalisation. Two layers of defence |
| In-memory fake repository stores state across tests if not reset | Each test instantiates a fresh `InMemoryStockRepository()`; no shared state |
| Aggregate root has no `save()` / mutation methods — how do updates work? | `Stock` is reconstructed from repository on each query (stateless reads); `last_update` is set by the polling job, not the domain layer in Phase 0 |

---

## Migration Plan

This is a greenfield implementation — no existing code to migrate.

**Deployment steps**:
1. Create `src/stock_context/` package with domain layer files
2. Write unit tests first (TDD) — all should fail
3. Implement value objects, aggregate, factory, repository interface
4. All unit tests green
5. `StockRepository` ABC available for Story-1.2 (MongoDB implementation) to build against

**Rollback**: N/A — pure domain layer with no I/O; removing files reverts fully.

---

## Open Questions

| # | Question | Owner | Resolution Target |
|---|----------|-------|------------------|
| 1 | Should `MarketCap` be a `MoneyAmount` value object (with currency) or a plain `float`? Phase 0 is NSE-centric (INR), but Phase 1 adds USD stocks. | Domain team | Before Story-1.2 (repository schema must match) |
| 2 | Should `Stock.last_update` be set by the domain or the repository? Currently assumed to be set by the metrics polling job (infrastructure). | Architecture | Before Story-3.6 (polling job implementation) |
| 3 | Max ticker length is 1–5 chars for NSE/BSE. Global markets (NYSE) have tickers up to 5 chars too, but some ETFs use longer symbols. Confirm max length. | Domain expert | Before Story-1.3 (DB seeding validates against this rule) |

---

## References

- **Proposal**: [`proposal.md`](./proposal.md)
- **Domain Spec**: [`nseapp-domain-model.md`](../../specs/nseapp-domain-model.md) §2
- **Architecture Spec**: [`nseapp-architecture.md`](../../specs/nseapp-architecture.md) §3 (Package Structure)
- **Constitution**: [`spec.md`](../../../spec.md) §3.1 | [`plan.md`](../../../plan.md) §2.1
- **Story**: [`tasks.md`](../../../tasks.md) §Story-1.1
