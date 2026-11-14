# Proposal: Implement Stock Domain Model

## Why

NSEApp needs a strongly-typed, DDD-compliant Stock aggregate as the foundational building block
for all downstream contexts (Valuation Analysis, News). Without an immutable, validated Stock
domain model, there is no reliable entry point for ticker queries, metric lookups, or news
retrieval — making all Phase 0 epics blocked.

## What Changes

- **NEW** `Ticker` value object — immutable, validates uppercase alphanumeric, 1–5 characters
- **NEW** `Exchange` enum — supported values: NSE, BSE, NYSE, NASDAQ, etc.
- **NEW** `StockId` value object — immutable composite of `Ticker + Exchange`
- **NEW** `Stock` aggregate root — attributes: ticker, company_name, sector, market_cap, exchange, last_update
- **NEW** `StockFactory` — enforces construction-time business rule validation
- **NEW** `StockRepository` interface — `find_by_ticker()`, `find_all()`, `exists()`
- **NEW** Unit tests (TDD) — cover ticker validation, stock invariants, and factory rejection cases

No breaking changes — this is a greenfield implementation of Epic-1 (Stock Information Context).

## Capabilities

### New Capabilities

- `stock-aggregate`: Core Stock aggregate root with Ticker, Exchange, StockId value objects and business invariant enforcement
- `stock-factory`: StockFactory for validated construction of Stock aggregates across all creation paths
- `stock-repository`: StockRepository interface (abstract) for decoupled data access, with in-memory fake for unit testing

### Modified Capabilities

_(none — no existing specs are changing requirements)_

## Impact

- **Code**: New package `src/stock_context/domain/` — entities, value objects, factory; new `src/stock_context/repository/` — interface + in-memory fake
- **Tests**: New `tests/unit/stock_context/domain/` — TDD unit tests for all value objects and the aggregate root
- **APIs**: No API changes in this change; REST endpoints are addressed in Story-3.5
- **Dependencies**: No new external dependencies; pure domain layer (no DB, no framework calls)
- **Downstream**: Unblocks Story-1.2 (StockRepository MongoDB impl), Story-1.3 (DB seeding), Story-1.4 (StockFactory), and all Epic-2 valuation stories that depend on a valid Stock entry point

**Linked Spec**: `nseapp-domain-model` §2 (Stock Information Context) | `spec.md` §3.1 (Stock Aggregate)  
**Story Reference**: `nseapp-phase0-tasks` Story-1.1 | `tasks.md` §Epic-1
