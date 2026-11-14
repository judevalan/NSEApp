# Proposal: Implement Valuation Context

## Why

The Stock Information Context is now complete and provides a validated `Stock` aggregate as
the entry point for all queries. The Valuation Analysis Context is the next critical layer —
without it, NSEApp cannot answer its core question: *"Is this stock undervalued, fairly
valued, or overvalued?"* Implementing this context unblocks the unified API (Epic-3) and
delivers the primary value proposition of Phase 0 to retail investors.

## What Changes

- **NEW** `PERatio`, `PBRatio`, `PriceToCashFlow`, `MoneyAmount`, `MetricTimestamp` value
  objects — immutable, validated numeric types for financial ratios
- **NEW** `FinancialMetrics` aggregate — immutable snapshot of all ratios at a point in time
- **NEW** `ValuationScore` enum — `UNDERVALUED | FAIRLY_VALUED | OVERVALUED`
- **NEW** `ValuationAssessment` aggregate — domain judgment combining score, human-readable
  reason, and confidence level (0–100)
- **NEW** `ValuationStrategy` abstract interface — pluggable assessment logic per stock type
- **NEW** `NormalValuationStrategy` — MVP implementation applying spec-defined thresholds
  (P/E < 15, P/B < 1, P/CF < 10, low debt)
- **NEW** `BankingStockValuationStrategy` stub — Phase 1 placeholder (P/B threshold = 1.5)
- **NEW** `MetricsRepository` abstract interface — `get_latest()`, `get_timeseries()`
- **NEW** `InMemoryMetricsRepository` — fake implementation for unit testing
- **NEW** `YahooFinanceAdapter` (ACL) — wraps Yahoo Finance API; translates raw data to domain
  value objects; handles retries, rate limiting, error recovery
- **NEW** `ValuationService` — orchestrates: fetch metrics → apply strategy → return assessment
- **NEW** Redis caching layer — `stock_metrics:{ticker}:latest` key; 300s TTL; wraps
  `MetricsRepository` with cache-aside pattern
- **NEW** InfluxDB schema — `stock_metrics` measurement; tags: ticker, exchange, sector;
  fields: pe_ratio, pb_ratio, price_to_cash_flow, eps, debt, market_cap
- **NEW** Unit tests (TDD) — all value objects, aggregates, strategy paths, confidence scoring
- **NEW** Integration tests (ATDD) — repository, ACL, cache behaviour

No breaking changes to the Stock Information Context.

## Capabilities

### New Capabilities

- `financial-metrics`: Immutable `FinancialMetrics` aggregate with all ratio value objects
  (`PERatio`, `PBRatio`, `PriceToCashFlow`, `MoneyAmount`, `MetricTimestamp`) and validation rules
- `valuation-assessment`: `ValuationAssessment` aggregate with `ValuationScore`, `ScoringReason`,
  and `ConfidenceLevel`; encodes the domain judgment of stock valuation
- `valuation-strategy`: `ValuationStrategy` interface + `NormalValuationStrategy` implementation
  with spec-defined thresholds; Strategy pattern enables future per-investor-profile rules
- `metrics-repository`: `MetricsRepository` ABC + `InMemoryMetricsRepository` fake; decouples
  valuation logic from InfluxDB and Yahoo Finance infrastructure
- `yahoo-finance-acl`: `YahooFinanceAdapter` Anti-Corruption Layer; translates Yahoo Finance
  API responses to domain value objects with retry, rate limiting, and fallback handling
- `metrics-cache`: Redis cache-aside layer wrapping `MetricsRepository`; 300s TTL; reduces
  InfluxDB load and meets < 500ms query latency requirement

### Modified Capabilities

_(none — Stock Information Context specs are unchanged)_

## Impact

- **Code**: New package `src/valuation_context/domain/` — value objects, aggregates, strategy;
  `src/valuation_context/repository.py` — interface + fake; `src/valuation_context/service.py`
  — orchestration; `src/valuation_context/infrastructure/` — Yahoo Finance ACL, Redis cache,
  InfluxDB repository
- **Tests**: `tests/unit/valuation_context/` — TDD unit tests for all domain objects and
  strategy; `tests/integration/valuation_context/` — repository and ACL integration tests
- **External Dependencies**: `yfinance` (Yahoo Finance Python client), `redis-py` (Redis client),
  `influxdb-client` (InfluxDB Python client) added to `requirements.txt`
- **Infrastructure**: InfluxDB instance required (Docker or managed); Redis instance required
- **APIs**: No REST endpoint changes in this change; `ValuationService` is consumed by the
  unified API in Story-3.4
- **Downstream**: Unblocks Story-3.4 (Stock Query Application Service) and Story-3.5
  (REST API Endpoint) in Epic-3

**Linked Spec**: `nseapp-domain-model` §2 (Valuation Analysis Context) | `spec.md` §3.2–3.3
**Story References**: `nseapp-phase0-tasks` Stories 2.1–2.6 | `tasks.md` §Epic-2
