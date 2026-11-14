# NSEApp Architecture & Design

**Spec ID**: `nseapp-architecture`  
**Version**: `1.0.0`  
**Status**: ACTIVE  
**Last Updated**: May 10, 2026

---

## Overview

NSEApp Phase 0 uses a monolithic Python architecture with bounded context separation via packages, designed to extract cleanly to microservices in Phase 1.

**Source of Truth**: `plan.md` (Constitutional document)

---

## 1. Architectural Decision Records (ADRs)

### ADR-1: Monolithic Deployment (Phase 0)

**Status**: ACCEPTED

**Context**: MVP requires rapid development velocity with minimal operational overhead.

**Decision**: Build Phase 0 as a single Python monolith with internal bounded context separation via packages.

**Rationale**:
- Faster development velocity for MVP
- Direct function calls between contexts (no RPC/HTTP overhead)
- Shared caching layer (Redis) with lower latency
- Simplified debugging and testing

**Consequences**:
- Single point of failure (requires robust health checks)
- Harder to scale individual contexts independently (Phase 0 acceptable load)
- Must maintain clean package boundaries to enable future microservices extraction

**Mitigation**:
- Enforce strict package isolation; no cross-package imports of internal modules
- Design repositories and service interfaces to be extraction-ready
- Plan microservices refactor in Phase 1 ADRs

---

### ADR-2: Synchronous Inter-Context Communication

**Status**: ACCEPTED (evolves to async in Phase 1)

**Decision**: Phase 0 contexts communicate via synchronous HTTP/REST APIs (internal within monolith).

**Rationale**:
- MVP simplicity; no message queue infrastructure
- Tight coupling acceptable for single process
- Easier debugging; request/response traceability
- Lower latency (< 100ms internal calls)

**Consequences**:
- Difficult to scale individual contexts if one becomes bottleneck
- Risk of cascading failures

**Mitigation**:
- Implement circuit breaker pattern for inter-context calls
- Set aggressive timeouts (< 200ms) to fail fast
- Design for eventual event-driven migration (Phase 1: ADR-2-Phase1)

---

### ADR-3: Database Isolation per Context

**Status**: ACCEPTED

**Decision**: Each bounded context owns separate MongoDB collections; no shared database schema.

**Rationale**:
- Prevents implicit coupling via shared tables
- Enables independent schema evolution
- Extracts cleanly to microservices in Phase 1 (separate MongoDB instances per context)
- Supports DDD principle: no shared domain models across contexts

**Consequences**:
- Requires explicit APIs for cross-context data access (no direct joins)
- Potential data inconsistency (eventual consistency acceptable)

**Mitigation**:
- Document context-level invariants clearly
- Use event-driven consistency in Phase 1+
- For Phase 0, accept eventual consistency (metrics lag news by minutes)

---

### ADR-4: Time-Series Database for Financial Metrics

**Status**: ACCEPTED

**Decision**: Store historical financial metrics in dedicated time-series database (InfluxDB or TimescaleDB).

**Rationale**:
- Financial metrics are time-series data (P/E, P/B at different timestamps)
- Time-series DB optimized for range queries (metrics over time intervals)
- Enables temporal analysis (Phase 2: "Was this stock overvalued 3 months ago?")
- Better compression for high-volume metric data

**Consequences**:
- Additional database technology to manage and monitor
- Dual database architecture (MongoDB for state, InfluxDB for metrics history)
- Query complexity: fetch from InfluxDB, join with MongoDB stock metadata

**Mitigation**:
- Use managed time-series DB service (AWS TimescaleDB, Timescale Cloud)
- Abstract time-series access behind repository interface
- Plan extraction to separate metrics microservice (Phase 1)

---

## 2. System Architecture Diagram

```
┌─────────────────────────────────────────────┐
│          FastAPI REST Server (Port 8000)    │
└─────────────────────────────────────────────┘
                       │
        ┌──────────────┼──────────────┐
        │              │              │
    ┌───▼────┐   ┌────▼────┐   ┌───▼────┐
    │ Stock  │   │Valuation│   │ News   │
    │Context │   │ Context │   │Context │
    └───┬────┘   └────┬────┘   └───┬────┘
        │             │             │
    ┌───▼─────────────▼─────────────▼──┐
    │    Repository Layer (DAOs)        │
    └───┬─────────────┬─────────────┬──┘
        │             │             │
    ┌───▼──────┐ ┌───▼──────┐ ┌──▼──────┐
    │ MongoDB  │ │InfluxDB  │ │  Redis  │
    │(Stocks)  │ │(Metrics) │ │(Cache)  │
    └──────────┘ └──────────┘ └─────────┘
```

---

## 3. Package Structure

```
src/
├── stock_context/
│   ├── domain/
│   │   ├── stock.py (Stock aggregate)
│   │   ├── ticker.py (Ticker value object)
│   │   └── exchange.py (Exchange enum)
│   ├── repository.py (StockRepository interface)
│   ├── service.py (Stock service/use cases)
│   └── infrastructure/
│       └── mongodb_repository.py (Concrete implementation)
├── valuation_context/
│   ├── domain/
│   │   ├── financial_metrics.py
│   │   ├── pe_ratio.py (PERatio value object)
│   │   └── valuation_score.py
│   ├── repository.py
│   └── service.py
├── news_context/
│   ├── domain/
│   │   └── article.py
│   ├── repository.py
│   └── service.py
├── shared/
│   ├── value_objects/ (Cross-context types)
│   └── exceptions.py
└── api/
    └── routes/ (REST endpoints)
```

---

## 4. Technology Stack

**Framework**: FastAPI (async, type-safe)  
**Language**: Python 3.10+  
**Primary Database**: MongoDB (document store)  
**Time-Series DB**: InfluxDB or TimescaleDB  
**Cache**: Redis  
**Testing**: pytest + BDD (behave)  
**CI/CD**: GitHub Actions  
**Deployment**: Docker + Kubernetes (Phase 1)

---

## 5. Quality Gates

- [ ] Package boundaries enforced (no cross-context imports)
- [ ] All repositories implement extraction-ready interface
- [ ] Circuit breaker implemented for inter-context calls
- [ ] Timeouts set to fail-fast (< 200ms)
- [ ] Database schema supports eventual consistency
- [ ] Design ready for Phase 1 microservices extraction

---

## Related Documents

- **Domain Model**: [nseapp-domain-model.md](./nseapp-domain-model.md)
- **Constitution**: [plan.md](../../plan.md)
- **Work Items**: [tasks.md](../../tasks.md)
