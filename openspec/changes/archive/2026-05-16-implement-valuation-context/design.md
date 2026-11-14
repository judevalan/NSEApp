# Design: Implement Valuation Context

## Context

The Stock Information Context is complete and battle-tested (182 passing unit tests).
`src/valuation_context/domain/` currently exists but is entirely empty.

The Valuation Analysis Context is the most technically complex part of Phase 0:
- It introduces **three external dependencies** (Yahoo Finance, InfluxDB, Redis)
- It spans **two storage technologies** (InfluxDB for time-series metrics, Redis for cache)
- It requires an **Anti-Corruption Layer** to shield the domain from Yahoo Finance's API
- It introduces the **Strategy pattern** for pluggable valuation rules
- It must meet a **< 500ms latency** requirement under load (ADR-5)

**Constraints**:
- Python 3.10+ with strict type hints
- DDD: no infrastructure imports in domain layer; no domain logic in repositories
- Package isolation: `valuation_context` must not import from `stock_context` internals
  (only from its public interface — `Ticker`, `Exchange`)
- ADR-3: Valuation context owns its own InfluxDB measurements; no shared schema with other contexts
- ADR-4: Financial metrics stored in time-series DB (InfluxDB/TimescaleDB); not MongoDB
- ADR-5: Redis cache-aside with 300s TTL wraps all metric queries

**Stakeholders**: Stories 2.1–2.6 (Epic-2), Story-3.4 (Stock Query Service consumes
`ValuationService`), Story-3.5 (REST API exposes valuation results).

---

## Goals / Non-Goals

**Goals:**
- Define all financial metric value objects (`PERatio`, `PBRatio`, `PriceToCashFlow`,
  `MoneyAmount`, `MetricTimestamp`) as immutable, validated types
- Define `FinancialMetrics` aggregate — immutable snapshot at a point in time
- Define `ValuationScore` enum and `ValuationAssessment` aggregate
- Implement `ValuationStrategy` ABC + `NormalValuationStrategy` (MVP thresholds)
- Stub `BankingStockValuationStrategy` (Phase 1 placeholder — not functional in Phase 0)
- Define `MetricsRepository` ABC + `InMemoryMetricsRepository` fake for unit testing
- Implement `YahooFinanceAdapter` ACL — fetches real metrics with retry and fallback
- Implement Redis cache-aside layer wrapping `MetricsRepository`
- Implement `ValuationService` — orchestrates fetch → assess → return
- Write TDD unit tests for domain layer; ATDD integration tests for repository and ACL
- Define InfluxDB schema for `stock_metrics` measurement

**Non-Goals:**
- InfluxDB concrete `MetricsRepository` implementation (marked as TODO stub; Story-2.2
  requires infra setup first)
- MongoDB `valuation_rules` collection (Phase 1+; thresholds are hardcoded in strategies for MVP)
- News context (Epic-3)
- REST API endpoint (Story-3.5)
- User-configurable valuation rules (Phase 1+)
- Sentiment analysis or AI scoring (Phase 2+)

---

## Decisions

### Decision 1: FinancialMetrics as an Immutable Dataclass (not a frozen dataclass)

**Choice**: `@dataclass` with `__post_init__` validation and `__setattr__` override to
prevent mutation. Fields are typed value objects, not raw floats.

**Rationale**:
- `FinancialMetrics` contains object fields (`PERatio`, `MoneyAmount`) — frozen dataclasses
  require all fields to be hashable, and `MoneyAmount` holds a `Decimal` (hashable), but the
  pattern becomes fragile when new fields are added
- Explicit `__setattr__` override gives the same immutability guarantee with clearer error
  messages than `FrozenInstanceError`
- `FinancialMetrics` is a snapshot — it should never be mutated after construction;
  this is enforced at runtime

**Alternative considered**: Pydantic `BaseModel` with `model_config = ConfigDict(frozen=True)`.
Rejected — Pydantic belongs in the infrastructure/API layer; domain objects must not depend
on a serialisation framework.

---

### Decision 2: Ratio Value Objects Encode Business Logic

**Choice**: Each ratio value object (`PERatio`, `PBRatio`, `PriceToCashFlow`) exposes a
`is_undervalued() -> bool` method encoding the MVP threshold directly on the type.

**Rationale**:
- Threshold knowledge belongs in the domain, not in the strategy implementation
- Strategy implementations call `metrics.pe_ratio.is_undervalued()` — readable and self-documenting
- Thresholds are constants, not DB-driven in Phase 0 (MongoDB `valuation_rules` is Phase 1+)
- Makes unit testing of individual ratio logic trivial and independent of the full strategy

**Alternative considered**: Thresholds only in `NormalValuationStrategy`, not in value objects.
Rejected — strategy then contains magic numbers; value objects are dumb containers.

**Alternative considered**: DB-driven thresholds from MongoDB `valuation_rules`. Rejected for
Phase 0 — adds infrastructure complexity; hardcoded thresholds are per `spec.md:3.3`.

---

### Decision 3: ValuationStrategy as an Abstract Base Class

**Choice**: `ValuationStrategy(ABC)` with a single `@abstractmethod assess(metrics) -> ValuationAssessment`.

**Rationale**:
- Strategy pattern (ADR per `plan.md:2.2`) enables swapping valuation logic per stock type
- `NormalValuationStrategy` is the MVP implementation
- `BankingStockValuationStrategy` stub is defined in Phase 0 but raises `NotImplementedError`
  until Phase 1 — this signals intent without blocking current delivery
- `ValuationService` depends only on the ABC; injection makes unit testing trivial

**Alternative considered**: Single `assess()` function with `stock_type` parameter and `if/elif`
branching. Rejected — violates Open/Closed principle; adding new stock types requires editing
existing code.

---

### Decision 4: ValuationAssessment with ConfidenceLevel Scoring

**Choice**: `ValuationAssessment` holds `score: ValuationScore`, `reason: str`, and
`confidence: int` (0–100). Confidence is computed as `(passing_metrics / total_metrics) * 100`.

**Rationale**:
- Retail investors need nuance — "UNDERVALUED with 75% confidence" is more useful than a
  binary signal
- `reason` string (e.g. `"P/E 12 (< 15) + P/B 0.8 (< 1) + P/CF 6 (< 10) = UNDERVALUED"`)
  makes the assessment auditable and explainable
- Confidence of 100 = all metrics align; 50–99 = most align; < 50 = conflicting signals
  (per `spec.md:3.3`)

---

### Decision 5: Cache-Aside Pattern with CachingMetricsRepository Decorator

**Choice**: `CachingMetricsRepository` wraps any `MetricsRepository` implementation and
intercepts `get_latest()` calls — checks Redis first, falls back to the wrapped repository
on miss, writes result back to Redis.

**Rationale**:
- Decorator pattern keeps the cache concern fully separate from both the domain and the
  InfluxDB implementation — each can be tested in isolation
- `ValuationService` depends on `MetricsRepository` ABC; it never knows whether caching
  is active
- Cache miss → InfluxDB fallback is transparent; no error propagation
- TTL of 300s matches the Yahoo Finance polling frequency (ADR-5)

**Alternative considered**: Cache logic inside `InfluxDBMetricsRepository`.
Rejected — couples two infrastructure concerns; breaks single responsibility; harder to test.

---

### Decision 6: YahooFinanceAdapter with Exponential Backoff

**Choice**: `YahooFinanceAdapter` uses `yfinance` Python library with a retry decorator
(max 3 attempts, exponential backoff: 1s → 2s → 4s). On final failure it raises
`MetricsFetchError` (a domain exception).

**Rationale**:
- Yahoo Finance free tier enforces rate limits; naive retry without backoff exacerbates throttling
- 3 retries covers transient network failures without blocking the API response for too long
- `MetricsFetchError` allows `ValuationService` to return a degraded response (stale metrics
  with `is_stale=True` flag) rather than a hard 500 error

**Alternative considered**: `requests` library with manual JSON parsing of Yahoo Finance
undocumented API. Rejected — `yfinance` library handles auth, endpoint discovery, and field
mapping; re-implementing is unnecessary complexity.

---

### Decision 7: InfluxDB Schema Design

**Choice**: Single measurement `stock_metrics` with tags `ticker`, `exchange`, `sector` and
fields `pe_ratio`, `pb_ratio`, `price_to_cash_flow`, `eps_inr`, `debt_inr`, `market_cap_inr`.
All field values are `float`. Timestamp is Unix epoch (nanosecond precision, InfluxDB default).

**Rationale**:
- Tags are indexed in InfluxDB — queries by `ticker` and `exchange` are fast (O(1) tag lookup)
- `sector` as a tag enables future range queries ("all Finance sector stocks in last 1 hour")
  without a full scan
- Single measurement (not per-ticker measurements) — simpler schema; InfluxDB handles
  high-cardinality tags efficiently
- All monetary fields in INR for Phase 0 (NSE primary market); Phase 1 adds currency tag

**Alternative considered**: One measurement per ticker (e.g. `stock_metrics_SBIN`).
Rejected — InfluxDB cardinality explodes with 2K+ NSE tickers; not the intended data model.

---

## Package Layout

```
src/
└── valuation_context/
    ├── __init__.py
    ├── domain/
    │   ├── __init__.py
    │   ├── value_objects.py      ← PERatio, PBRatio, PriceToCashFlow, MoneyAmount, MetricTimestamp
    │   ├── financial_metrics.py  ← FinancialMetrics aggregate
    │   ├── valuation_score.py    ← ValuationScore enum
    │   ├── valuation_assessment.py ← ValuationAssessment aggregate
    │   ├── valuation_strategy.py ← ValuationStrategy ABC + NormalValuationStrategy
    │   │                           + BankingStockValuationStrategy stub
    │   └── exceptions.py         ← MetricsFetchError, MetricsNotFoundError,
    │                               ValuationContextError
    ├── repository.py             ← MetricsRepository ABC + InMemoryMetricsRepository
    ├── service.py                ← ValuationService
    └── infrastructure/
        ├── __init__.py
        ├── yahoo_finance_adapter.py  ← YahooFinanceAdapter (ACL)
        ├── caching_repository.py     ← CachingMetricsRepository (Redis decorator)
        └── influxdb_repository.py    ← InfluxDBMetricsRepository (stub for Story-2.2)

tests/
├── unit/
│   └── valuation_context/
│       ├── __init__.py
│       ├── test_value_objects.py
│       ├── test_financial_metrics.py
│       ├── test_valuation_assessment.py
│       └── test_valuation_strategy.py
└── integration/
    └── valuation_context/
        ├── __init__.py
        ├── test_yahoo_finance_adapter.py  ← @pytest.mark.integration (skipped in CI)
        └── test_caching_repository.py     ← requires Redis; @pytest.mark.integration
```

---

## Risks / Trade-offs

| Risk | Mitigation |
|------|-----------|
| Yahoo Finance API is unofficial and undocumented; may break without notice | Abstract behind `YahooFinanceAdapter` ACL — swap to another provider without touching domain code; monitor for `yfinance` library updates |
| InfluxDB not yet provisioned (Story-2.2 is a separate infrastructure story) | `InfluxDBMetricsRepository` is implemented as a stub that raises `NotImplementedError`; all tests use `InMemoryMetricsRepository`; Story-2.2 provides the concrete impl |
| Redis unavailable causes `CachingMetricsRepository` to fail | Catch `redis.ConnectionError` and fall back silently to the wrapped repository; log warning; never propagate cache errors to callers |
| `yfinance` rate limiting under high query volume | Exponential backoff + `MetricsFetchError` degraded response; future: batch polling job (Story-3.6) reduces per-query API calls |
| `ConfidenceLevel` calculation is a simple ratio — may feel arbitrary to investors | Document formula clearly in `ScoringReason` string; Phase 1+ can introduce ML-weighted confidence |
| `MetricTimestamp` validation (< 1 hour old) may fail if Yahoo Finance is slow | Mark metrics as `is_stale=True` instead of raising; API response includes `data_freshness` field so users can see age |
| Phase 0 monetary values assume INR; Phase 1 needs multi-currency `MoneyAmount` | `MoneyAmount` includes a `currency: str` field from day one; Phase 0 defaults to `"INR"`; no breaking change in Phase 1 |

---

## Migration Plan

This is a greenfield implementation — no existing valuation code to migrate.

**Deployment steps**:
1. Create `src/valuation_context/` package with domain layer
2. Write unit tests first (TDD) — all failing
3. Implement domain: value objects → aggregates → strategy → service
4. All unit tests green
5. Implement `YahooFinanceAdapter` + `CachingMetricsRepository`
6. Integration tests pass (requires local Redis; Yahoo Finance tests marked `@slow`)
7. `InfluxDBMetricsRepository` stub in place — Story-2.2 fills the concrete implementation
8. `ValuationService` callable from Story-3.4 (Stock Query Application Service)

**Rollback**: N/A — new package; removing `src/valuation_context/` fully reverts the change
with no impact on the Stock Information Context.

---

## Open Questions

| # | Question | Owner | Resolution Target |
|---|----------|-------|------------------|
| 1 | Should `MetricTimestamp` validation use a max age of 1 hour (tasks.md) or 5 minutes (spec.md)? `tasks.md:Story-2.1` says < 1 hour; `spec.md:3.2` says metrics older than 5 minutes are marked "stale". | Domain team | Before Story-2.1 implementation |
| 2 | `MoneyAmount` currency: should Phase 0 enforce `currency == "INR"` or just default to it? Enforcing breaks Story-2.3 when Yahoo Finance returns USD values for global tickers. | Architecture | Before Story-2.3 |
| 3 | `BankingStockValuationStrategy` P/B threshold is 1.5 (spec.md:3.2). Should the stub raise `NotImplementedError` or silently delegate to `NormalValuationStrategy` until Phase 1? Delegating avoids errors but silently applies wrong thresholds. | Domain team | Before Story-2.4 |
| 4 | InfluxDB vs TimescaleDB: `plan.md:ADR-4` lists both as options. Which is the target for Story-2.2? This affects the `influxdb_repository.py` stub interface. | Architecture | Before Story-2.2 |

---

## References

- **Proposal**: [`proposal.md`](./proposal.md)
- **Domain Spec**: [`nseapp-domain-model.md`](../../specs/nseapp-domain-model.md) §2 (Valuation Analysis Context)
- **Architecture Spec**: [`nseapp-architecture.md`](../../specs/nseapp-architecture.md) §1 (ADR-4, ADR-5)
- **Constitution**: [`spec.md`](../../../spec.md) §3.2–3.3 | [`plan.md`](../../../plan.md) §2.2
- **Stories**: [`tasks.md`](../../../tasks.md) §Epic-2 (Stories 2.1–2.6)
