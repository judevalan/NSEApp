# NSEApp Architecture Plan (plan.md)
## Architectural Decisions, Design Patterns, Deployment Model

**Constitution Version**: `plan-v0.2.1`  
**Last Updated**: June 20, 2026  
**Scope**: Phase 0 (MVP) + Phase 1 (User Auth, Event-Driven, Global Markets)

---

## 1. Architectural Decision Records (ADRs)

### ADR-1: Monolithic Deployment (Phase 0)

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

**Status**: ACCEPTED  
**Revised**: None

---

### ADR-2: Synchronous Inter-Context Communication

**Decision**: Phase 0 contexts communicate via synchronous HTTP/REST APIs (internal within monolith), not events.

**Rationale**:
- MVP simplicity; no message queue infrastructure
- Tight coupling acceptable for single process
- Easier debugging; request/response traceability
- Lower latency (< 100ms internal calls)

**Consequences**:
- Difficult to scale individual contexts if one becomes bottleneck
- Risk of cascading failures (Valuation context slow → Stock context timeout)
- Must extract to async event-driven architecture in Phase 1

**Mitigation**:
- Implement circuit breaker pattern for inter-context calls
- Set aggressive timeouts (< 200ms) to fail fast
- Design for eventual event-driven migration

**Status**: ACCEPTED  
**Evolved In**: Phase 1 (ADR-2-Phase1: Switch to event-driven via RabbitMQ/Kafka)

---

### ADR-3: Database Isolation per Context (Even in Monolith)

**Decision**: Each bounded context owns separate MongoDB collections; no shared database schema.

**Rationale**:
- Prevents implicit coupling via shared tables
- Enables independent schema evolution
- Extracts cleanly to microservices in Phase 1 (separate MongoDB instances per context)
- Supports DDD principle: no shared domain models across contexts

**Consequences**:
- Requires explicit APIs for cross-context data access (no direct joins)
- Potential data inconsistency (eventual consistency acceptable)
- Multiple database transactions → distributed transaction challenges (Phase 1 saga pattern)

**Mitigation**:
- Document context-level invariants clearly
- Use event-driven consistency in Phase 1+
- For Phase 0, accept eventual consistency (metrics lag news by minutes)

**Status**: ACCEPTED  
**Revised**: None

---

### ADR-4: Time-Series Database for Financial Metrics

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
- Use abstraction layer (Repository pattern) to hide InfluxDB details
- Cache common time-series queries in Redis
- Start with InfluxDB; switch to TimescaleDB if PostgreSQL familiarity preferred

**Status**: ACCEPTED  
**Revised**: None

---

### ADR-5: Caching Strategy: Time-Series Query Cache

**Decision**: Cache recent financial metric queries in Redis (60s TTL).

**Rationale**:
- Metrics refresh every 1-5 minutes (Yahoo Finance polling)
- Queries for same ticker within 60s should return same metrics
- Reduces Yahoo Finance API load; improves query latency < 500ms
- 60s TTL provides fresher data during market hours while avoiding rate limits

**Consequences**:
- Redis dependency (availability risk; not single point of failure if fallback to InfluxDB)
- Cache invalidation complexity (Phase 1: event-based invalidation)
- User sees same metrics for 5 min (acceptable; markets don't move that fast intraday)

**Mitigation**:
- Cache miss falls back to InfluxDB query (graceful degradation)
- Manual cache flush if emergency data correction needed
- Monitor cache hit ratio; adjust TTL if needed

**Status**: ACCEPTED  
**Revised**: None

---

## 2. Design Patterns per Bounded Context

### 2.1 Stock Information Context

**Primary Patterns**:
1. **Repository Pattern**: `StockRepository` abstracts MongoDB access
   - Interface: `find_by_ticker(ticker: Ticker) -> Stock`
   - Implementation: MongoDB query; caches in-memory (limited set of hot stocks)
   - Testing: Fake in-memory implementation for unit tests

2. **Factory Pattern**: `StockFactory` validates and constructs Stock aggregates
   - Ensures all invariants met (valid Ticker, Exchange pair exists)
   - Encapsulates validation logic (not in constructor)

3. **Value Object Pattern**: `Ticker`, `Exchange` are immutable value objects
   - Ticker: Uppercase alphanumeric, 1-5 chars; validated on construction
   - Exchange: Enum (NSE, BSE, NYSE, NASDAQ, etc.); type-safe

**Database Schema**:
```
Collection: stocks
{
  _id: ObjectId,
  ticker: "SBIN",
  exchange: "NSE",
  company_name: "State Bank of India",
  sector: "Finance",
  market_cap_inr: 4500000000000,
  is_active: true,
  created_at: Timestamp,
  updated_at: Timestamp
}
```

**Key Interfaces**:
```python
# Pseudo-code
class StockRepository:
    def find_by_ticker(self, ticker: Ticker) -> Optional[Stock]: ...
    def find_all(self) -> List[Stock]: ...
    def exists(self, ticker: Ticker) -> bool: ...

class StockFactory:
    @staticmethod
    def create(ticker: str, exchange: str, ...) -> Stock:
        # Validate inputs, construct Stock
        pass
```

---

### 2.2 Valuation Analysis Context

**Primary Patterns**:
1. **Strategy Pattern**: `ValuationStrategy` abstracts valuation rule computation
   - Base interface: `ValuationStrategy.assess(metrics: FinancialMetrics) -> ValuationScore`
   - Implementations: `NormalValuationStrategy` (MVP), `BankingStockValuationStrategy` (Phase 1)
   - Enables: Different thresholds per stock type; user-configurable rules (Phase 1+)

2. **Repository Pattern**: `MetricsRepository` abstracts InfluxDB access
   - Interface: `get_latest_metrics(ticker: Ticker) -> FinancialMetrics`
   - Interface: `get_metrics_timeseries(ticker: Ticker, start: DateTime, end: DateTime) -> List[FinancialMetrics]`
   - Caches via Redis layer

3. **Value Object Pattern**: `PERatio`, `PBRatio`, `PriceToCashFlow`, `MoneyAmount`
   - All immutable; validated on construction
   - Encode business logic (e.g., PERatio.is_undervalued() -> bool)

**Anti-Corruption Layer (ACL) for Yahoo Finance**:
- `YahooFinanceAdapter` wraps Yahoo Finance API
- Translates external data format → domain value objects
- Handles retries, rate limiting, error recovery
- **Ticker Suffix Fallback**: For Indian stocks (NSE/BSE), tries multiple ticker formats:
  - NSE: `.NS` → `.BO` → raw symbol (yfinance auto-appends .NS)
  - BSE: `.BO` → `.NS` → raw symbol
  - Default fallback: `["", ".NS", ".BO"]` for unknown exchanges
- **Rate Limiting**: 2-second minimum between requests to avoid 429 errors
- **Retry Logic**: Exponential backoff (1s → 2s → 4s) per ticker format

**Database Schema**:
```
Time-Series DB (InfluxDB):
Measurement: stock_metrics
Tags: ticker, exchange, sector
Fields: pe_ratio, pb_ratio, price_to_cash_flow, eps, debt, market_cap
Timestamp: Unix epoch

MongoDB Collection: valuation_rules
{
  _id: ObjectId,
  stock_type: "normal" | "banking" | "tech",
  pe_threshold: 15,
  pb_threshold: 1.0,
  price_cf_threshold: 10.0,
  debt_limit: "low",
  created_at: Timestamp
}
```

**Key Interfaces**:
```python
# Pseudo-code
class ValuationStrategy:
    def assess(self, metrics: FinancialMetrics) -> ValuationAssessment: ...

class MetricsRepository:
    def get_latest(self, ticker: Ticker) -> FinancialMetrics: ...
    def get_timeseries(self, ticker: Ticker, start, end) -> List[FinancialMetrics]: ...

class YahooFinanceAdapter:
    def fetch_metrics(self, ticker: Ticker) -> FinancialMetrics: ...
    # Handles retries, rate limiting, error translation
```

---

### 2.3 News Context

**Primary Patterns**:
1. **Anti-Corruption Layer (ACL)**: `NewsSourceAdapter` wraps external news APIs
   - Interfaces: `YahooNewsAdapter`, `BloombergAdapter` (Phase 1+)
   - Translates external format → domain `NewsArticle`
   - Handles pagination, rate limiting, error recovery

2. **Repository Pattern**: `NewsRepository` abstracts MongoDB access
   - Interface: `find_by_ticker(ticker: Ticker, limit: int, days: int) -> List[NewsArticle]`
   - Supports filtering by recency, source, sentiment (Phase 1+)

3. **Observer Pattern** (Phase 1+): News fetcher publishes `NewsArticlePublished` event
   - Other contexts subscribe to stay notified of new articles
   - Decouples news freshness from query-time fetch

**Database Schema**:
```
Collection: news_articles
{
  _id: ObjectId,
  article_id: "unique_hash",
  ticker: "SBIN",
  headline: "SBI Reports Strong Q4 Earnings",
  summary: "State Bank of India...",
  source: "Economic Times",
  published_at: Timestamp,
  fetched_at: Timestamp,
  sentiment: null (Phase 1: "positive" | "neutral" | "negative"),
  relevance_score: null (Phase 1: 0-100),
  url: "https://...",
  url_hash: "sha256_hash"  # For deduplication
}
```

**Key Interfaces**:
```python
# Pseudo-code
class NewsSourceAdapter:
    def fetch_recent(self, ticker: Ticker, days: int) -> List[NewsArticle]: ...

class NewsRepository:
    def find_by_ticker(self, ticker: Ticker, limit: int, days: int) -> List[NewsArticle]: ...
    def find_by_source(self, source: str, ticker: Ticker) -> List[NewsArticle]: ...
    def save(self, article: NewsArticle) -> None: ...
```

---

## 3. Application Services (Orchestration Layer)

Application Services orchestrate bounded contexts and enforce business rules.

### 3.1 Stock Query Service
```
Endpoint: GET /api/stocks/{ticker}?include=metrics,news,valuation

Flow:
1. StockService.get_stock_by_ticker(ticker)
   - Call StockInformation.find_by_ticker(ticker)
   - Validate stock exists
   
2. ValuationService.assess_stock(stock, metrics)
   - Call MetricsRepository.get_latest(ticker)
   - Apply ValuationStrategy (default: NormalValuationStrategy)
   - Return ValuationAssessment
   
3. NewsService.get_news(ticker)
   - Call NewsRepository.find_by_ticker(ticker, limit=5, days=7)
   - Filter by freshness; enrich with sentiment (Phase 1+)
   
4. Compose response:
   {
     stock: { ticker, company_name, sector, market_cap },
     metrics: { pe_ratio, pb_ratio, price_cf, eps, debt, timestamp },
     valuation: { score, reason, confidence },
     news: [ { headline, source, published_at, ... } ],
     data_freshness: { metrics_age_minutes: 2, ... }
   }
```

---

## 4. Deployment Model

### 4.1 Monolithic Architecture (Phase 0)

```
┌─────────────────────────────────────────────────┐
│         Python Monolith (FastAPI)               │
├─────────────────────────────────────────────────┤
│  REST API Layer                                 │
│  - GET /api/stocks/{ticker}                     │
│  - Health check, metrics endpoints              │
├─────────────────────────────────────────────────┤
│  Application Services Layer                     │
│  - StockQueryService                            │
│  - ValuationService                             │
│  - NewsService                                  │
├─────────────────────────────────────────────────┤
│  Bounded Contexts (Packages)                    │
│  - stock_info/                                  │
│  - valuation_analysis/                          │
│  - news/                                        │
│  - (Domain models, repositories, ACLs)          │
├─────────────────────────────────────────────────┤
│  Shared Infrastructure                          │
│  - Caching (Redis)                              │
│  - Metrics ingestion (Polling job)              │
│  - Event bus (Phase 1+)                         │
└─────────────────────────────────────────────────┘
         ↓              ↓              ↓
     MongoDB       InfluxDB/         Redis
   (stocks,     TimescaleDB       (cache)
   valuation,   (metrics)
   news)
```

### 4.2 Data Flow

**Incoming Query**:
```
User Query (HTTP)
  → FastAPI router
  → StockQueryService.get_stock(ticker)
    → StockRepository.find_by_ticker() [MongoDB]
    → MetricsRepository.get_latest() [InfluxDB, with Redis cache]
    → ValuationService.assess() [in-memory computation]
    → NewsRepository.find_by_ticker() [MongoDB]
  → Response (JSON)
```

**Metrics Ingestion (Background Job)**:
```
Every 1-5 minutes:
  → Yahoo Finance Adapter
    → Fetch latest metrics for all tracked stocks
    → Write to InfluxDB
    → Publish StockMetricsUpdated event (queue, Phase 1+)
    → Invalidate Redis cache
```

### 4.3 Infrastructure Requirements

**Compute**:
- 2-4 CPU cores minimum
- 4-8 GB RAM (monolith + caches)
- Auto-scaling: 2-10 instances based on load

**Storage**:
- MongoDB: 10-50 GB (stock metadata + news cache)
- InfluxDB: 50-100 GB (metrics history; retention 1 year)
- Redis: 2-5 GB (cache)

**Deployment Platform**: AWS / Azure / GCP
- Containerized (Docker) on Kubernetes or App Service
- CI/CD: GitHub Actions / GitLab CI
- Monitoring: CloudWatch / DataDog / Prometheus

---

## 5. Domain Events (Event Catalog)

Events enable future Phase 1-2 evolution to event-driven architecture.

### Event Schemas

**StockMetricsUpdated**
```yaml
Event Type: stock.metrics.updated
Triggered By: Yahoo Finance polling job
Consumers: Valuation context (cache invalidation), News context (Phase 1+)
Schema:
  ticker: Ticker
  timestamp: Timestamp
  metrics:
    pe_ratio: Number
    pb_ratio: Number
    price_to_cash_flow: Number
    eps: MoneyAmount
    debt: MoneyAmount
  source: "yahoo_finance"
```

**ValuationAssessmentChanged**
```yaml
Event Type: stock.valuation.changed
Triggered By: Valuation Service (after metrics update)
Consumers: News context, User alerts (Phase 1+)
Schema:
  ticker: Ticker
  old_score: ValuationScore
  new_score: ValuationScore
  reason: String
  timestamp: Timestamp
```

**NewsArticlePublished**
```yaml
Event Type: news.article.published
Triggered By: News fetcher job
Consumers: Stock context (freshness tracking), Analytics (Phase 2+)
Schema:
  ticker: Ticker
  headline: String
  source: String
  published_at: Timestamp
  sentiment: String (Phase 1+)
  article_id: String
```

---

## 6. Testing Strategy

### 6.1 Unit Tests (TDD)

**Targets**: Value objects, domain logic, validation

```python
# Example tests
test_pe_ratio_validates_positive_numbers()
test_ticker_rejects_lowercase()
test_valuation_strategy_computes_undervalued_correctly()
test_money_amount_immutability()
```

### 6.2 Integration Tests (ATDD)

**Targets**: Bounded contexts, repositories, external adapters

```python
test_stock_repository_finds_by_ticker()
test_metrics_repository_queries_influxdb()
test_yahoo_finance_adapter_handles_api_errors()
test_stock_query_service_returns_complete_response()
```

### 6.3 BDD Scenarios (Acceptance Tests)

```gherkin
Feature: Retail investor queries stock valuation

  Scenario: Query SBIN stock and get undervalued signal
    Given SBIN stock has P/E = 12, P/B = 0.8, P/CF = 6, Debt = low
    When I query GET /api/stocks/SBIN
    Then response includes valuation: "UNDERVALUED"
    And confidence >= 90
    And data_freshness.metrics_age_minutes < 5

  Scenario: Graceful degradation if Yahoo Finance is down
    Given Yahoo Finance API is unavailable
    When I query GET /api/stocks/TCS
    Then response returns cached metrics from 2 hours ago
    And includes warning: "data_age: 'stale'"
    And HTTP status = 200 (not 503)
```

---

## 7. Evolution Path to Phase 1-2

### Phase 1 Transition (Q3 2026)

**Architectural Changes**:
- Extract contexts to separate Python services (monorepo or separate repos)
- Replace synchronous calls with event-driven via RabbitMQ/Kafka
- Add saga pattern for distributed transactions
- Introduce user service (authentication, watchlists)

**New ADRs**:
- ADR-2-Phase1: Event-driven inter-service communication
- ADR-6: Saga pattern for multi-step workflows
- ADR-7: CQRS for read optimization (Phase 2 preview)

### Phase 2 Transition (Q4 2026)

**Architectural Changes**:
- Implement CQRS: separate write model (metrics ingestion) from read models (user queries)
- Event sourcing: events as source of truth; rebuild state from event log
- Distributed tracing, comprehensive observability

**New ADRs**:
- ADR-8: CQRS implementation details
- ADR-9: Event sourcing decision (trade-offs vs. snapshot-based approaches)

---

## 8. Monitoring & Observability

### Key Metrics
- **Query Latency**: P50, P95, P99 for `/api/stocks/{ticker}`
- **Cache Hit Ratio**: Redis and InfluxDB query cache effectiveness
- **Metrics Freshness**: Time delta between Yahoo Finance update and NSEApp reflection
- **Error Rate**: Failed queries, API timeouts, data inconsistencies

### Alerts
- Yahoo Finance API failures → fallback to cache
- InfluxDB latency > 100ms → investigate indexing
- Metrics not updated for > 10 minutes → investigate poller
- Memory usage > 80% → scale horizontally

---

## 9. Configuration Management

**Environment Variables** (Phase 0):
```
MONGODB_URI=mongodb+srv://...
INFLUXDB_URL=http://localhost:8086
INFLUXDB_ORG=nseapp
INFLUXDB_BUCKET=stock_metrics
REDIS_URL=redis://localhost:6379
YAHOO_FINANCE_API_KEY=...
CACHE_TTL_SECONDS=300
METRICS_POLLING_INTERVAL_MINUTES=2
```

**Configurable Parameters** (Code):
```python
VALUATION_THRESHOLDS = {
    "normal_stock": {
        "pe_ratio": 15,
        "pb_ratio": 1.0,
        "price_cf_ratio": 10.0
    },
    "banking_stock": {
        "pe_ratio": 15,
        "pb_ratio": 1.5,  # More lenient for banks
        "price_cf_ratio": 10.0
    }
}
```

---

## 10. References & Versioning

- **DDD Patterns**: Repository, Factory, Value Object, Aggregate Root, Bounded Context
- **Architectural Patterns**: Monolith, Synchronous API, Anti-Corruption Layer, Strategy
- **SOLID Principles**: Single responsibility (context-specific), Dependency inversion (interfaces)
- **Testing Pyramid**: Unit (base), Integration (middle), E2E (top)

**Constitution Version History**:
- `plan-v0.1.0` (May 3, 2026): Initial monolithic architecture for MVP
- `plan-v0.2.0` (May 30, 2026): Added Phase 1 ADRs, microservices architecture, User Management context
- `plan-v0.2.1` (June 20, 2026): Added ticker fallback strategy, cache TTL documentation

---

## 11. Implementation Status

### Phase 0 (MVP) - In Progress

| Component | Status | Notes |
|-----------|--------|-------|
| **Stock Context** | ✅ Complete | Domain model, repository, factory |
| **Valuation Context** | ✅ Complete | Domain model, repository, service |
| **News Context** | ✅ Complete | Domain model, repository, MongoDB + Fake implementations |
| **API Layer** | ✅ Complete | Routes, dependencies, health check |
| **Yahoo Finance ACL** | ✅ Complete | Ticker fallback, rate limiting, retry logic |
| **Redis Caching** | ✅ Complete | 60s TTL for metrics |
| **Unit Tests** | 🔄 In Progress | Stock context tests done |
| **BDD Scenarios** | ⏳ Pending | Need to write Gherkin scenarios |

### Recent Changes (v0.2.1)
- **Ticker Fallback**: For NSE/BSE stocks, tries multiple ticker formats (`.NS` → `.BO` → raw)
- **Rate Limiting**: 2-second minimum between Yahoo Finance requests
- **Cache TTL**: Reduced from 300s to 60s for fresher data
- **News Repository**: MongoDB-backed implementation with TTL index (30 days)

### Pending Tasks
1. ⏳ Write BDD scenarios for Epic-3 (News Context)
2. ⏳ Connect InfluxDB for metrics history (ADR-4) or revise ADR
3. ⏳ Complete unit tests for News Context
4. ⏳ Integration tests for MongoDB repositories

---

## 11. Phase 1 ADRs (Q3 2026)

### ADR-2-Phase1: Event-Driven Inter-Service Communication

**Decision**: Replace synchronous HTTP calls between services with event-driven communication via RabbitMQ/Kafka.

**Context**: Phase 0 monolith uses synchronous calls between bounded contexts. Phase 1 extracts contexts to microservices, requiring async communication.

**Decision**: Use RabbitMQ for simpler workflows, Kafka for high-throughput scenarios (metrics ingestion).

**Rationale**:
- Decouples services (one service down doesn't block others)
- Enables independent scaling of services
- Better fault tolerance (events can be replayed)
- Supports eventual consistency model

**Consequences**:
- Eventual consistency (not immediate)
- Added complexity (message broker, dead letter queues)
- Debugging harder (async, distributed)
- Need idempotent event handlers

**Implementation**:
- Exchange: `stock.events`, `valuation.events`, `news.events`, `user.events`
- Dead letter queue for failed messages
- Event schema versioning for backward compatibility

**Status**: PROPOSED (Story-P1.2)

---

### ADR-6: Saga Pattern for Distributed Workflows

**Decision**: Use saga pattern (choreography + orchestration) for multi-step distributed transactions.

**Context**: Phase 1 workflows span multiple services (e.g., stock query: lookup → metrics → valuation → news).

**Decision**: Use choreography sagas for simple flows, orchestration for complex multi-step workflows.

**Rationale**:
- No distributed 2-phase commit (too blocking)
- Compensating transactions for rollback
- Better observability of workflow state
- Natural fit for event-driven architecture

**Consequences**:
- More complex than simple request/response
- Need saga state persistence for recovery
- Compensating transactions must be defined
- Testing more complex

**Saga Examples**:
1. **StockQuerySaga**: Stock lookup → Metrics fetch → Valuation → News fetch → Response
2. **AlertEvaluationSaga**: Check alert → Evaluate condition → Send notification → Update alert state

**Status**: PROPOSED (Story-P1.3)

---

## 12. Phase 1 Microservices Architecture

### Service Boundaries

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              API Gateway                                     │
│                    (FastAPI - Unified REST API)                              │
└─────────────────────────────────────────────────────────────────────────────┘
         │                    │                    │                    │
         ▼                    ▼                    ▼                    ▼
┌─────────────┐    ┌─────────────────┐    ┌─────────────┐    ┌─────────────────┐
│   Stock     │    │    Valuation    │    │    News     │    │      User       │
│   Service   │    │     Service     │    │   Service   │    │     Service     │
│             │    │                 │    │             │    │                 │
│ - Stocks    │    │ - Metrics       │    │ - Articles  │    │ - Users         │
│ - Exchange  │    │ - Valuation     │    │ - Sources   │    │ - Watchlists    │
│ - Company   │    │ - Rules         │    │ - Sentiment │    │ - Alerts        │
└─────────────┘    └─────────────────┘    └─────────────┘    └─────────────────┘
         │                    │                    │                    │
         ▼                    ▼                    ▼                    ▼
    MongoDB              InfluxDB             MongoDB              MongoDB
    (stocks)             (metrics)            (news)               (users)

    ◄─────────────────── Message Broker (RabbitMQ/Kafka) ────────────────────►
```

### Inter-Service Communication

**Synchronous (Real-time)**:
- API Gateway → Service: REST/HTTP (timeout < 200ms)
- Used for: User queries, immediate responses

**Asynchronous (Event-Driven)**:
- Service → Service: Events via message broker
- Used for: Metrics updates, valuation changes, news publishing

**Event Flow**:
```
Yahoo Finance Poller
       │
       ▼
StockMetricsUpdated ─────► Valuation Service (cache invalidation)
       │                         │
       │                         ▼
       │                  ValuationAssessmentChanged
       │                         │
       ▼                         ▼
News Service ◄────────── Alert Service (check triggers)
```

---

## 13. User Management Context (Phase 1)

### 2.4 User Management Context

**Primary Patterns**:

1. **Authentication**: JWT-based session management
   - Access tokens (15 min TTL) + Refresh tokens (7 days)
   - Password hashing: bcrypt (never plaintext)
   - Session stored in Redis for fast validation

2. **Repository Pattern**: `UserRepository`, `WatchlistRepository`, `AlertRepository`
   - MongoDB collections: `users`, `watchlists`, `alerts`
   - Indexes: email (unique), user_id, (user_id, name)

3. **Observer Pattern**: Alert evaluation
   - Alert service subscribes to `ValuationAssessmentChanged` events
   - Evaluates conditions, triggers notifications

**Database Schema**:

```python
# Collection: users
{
  _id: ObjectId,
  user_id: UUID,
  email: "user@example.com",  # unique
  password_hash: "$2b$12$...",  # bcrypt
  preferred_currency: "INR",
  preferred_profile: "MODERATE",
  created_at: Timestamp,
  last_login: Timestamp
}

# Collection: watchlists
{
  _id: ObjectId,
  watchlist_id: UUID,
  user_id: UUID,
  name: "Tech Growth",
  tickers: ["AAPL", "GOOGL", "MSFT"],
  created_at: Timestamp,
  updated_at: Timestamp
}

# Collection: alerts
{
  _id: ObjectId,
  alert_id: UUID,
  user_id: UUID,
  ticker: "AAPL",
  condition: "P/E_ABOVE",
  threshold: 25.0,
  enabled: true,
  created_at: Timestamp,
  last_triggered: Timestamp
}
```

**Key Interfaces**:

```python
# Authentication
class AuthService:
    def register(self, email: str, password: str) -> User: ...
    def login(self, email: str, password: str) -> TokenPair: ...
    def refresh(self, refresh_token: str) -> TokenPair: ...
    def logout(self, access_token: str) -> None: ...

# Watchlist Management
class WatchlistService:
    def create(self, user_id: UUID, name: str) -> Watchlist: ...
    def add_ticker(self, watchlist_id: UUID, ticker: Ticker) -> Watchlist: ...
    def remove_ticker(self, watchlist_id: UUID, ticker: Ticker) -> Watchlist: ...
    def get_with_details(self, watchlist_id: UUID) -> WatchlistWithStockDetails: ...

# Alert Management
class AlertService:
    def create(self, user_id: UUID, ticker: Ticker, condition: AlertCondition, threshold: float) -> Alert: ...
    def evaluate_all(self) -> List[TriggeredAlert]: ...
    def send_notification(self, alert: TriggeredAlert) -> None: ...
```

---

## 14. Global Markets Support (Phase 1)

### Exchange Coverage

| Exchange | Region | Currency | Stock Format | Data Provider |
|----------|--------|----------|--------------|---------------|
| NSE | India | INR | 1-5 chars, uppercase | Yahoo Finance |
| BSE | India | INR | Numeric (1-6 digits) | Yahoo Finance |
| NYSE | USA | USD | 1-5 chars, uppercase | Yahoo Finance + Alpha Vantage |
| NASDAQ | USA | USD | 1-5 chars, uppercase | Yahoo Finance + Alpha Vantage |
| LSE | UK | GBP | 2-4 chars, uppercase | Alpha Vantage |
| TSE | Japan | JPY | 4 digits | Alpha Vantage |
| ASX | Australia | AUD | 3-4 chars, uppercase | Alpha Vantage |

### Multi-Currency Handling

```python
class CurrencyConverter:
    def __init__(self, rate_provider: ExchangeRateProvider):
        self.rates = rate_provider.get_rates()  # Refresh every 15 min
        self.cache = Redis()

    def convert(self, amount: MoneyAmount, to_currency: Currency) -> MoneyAmount:
        if amount.currency == to_currency:
            return amount
        rate = self._get_rate(amount.currency, to_currency)
        return MoneyAmount(amount.value * rate, to_currency)

    def _get_rate(self, from_curr: Currency, to_curr: Currency) -> float:
        cache_key = f"fx:{from_curr}:{to_curr}"
        if cached := self.cache.get(cache_key):
            return float(cached)
        rate = self.rates[from_curr] / self.rates[to_curr]
        self.cache.setex(cache_key, 900, rate)  # 15 min TTL
        return rate
```

---

## 15. Phase 1 Configuration

**Environment Variables**:
```bash
# Message Broker
RABBITMQ_URL=amqp://guest:guest@localhost:5672/
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# User Service
JWT_SECRET=your-secret-key
JWT_ACCESS_TTL=900  # 15 minutes
JWT_REFRESH_TTL=604800  # 7 days
BCRYPT_ROUNDS=12

# Alert Service
ALERT_EVALUATION_INTERVAL_MINUTES=5
ALERT_DEDUP_WINDOW_HOURS=24
SMTP_HOST=smtp.example.com
SMTP_PORT=587

# Exchange Rates
EXCHANGE_RATE_API_KEY=...
EXCHANGE_RATE_REFRESH_MINUTES=15
```

**Feature Flags**:
```python
FEATURES = {
    "user_auth": True,
    "watchlists": True,
    "alerts": True,
    "global_markets": False,  # Phase 1
    "multi_currency": False,  # Phase 1
    "event_driven": False,  # Phase 1
}
```
