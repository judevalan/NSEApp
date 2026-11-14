# NSEApp Work Breakdown (tasks.md)
## Epics, Stories, and Acceptance Criteria for Phase 0 MVP

**Constitution Version**: `tasks-v0.1.0`  
**Last Updated**: May 3, 2026  
**Scope**: Phase 0 (MVP) – Work items to deliver stock query + valuation + news platform

---

## 1. Roadmap Overview

**Phase 0 (MVP)** consists of **3 Epics** delivering core functionality:

1. **Epic-1**: Stock Information Context – Query stocks by ticker
2. **Epic-2**: Valuation Analysis Context – Compute and display valuation scores
3. **Epic-3**: News Context + Unified API – Fetch news and deliver integrated response

**Timeline**: 8-12 weeks (MVP launch)  
**Team Size**: 2-3 backend engineers + 1 frontend engineer  
**Definition of Done**: All acceptance criteria passing, BDD scenarios green, monitored in production

---

## Epic-1: Stock Information Context

**Goal**: Enable retail investors to query any NSE/global stock ticker and retrieve company metadata.

**Scope**: Implements `spec.md:3.1` (Stock Aggregate) + `plan.md:2.1` (Stock Information Context)

### Story-1.1: Implement Stock Domain Model

**Description**: Create immutable domain entities and value objects for Stock aggregate.

**Acceptance Criteria**:
- [ ] `Ticker` value object created; validates uppercase alphanumeric, 1-5 chars
- [ ] `Exchange` enum created (NSE, BSE, NYSE, NASDAQ, etc.)
- [ ] `Stock` aggregate root created with: ticker, company_name, sector, market_cap, exchange, last_update
- [ ] `StockId` value object: combines ticker + exchange (immutable)
- [ ] All value objects are immutable; construction includes validation
- [ ] Unit tests pass (TDD): ticker validation, stock invariants

**Linked to**: `spec.md:3.1` (Stock Aggregate)

**Effort**: 3-5 days

---

### Story-1.2: Implement Stock Repository Pattern

**Description**: Create repository abstraction for stock data access; support MongoDB.

**Acceptance Criteria**:
- [ ] `StockRepository` interface defined: find_by_ticker(), find_all(), exists()
- [ ] MongoDB implementation created; connects to `stocks` collection
- [ ] Database schema: stocks collection with indexes on ticker, exchange
- [ ] In-memory fake repository for unit tests
- [ ] Integration tests pass: create, read, list operations

**Linked to**: `plan.md:2.1` (Repository Pattern)

**Effort**: 3-4 days

---

### Story-1.3: Seed Stock Database with NSE/Global Tickers

**Description**: Populate initial stock database with NSE stocks + major global stocks.

**Acceptance Criteria**:
- [ ] NSE stock list (all ~2K stocks) seeded from public data source
- [ ] Top 100 US stocks (FAANG, etc.) included for global phase preview
- [ ] MongoDB `stocks` collection contains: ticker, exchange, company_name, sector, market_cap
- [ ] Stock data validated (no duplicates, all required fields)
- [ ] Database size: ~10 MB for metadata

**Linked to**: `spec.md:8` (MVP Scope), `plan.md:4.1` (Data volume)

**Effort**: 2-3 days (mostly data import + validation)

---

### Story-1.4: Implement StockFactory with Validation

**Description**: Create factory for constructing Stock aggregates with business rule enforcement.

**Acceptance Criteria**:
- [ ] `StockFactory.create()` validates ticker exists in database
- [ ] Rejects invalid ticker format (lowercase, special chars)
- [ ] Rejects non-existent exchanges
- [ ] Factory used in all stock creation paths (repository, API handlers)
- [ ] Unit tests: valid creation, rejection cases

**Linked to**: `plan.md:2.1` (Factory Pattern)

**Effort**: 2 days

---

## Epic-2: Valuation Analysis Context

**Goal**: Compute and display valuation assessments based on financial metrics.

**Scope**: Implements `spec.md:3.2, 3.3` (FinancialMetrics, ValuationAssessment) + `plan.md:2.2` (Valuation Context)

### Story-2.1: Implement Financial Metrics Value Objects

**Description**: Create immutable domain value objects for all financial metrics.

**Acceptance Criteria**:
- [ ] `PERatio` value object: positive numeric, validates < 500 (outlier check)
- [ ] `PBRatio` value object: positive numeric, validates < 100
- [ ] `PriceToCashFlow` value object: positive numeric, validates < 100
- [ ] `MoneyAmount` value object: numeric with currency; immutable
- [ ] `MetricTimestamp` value object: recent timestamp validation (not > 1 hour old)
- [ ] All support equality checks, string representation
- [ ] Unit tests pass: creation, validation, immutability

**Linked to**: `spec.md:3.2` (Financial Metrics Value Objects)

**Effort**: 3-4 days

---

### Story-2.2: Set Up Time-Series Database (InfluxDB)

**Description**: Configure and test InfluxDB for metric storage; design schema.

**Acceptance Criteria**:
- [ ] InfluxDB instance running (Docker or managed service)
- [ ] Measurement `stock_metrics` created with tags: ticker, exchange, sector
- [ ] Fields defined: pe_ratio, pb_ratio, price_to_cash_flow, eps, debt, market_cap (all numeric)
- [ ] Retention policy: 1 year (Phase 2 can adjust)
- [ ] Test writes and reads working
- [ ] Integration test: write mock metric, read back within 1s

**Linked to**: `plan.md:1` (ADR-4: Time-Series Database)

**Effort**: 2 days

---

### Story-2.3: Implement Metrics Repository + Yahoo Finance ACL

**Description**: Abstract metrics data access; wrap Yahoo Finance API.

**Acceptance Criteria**:
- [ ] `MetricsRepository` interface: get_latest(ticker), get_timeseries(ticker, start, end)
- [ ] `YahooFinanceAdapter` created: fetches real metrics from Yahoo Finance API
- [ ] Error handling: API failures fall back to last-known metrics
- [ ] Retry logic: exponential backoff for rate limiting
- [ ] Rate limiting honored: max 1000 calls/day (Yahoo Finance free tier)
- [ ] In-memory fake repository for tests
- [ ] Integration tests: real API calls (marked as @slow, skipped in CI)

**Linked to**: `plan.md:2.2` (Anti-Corruption Layer)

**Effort**: 4-5 days

---

### Story-2.4: Implement Valuation Strategy Pattern

**Description**: Create pluggable valuation assessment logic; support different stock types.

**Acceptance Criteria**:
- [ ] `ValuationStrategy` interface: assess(metrics) -> ValuationAssessment
- [ ] `NormalValuationStrategy` implementation (MVP):
  - P/E < 15 AND P/B < 1 AND P/CF < 10 AND debt low → UNDERVALUED
  - Partial alignment → FAIRLY_VALUED
  - Multiple failures → OVERVALUED
- [ ] `BankingStockValuationStrategy` prepared (Phase 1): P/B < 1.5 instead of 1.0
- [ ] Each assessment includes confidence score (0-100) based on metric alignment
- [ ] Unit tests: all strategy paths, confidence calculations
- [ ] Test data fixtures: undervalued, fairly valued, overvalued mock metrics

**Linked to**: `plan.md:2.2` (Strategy Pattern), `spec.md:3.3` (Valuation Thresholds)

**Effort**: 3-4 days

---

### Story-2.5: Implement Valuation Assessment Aggregate + Service

**Description**: Create domain logic to produce and store valuation assessments.

**Acceptance Criteria**:
- [ ] `ValuationAssessment` aggregate root: score, reason, confidence
- [ ] `ValuationService.assess_stock(ticker)` orchestrates:
  1. Fetch latest metrics from MetricsRepository
  2. Apply ValuationStrategy
  3. Generate ScoringReason (human-readable explanation)
  4. Return ValuationAssessment
- [ ] Scoring reason format: "P/E 12 (< 15) + P/B 0.8 (< 1) + P/CF 6 (< 10) = UNDERVALUED"
- [ ] Unit tests: all strategy paths, confidence calculations
- [ ] Integration tests: MetricsRepository mocked; strategy applied correctly

**Linked to**: `spec.md:3.3` (ValuationAssessment)

**Effort**: 3 days

---

### Story-2.6: Implement Redis Caching Layer for Metrics

**Description**: Cache recent metric queries to meet < 500ms latency requirement.

**Acceptance Criteria**:
- [ ] Redis cache initialized; connects to production Redis instance
- [ ] Cache key format: `stock_metrics:{ticker}:latest`
- [ ] TTL: 300 seconds (5 minutes, matches polling frequency)
- [ ] MetricsRepository checks Redis before InfluxDB
- [ ] Cache miss falls back to InfluxDB (no error)
- [ ] Manual cache flush available (for data corrections)
- [ ] Monitoring: cache hit/miss ratio logged
- [ ] Integration tests: cache behavior verified; TTL honored

**Linked to**: `plan.md:1` (ADR-5: Caching Strategy)

**Effort**: 2-3 days

---

## Epic-3: News Context + Unified API

**Goal**: Deliver a single unified API endpoint returning stock + metrics + valuation + news.

**Scope**: Implements `spec.md:3.4` (News Aggregate) + `plan.md:2.3` (News Context) + `plan.md:3.1` (Application Service)

### Story-3.1: Implement News Domain Model + Repository

**Description**: Create news aggregates and data access layer.

**Acceptance Criteria**:
- [ ] `NewsArticle` aggregate root created: ticker, headline, summary, source, published_at, fetched_at, sentiment (null for MVP)
- [ ] `NewsRepository` interface: find_by_ticker(ticker, limit, days)
- [ ] MongoDB `news_articles` collection with indexes: ticker, fetched_at, url_hash
- [ ] Deduplication logic: articles detected via URL hash; duplicates rejected
- [ ] Article retention: keep last 30 days (Phase 1+: configurable)
- [ ] In-memory fake repository for tests
- [ ] Unit & integration tests: creation, retrieval, deduplication

**Linked to**: `spec.md:3.4` (News Aggregate)

**Effort**: 2-3 days

---

### Story-3.2: Implement Yahoo Finance News Adapter (ACL)

**Description**: Fetch news from Yahoo Finance API; handle errors gracefully.

**Acceptance Criteria**:
- [ ] `YahooNewsAdapter` created; wraps Yahoo Finance news endpoint
- [ ] Fetches last 7 days of news for a given ticker
- [ ] Translates Yahoo format → domain `NewsArticle`
- [ ] Rate limiting: respects Yahoo Finance API quotas
- [ ] Error handling: API failures logged; graceful empty response
- [ ] Pagination handled: requests all available articles
- [ ] Retry logic: exponential backoff for transient failures
- [ ] Unit tests: mock adapter responses; error cases

**Linked to**: `plan.md:2.3` (Anti-Corruption Layer)

**Effort**: 3 days

---

### Story-3.3: Implement News Fetcher Background Job

**Description**: Periodically fetch fresh news articles for all stocks; update MongoDB.

**Acceptance Criteria**:
- [ ] Background job scheduler set up (APScheduler or Celery)
- [ ] Job runs every 30 minutes: iterate all tracked stocks → fetch latest news
- [ ] YahooNewsAdapter called for each stock
- [ ] Articles saved to MongoDB (duplicates skipped)
- [ ] Job logs: articles fetched, duplicates skipped, failures per stock
- [ ] Graceful handling: job continues if one stock fails
- [ ] Monitoring: job execution time, error rate
- [ ] Initial run: populate news for all stocks

**Linked to**: `plan.md:4.2` (Metrics Ingestion Pattern)

**Effort**: 3-4 days

---

### Story-3.4: Implement Stock Query Application Service

**Description**: Orchestrate all contexts; deliver unified API response.

**Acceptance Criteria**:
- [ ] `StockQueryService.get_stock(ticker)` method created
- [ ] Calls StockInformation context: find_by_ticker()
- [ ] Calls Valuation context: assess_stock()
- [ ] Calls News context: get_recent_news(limit=5, days=7)
- [ ] Composes response with all data
- [ ] Includes data_freshness metadata: metrics_age_minutes, news_age_minutes
- [ ] Handles errors gracefully: missing stock → 404, API failures → partial response with warning
- [ ] Unit tests: all paths; error scenarios

**Linked to**: `plan.md:3.1` (Application Service)

**Effort**: 2-3 days

---

### Story-3.5: Implement REST API Endpoint

**Description**: Create FastAPI endpoint delivering unified stock response.

**Acceptance Criteria**:
- [ ] FastAPI route: `GET /api/stocks/{ticker}`
- [ ] Query parameters (optional): `?include=metrics,news,valuation` (default: all)
- [ ] Response schema (JSON):
  ```json
  {
    "stock": { "ticker", "company_name", "sector", "market_cap", "exchange" },
    "metrics": { "pe_ratio", "pb_ratio", "price_cf", "eps", "debt", "timestamp" },
    "valuation": { "score": "UNDERVALUED", "reason", "confidence" },
    "news": [ { "headline", "summary", "source", "published_at" } ],
    "data_freshness": { "metrics_age_minutes": 2, "news_age_minutes": 15 }
  }
  ```
- [ ] Error responses: 404 (unknown ticker), 503 (service degraded with stale data)
- [ ] Integration tests: valid ticker, invalid ticker, network failures

**Linked to**: `plan.md:3.1` (API Design), `spec.md:7` (Non-Functional Requirements)

**Effort**: 2-3 days

---

### Story-3.6: Implement Metrics Polling Job (Yahoo Finance)

**Description**: Periodically refresh financial metrics from Yahoo Finance.

**Acceptance Criteria**:
- [ ] Background job scheduler: runs every 2 minutes (configurable)
- [ ] Iterates all tracked stocks
- [ ] Calls YahooFinanceAdapter.fetch_metrics(ticker)
- [ ] Writes metrics to InfluxDB
- [ ] Invalidates Redis cache for updated ticker
- [ ] Job logs: stocks updated, failures, API rate limit status
- [ ] Error handling: failures logged; job continues for other stocks
- [ ] Monitoring: metrics written/sec, InfluxDB write latency
- [ ] Initial run: backfill 1 week of metric history

**Linked to**: `plan.md:4.2` (Metrics Ingestion)

**Effort**: 3-4 days

---

### Story-3.7: Implement Health Check + Degradation Handling

**Description**: Support graceful degradation when external APIs fail.

**Acceptance Criteria**:
- [x] Health check endpoint: `GET /health`
  - Returns status of MongoDB, InfluxDB, Redis, Yahoo Finance API
  - Green (200): all dependencies up
  - Yellow (503): one dependency down; serving from cache
  - Red (503): multiple dependencies down; API unavailable
- [x] Query behavior if Yahoo Finance down:
  - Return cached metrics with `data_age: "stale"` + warning message
  - HTTP 200 (not 503) to allow queries to proceed
- [x] Query behavior if MongoDB down: return 503 (no cached stock metadata)
- [x] Query behavior if InfluxDB down: return cached metrics (fallback to last-known)
- [x] Monitoring: alerts on dependency failures

**Linked to**: `spec.md:8` (Consistency & Data Freshness)

**Effort**: 2-3 days

**Status**: ✅ COMPLETE (May 30, 2026)

---

## 2. Cross-Cutting Concerns

### Story-X.1: Implement Structured Logging

**Description**: Set up centralized logging for debugging and monitoring.

**Acceptance Criteria**:
- [ ] Logger configured: JSON format with request ID, context
- [ ] Log levels: DEBUG, INFO, WARNING, ERROR
- [ ] Logged events: API requests/responses, database operations, external API calls, errors
- [ ] Sensitive data masked (API keys, passwords)
- [ ] Integration: logs sent to CloudWatch/DataDog/ELK (Phase 1+)

**Effort**: 1 day

---

### Story-X.2: Set Up Project Structure + Dependencies

**Description**: Initialize Python project with required libraries and structure.

**Acceptance Criteria**:
- [ ] FastAPI, Pydantic, SQLAlchemy/PyMongo installed
- [ ] InfluxDB client, Redis client, requests libraries
- [ ] APScheduler for background jobs
- [ ] Pytest, pytest-mock for testing
- [ ] Linting: Black, Flake8, mypy for type safety
- [ ] requirements.txt / poetry.lock maintained
- [ ] Project structure:
  ```
  nseapp/
  ├── app/
  │   ├── api/
  │   ├── contexts/
  │   │   ├── stock_info/
  │   │   ├── valuation_analysis/
  │   │   └── news/
  │   ├── shared/
  │   └── main.py
  ├── tests/
  ├── README.md
  └── requirements.txt
  ```

**Effort**: 1-2 days

---

### Story-X.3: Set Up CI/CD Pipeline

**Description**: Automate testing, linting, and deployment.

**Acceptance Criteria**:
- [ ] GitHub Actions / GitLab CI configured
- [ ] On push: run lint (Black, Flake8, mypy), unit tests, integration tests
- [ ] On PR merge: deploy to staging environment
- [ ] On release tag: deploy to production
- [ ] Secrets management: API keys injected via environment variables

**Effort**: 2 days

---

### Story-X.4: Write Integration Test Suite (Full End-to-End)

**Description**: Create comprehensive tests validating entire flow.

**Acceptance Criteria**:
- [ ] Test database: local MongoDB, InfluxDB (Docker Compose)
- [ ] E2E test flow:
  1. Create test stock in MongoDB
  2. Write test metrics to InfluxDB
  3. Call GET /api/stocks/{ticker}
  4. Verify response includes stock, metrics, valuation, news
- [ ] Error path tests:
  - Unknown ticker → 404
  - Stale metrics → warning in response
  - Yahoo Finance down → cached data served
- [ ] Performance test: < 500ms latency for typical query

**Effort**: 3-4 days

---

## 3. Acceptance Criteria Across All Epics

### MVP Definition of Done
- [ ] All story acceptance criteria met
- [ ] Unit test coverage > 80% for domain logic
- [ ] Integration tests passing; end-to-end flow validated
- [ ] Code reviewed; Linting (Black, Flake8, mypy) passing
- [ ] API documentation (Swagger/OpenAPI) generated and accurate
- [ ] Performance tested: < 500ms query latency for 95th percentile
- [ ] Graceful degradation verified (Yahoo Finance down, cache tested)
- [ ] Monitoring dashboards created (query latency, cache hit rate, error rate)
- [ ] Production deployment validated; health checks green
- [ ] Changelog entries for all features

---

## 4. Phased Rollout Schedule

**Week 1-2**: Epic-1 + Story-X.1, X.2 (foundational)  
**Week 3-4**: Epic-2 + Story-3.6 (metrics pipeline)  
**Week 5-6**: Epic-3 (news + API)  
**Week 7-8**: Story-3.7 (degradation), Story-X.3, X.4 (CI/CD, testing)  
**Week 9-12**: Refinement, performance tuning, production hardening  

---

## 5. Dependencies & Assumptions

### Story Dependencies
- Story-1.2 depends on Story-1.1 (Stock domain model)
- Story-1.3 depends on Story-1.2 (Stock repository)
- Story-2.3 depends on Story-2.2 (InfluxDB set up)
- Story-3.5 depends on all Epic-1, Epic-2 stories
- Story-X.3 (CI/CD) depends on Story-X.2 (project structure)

### External Dependencies
- Yahoo Finance API availability (free tier: 1000 calls/day)
- Cloud infrastructure (AWS/Azure/GCP) for MongoDB, InfluxDB, Redis
- GitHub/GitLab for version control and CI/CD

---

## 6. Future Phase Stories (Not Phase 0)

### Phase 1 Epics (Q3 2026)

**Phase 1 Goal**: Transition from monolithic MVP to event-driven microservices with user features.

**Phase 1 Dependencies**:
- Epic-4 (User Auth) is foundational - enables personalization
- Epic-5 (Event-Driven) is architectural - enables scalability
- Epic-6 (Global Markets) is feature expansion - enables growth

---

## Epic-4: User Authentication & Watchlists

**Goal**: Enable users to create accounts, manage watchlists, and receive valuation alerts.

**Scope**: User management, authentication, personalization

### Story-4.1: Implement User Aggregate + Auth Service

**Description**: Create user domain model and authentication infrastructure.

**Acceptance Criteria**:
- [ ] `User` aggregate root created: user_id, email, password_hash, created_at, last_login
- [ ] `UserRepository` interface: find_by_email(), find_by_id(), save()
- [ ] MongoDB `users` collection with unique index on email
- [ ] Password hashing using bcrypt (never store plaintext)
- [ ] JWT token generation for session management
- [ ] Token refresh mechanism (access + refresh tokens)
- [ ] Login/logout endpoints: `POST /api/auth/login`, `POST /api/auth/logout`
- [ ] Registration endpoint: `POST /api/auth/register`
- [ ] Unit tests: password hashing, token generation, validation

**Linked to**: `CHANGELOG.md` (ADR-2-Phase1 planning)

**Effort**: 4-5 days

---

### Story-4.2: Implement Watchlist Management (CRUD)

**Description**: Allow authenticated users to manage stock watchlists.

**Acceptance Criteria**:
- [ ] `Watchlist` aggregate root: watchlist_id, user_id, name, tickers[], created_at
- [ ] `WatchlistRepository` interface: find_by_user(), find_by_id(), save(), delete()
- [ ] MongoDB `watchlists` collection with indexes: user_id, (user_id, name)
- [ ] REST endpoints:
  - `GET /api/watchlists` - list user's watchlists
  - `POST /api/watchlists` - create watchlist
  - `GET /api/watchlists/{id}` - get watchlist with stock details
  - `PUT /api/watchlists/{id}` - update watchlist name
  - `DELETE /api/watchlists/{id}` - delete watchlist
  - `POST /api/watchlists/{id}/tickers` - add ticker to watchlist
  - `DELETE /api/watchlists/{id}/tickers/{ticker}` - remove ticker
- [ ] Validation: max 10 watchlists per user, max 50 tickers per watchlist
- [ ] Auth required: all endpoints require valid JWT
- [ ] Unit tests: CRUD operations, validation, auth enforcement

**Linked to**: `spec.md` (User aggregate - planned)

**Effort**: 3-4 days

---

### Story-4.3: Implement Valuation Alerts

**Description**: Notify users when stocks in their watchlist meet valuation thresholds.

**Acceptance Criteria**:
- [ ] `Alert` aggregate root: alert_id, user_id, ticker, condition, threshold, enabled, created_at
- [ ] Alert conditions: `UNDERVALUED`, `OVERVALUED`, `P/E_ABOVE`, `P/E_BELOW`, `P/B_ABOVE`, `P/B_BELOW`
- [ ] `AlertRepository` interface: find_by_user(), find_active_by_ticker(), save(), delete()
- [ ] MongoDB `alerts` collection with indexes: user_id, ticker
- [ ] REST endpoints:
  - `GET /api/alerts` - list user's alerts
  - `POST /api/alerts` - create alert
  - `PUT /api/alerts/{id}` - update alert threshold/enabled
  - `DELETE /api/alerts/{id}` - delete alert
- [ ] Alert evaluation job: runs every 5 minutes
  - Checks all enabled alerts against latest metrics
  - Triggers notification if condition met
- [ ] Notification channels (Phase 1): Email (SMTP), Webhook (Phase 2: Push, SMS)
- [ ] Alert deduplication: don't re-notify within 24 hours for same condition
- [ ] Unit tests: alert creation, condition evaluation, deduplication

**Linked to**: `plan.md` (ADR-6: Saga pattern preview)

**Effort**: 4-5 days

---

## Epic-5: Event-Driven Architecture

**Goal**: Replace synchronous inter-context calls with event-driven communication for scalability.

**Scope**: Message broker integration, event publishing, saga pattern

### Story-5.1: RabbitMQ/Kafka Message Broker Setup

**Description**: Set up message broker infrastructure for event-driven communication.

**Acceptance Criteria**:
- [ ] Message broker selected: RabbitMQ (simpler) or Kafka (scalable) - ADR decision required
- [ ] Broker deployed: Docker container for dev, managed service for prod
- [ ] Exchange/Topic configuration:
  - `stock.events` - stock-related events
  - `valuation.events` - valuation changes
  - `news.events` - news article events
  - `user.events` - user action events
- [ ] Dead letter queue configured for failed message handling
- [ ] Message schema defined (JSON with schema validation)
- [ ] Publisher library: `EventPublisher` class for publishing events
- [ ] Consumer library: `EventConsumer` base class for subscribing
- [ ] Health check: broker connectivity monitoring
- [ ] Integration tests: publish/consume cycle verified

**Linked to**: `CHANGELOG.md` (ADR-2-Phase1, RabbitMQ/Kafka integration)

**Effort**: 3-4 days

---

### Story-5.2: Refactor Synchronous Calls to Event-Driven

**Description**: Replace direct API calls between contexts with event publishing.

**Acceptance Criteria**:
- [ ] `StockMetricsUpdated` event published when Yahoo Finance polling completes
  - Consumers: Valuation context (cache invalidation), News context (relevance scoring)
- [ ] `ValuationAssessmentChanged` event published when valuation changes
  - Consumers: Alert service (check if user alerts triggered)
- [ ] `NewsArticlePublished` event published when news fetched
  - Consumers: Analytics, Stock context (freshness tracking)
- [ ] `UserWatchlistUpdated` event published on watchlist changes
  - Consumers: Alert service (update alert ticker list)
- [ ] Synchronous calls removed from StockQueryService
- [ ] Event handlers replace direct dependencies
- [ ] Idempotency: handlers handle duplicate events gracefully
- [ ] Event ordering: events processed in approximate order
- [ ] Unit tests: event publishing, event handling

**Linked to**: `plan.md` (ADR-2-Phase1: Event-driven inter-context communication)

**Effort**: 5-6 days

---

### Story-5.3: Implement Saga Pattern for Multi-Context Operations

**Description**: Coordinate distributed transactions across contexts using sagas.

**Acceptance Criteria**:
- [ ] Saga orchestrator created: `StockQuerySaga`
  - Coordinates: Stock lookup → Metrics fetch → Valuation → News fetch → Response
- [ ] Saga state machine: PENDING → STOCK_LOOKUP → METRICS_FETCH → VALUATION → NEWS_FETCH → COMPLETED
- [ ] Compensation actions defined:
  - If metrics fetch fails: return partial response with cached metrics
  - If news fetch fails: return response without news (not blocking)
- [ ] Saga persistence: MongoDB `sagas` collection for recovery
- [ ] Timeout handling: saga times out after 30 seconds
- [ ] Retry logic: failed steps retry 3 times with exponential backoff
- [ ] Monitoring: saga execution time, step failures, timeouts
- [ ] Unit tests: saga flow, compensation actions, timeout handling

**Linked to**: `plan.md` (ADR-6: Saga pattern for multi-step workflows)

**Effort**: 4-5 days

---

## Epic-6: Global Markets Expansion

**Goal**: Expand beyond NSE to support NYSE, NASDAQ, BSE, and other global exchanges.

**Scope**: Multi-exchange support, currency handling, global data providers

### Story-6.1: Add NYSE, NASDAQ, BSE Stocks to Database

**Description**: Expand stock database with global exchange listings.

**Acceptance Criteria**:
- [ ] `Exchange` enum expanded: NSE, BSE, NYSE, NASDAQ, LSE, TSE, ASX
- [ ] Stock database seeding:
  - NYSE: Top 500 stocks by market cap
  - NASDAQ: Top 500 stocks by market cap
  - BSE: Top 200 stocks by market cap
  - LSE, TSE, ASX: Top 50 each (preview)
- [ ] MongoDB `stocks` collection updated: ~2,400 new stocks
- [ ] Exchange-specific validation rules:
  - NSE: 1-5 chars, uppercase
  - NYSE/NASDAQ: 1-5 chars, uppercase
  - BSE: Numeric (1-6 digits)
  - LSE: 2-4 chars, uppercase
- [ ] Stock data includes: ticker, exchange, company_name, sector, market_cap, currency
- [ ] Database indexes optimized for exchange queries
- [ ] Integration tests: query stocks from multiple exchanges

**Linked to**: `spec.md` (Add User and Watchlist aggregates)

**Effort**: 3-4 days

---

### Story-6.2: Implement Multi-Currency Support

**Description**: Handle multiple currencies with real-time conversion.

**Acceptance Criteria**:
- [ ] `Currency` enum: INR, USD, EUR, GBP, JPY, AUD, CAD
- [ ] `MoneyAmount` value object updated: amount, currency
- [ ] Exchange rate provider: free API (exchangerate-api.com) or Phase 2: paid provider
- [ ] `CurrencyConverter` service: convert(amount, from_currency, to_currency)
- [ ] Cache exchange rates: refresh every 15 minutes
- [ ] Market cap normalization:
  - API returns market cap in stock's native currency
  - Response includes both native and user's preferred currency
- [ ] User preference: `preferred_currency` field on User aggregate
- [ ] REST endpoints:
  - `GET /api/exchange-rates` - current rates
  - `PUT /api/users/me/currency` - set preferred currency
- [ ] Unit tests: currency conversion, rate caching

**Linked to**: `plan.md` (ADR-2-Phase1: Event-driven consistency model)

**Effort**: 3-4 days

---

### Story-6.3: Extend Metrics Fetching to Global Data Providers

**Description**: Fetch metrics from multiple data sources for global stocks.

**Acceptance Criteria**:
- [ ] Data provider abstraction: `MetricsProvider` interface
  - Implementations: YahooFinanceProvider (existing), AlphaVantageProvider, PolygonProvider
- [ ] Provider selection by exchange:
  - NSE/BSE: Yahoo Finance
  - NYSE/NASDAQ: Yahoo Finance + Alpha Vantage (backup)
  - LSE/TSE/ASX: Alpha Vantage
- [ ] `MetricsProviderRegistry`: maps exchange → provider
- [ ] Fallback logic: if primary provider fails, try backup
- [ ] Rate limiting per provider (respect API quotas)
- [ ] Metrics normalization: all providers → domain FinancialMetrics
- [ ] Provider health monitoring: track success rate per provider
- [ ] Unit tests: provider selection, fallback logic, normalization

**Linked to**: `plan.md` (Microservices architecture)

**Effort**: 4-5 days

---

## Epic-7: CQRS Implementation (Phase 2)

**Goal**: Separate read and write models for optimized query performance.

**Scope**: Read model projections, query optimization

### Story-7.1: Separate Write Model from Read Model

**Description**: Implement CQRS pattern with distinct write and read paths.

**Acceptance Criteria**:
- [ ] Write model: metrics ingestion via event consumers (existing)
- [ ] Read model: materialized views in MongoDB
- [ ] Read projections:
  - `stock_summary_view`: latest metrics + valuation per ticker
  - `user_watchlist_view`: denormalized watchlist with stock details
  - `alert_candidates_view`: stocks matching alert conditions
- [ ] Projection handlers: consume events → update read models
- [ ] Read model databases: MongoDB (document) + Redis (cache)
- [ ] Query endpoints optimized for read model
- [ ] Write path unchanged (events → InfluxDB)
- [ ] Integration tests: write → event → projection → read

**Linked to**: `plan.md` (ADR-8: CQRS implementation)

**Effort**: 5-6 days

---

### Story-7.2: Investor-Profile-Specific Read Models

**Description**: Create specialized read models for different investor types.

**Acceptance Criteria**:
- [ ] Investor profiles: `CONSERVATIVE`, `MODERATE`, `AGGRESSIVE`
- [ ] Profile-specific valuation thresholds:
  - Conservative: stricter P/E (< 12), lower debt tolerance
  - Moderate: standard thresholds
  - Aggressive: lenient thresholds, include growth metrics
- [ ] Read model per profile: `valuation_view_{profile}`
- [ ] User profile selection: `preferred_profile` on User aggregate
- [ ] API response includes profile-specific valuation
- [ ] Unit tests: profile threshold differences

**Linked to**: `plan.md` (ADR-8: CQRS for read optimization)

**Effort**: 3-4 days

---

### Story-7.3: Query Optimization for Different User Types

**Description**: Optimize query paths based on user behavior patterns.

**Acceptance Criteria**:
- [ ] Query patterns identified:
  - Single stock lookup (most common)
  - Watchlist view (2+ stocks)
  - Sector comparison (rare)
- [ ] Index optimization: compound indexes for common queries
- [ ] Response caching: user-specific responses cached in Redis
- [ ] Cache key: `user_query:{user_id}:{ticker}:{profile}`
- [ ] Cache invalidation: on metrics update, alert triggered
- [ ] Performance testing: P50 < 50ms, P95 < 200ms for cached queries
- [ ] Monitoring: cache hit rate, query latency by type

**Linked to**: `plan.md` (ADR-8: Query optimization)

**Effort**: 2-3 days

---

## Phase 1 Cross-Cutting Stories

### Story-P1.1: Microservices Architecture Extraction

**Description**: Extract bounded contexts into separate deployable services.

**Acceptance Criteria**:
- [ ] Service boundaries defined:
  - `stock-service`: Stock Information context
  - `valuation-service`: Valuation Analysis context
  - `news-service`: News context
  - `user-service`: User, Watchlist, Alerts (Epic-4)
  - `api-gateway`: Unified API, routing
- [ ] Each service: own repo or monorepo package, own Dockerfile
- [ ] Shared library: domain models, events (published as package)
- [ ] Inter-service communication: via message broker (Epic-5)
- [ ] Database per service (existing pattern preserved)
- [ ] API gateway: routes requests, aggregates responses
- [ ] Kubernetes manifests: deployment, service, ingress
- [ ] Integration tests: service-to-service communication

**Linked to**: `plan.md` (Microservices architecture)

**Effort**: 6-8 days

---

### Story-P1.2: ADR-2-Phase1 Implementation

**Description**: Document and implement event-driven inter-service communication.

**Acceptance Criteria**:
- [ ] ADR-2-Phase1 written: event-driven vs synchronous trade-offs
- [ ] Decision: use events for async operations, sync for real-time queries
- [ ] Event schema registry: Avro/Protobuf schemas for all events
- [ ] Event versioning strategy: backward compatibility
- [ ] Implementation: all cross-context calls become events
- [ ] Documentation: updated plan.md with Phase 1 architecture

**Linked to**: `CHANGELOG.md` (ADR-2-Phase1)

**Effort**: 2 days

---

### Story-P1.3: ADR-6 Implementation - Saga Pattern

**Description**: Document and implement saga pattern for distributed workflows.

**Acceptance Criteria**:
- [ ] ADR-6 written: saga vs 2-phase commit trade-offs
- [ ] Decision: use choreography sagas for simple flows, orchestration for complex
- [ ] Saga library: reusable saga framework
- [ ] Compensating transactions defined for all sagas
- [ ] Saga monitoring: execution time, failure rate
- [ ] Documentation: saga patterns in plan.md

**Linked to**: `CHANGELOG.md` (ADR-6)

**Effort**: 2 days

---

## Phase 1 Timeline

**Week 1-2**: Epic-4 (User Auth) - Stories 4.1, 4.2  
**Week 3-4**: Epic-4 (Alerts) - Story 4.3, Story-P1.2 (ADR-2-Phase1)  
**Week 5-6**: Epic-5 (Message Broker) - Story 5.1  
**Week 7-8**: Epic-5 (Event-Driven Refactor) - Stories 5.2, 5.3, Story-P1.3 (ADR-6)  
**Week 9-10**: Epic-6 (Global Markets) - Stories 6.1, 6.2  
**Week 11-12**: Epic-6 (Data Providers) - Story 6.3, Story-P1.1 (Microservices)  
**Week 13-14**: Integration, Testing, Documentation  
**Week 15-16**: Performance tuning, Production hardening  

**Total Phase 1 Duration**: ~16 weeks (4 months)

---

## Phase 2 Epics (Q4 2026)

**Epic-7**: CQRS Implementation (Stories 7.1-7.3)  
**Epic-8**: Event Sourcing (ADR-9)  
**Epic-9**: AI-Learned Valuation Thresholds

---

## 7. References & Versioning

- **Linked to**: `spec.md` (domain model, aggregates, BRs)
- **Linked to**: `plan.md` (architectural patterns, design decisions)
- **Linked to**: `tests.md` (acceptance criteria as BDD scenarios)

**Constitution Version History**:
- `tasks-v0.1.0` (May 3, 2026): Initial MVP work breakdown
- `tasks-v0.2.0` (May 30, 2026): Phase 1 detailed planning added
