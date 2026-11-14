# NSEApp Phase 0 Work Items

**Spec ID**: `nseapp-phase0-tasks`  
**Version**: `1.0.0`  
**Status**: ACTIVE  
**Last Updated**: May 10, 2026

---

## Overview

Phase 0 MVP work breakdown structure with epics, stories, and acceptance criteria.

**Source of Truth**: `tasks.md` (Constitutional document)

---

## Roadmap Overview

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

### Story-1.1: Implement Stock Domain Model
- **Description**: Create immutable domain entities and value objects for Stock aggregate
- **Effort**: 3-5 days
- **Acceptance Criteria**:
  - [ ] `Ticker` value object created; validates uppercase alphanumeric, 1-5 chars
  - [ ] `Exchange` enum created (NSE, BSE, NYSE, NASDAQ, etc.)
  - [ ] `Stock` aggregate root created with: ticker, company_name, sector, market_cap, exchange, last_update
  - [ ] `StockId` value object: combines ticker + exchange (immutable)
  - [ ] All value objects are immutable; construction includes validation
  - [ ] Unit tests pass (TDD): ticker validation, stock invariants
- **Linked to**: `spec.md:3.1` (Stock Aggregate)

### Story-1.2: Implement Stock Repository Pattern
- **Description**: Create repository abstraction for stock data access; support MongoDB
- **Effort**: 3-4 days
- **Acceptance Criteria**:
  - [ ] `StockRepository` interface defined: find_by_ticker(), find_all(), exists()
  - [ ] MongoDB implementation created; connects to `stocks` collection
  - [ ] Database schema: stocks collection with indexes on ticker, exchange
  - [ ] In-memory fake repository for unit tests
  - [ ] Integration tests pass: create, read, list operations
- **Linked to**: `plan.md:2.1` (Repository Pattern)

### Story-1.3: Seed Stock Database with NSE/Global Tickers
- **Description**: Populate initial stock database with NSE stocks + major global stocks
- **Effort**: 2-3 days
- **Acceptance Criteria**:
  - [ ] NSE stock list (all ~2K stocks) seeded from public data source
  - [ ] Top 100 US stocks (FAANG, etc.) included for global phase preview
  - [ ] MongoDB `stocks` collection contains: ticker, exchange, company_name, sector, market_cap
  - [ ] Stock data validated (no duplicates, all required fields)
  - [ ] Database size: ~10 MB for metadata
- **Linked to**: `spec.md:8` (MVP Scope)

### Story-1.4: REST API for Stock Queries
- **Description**: Expose Stock Context via HTTP REST API
- **Effort**: 2-3 days
- **Acceptance Criteria**:
  - [ ] GET /api/stocks?ticker=SBIN&exchange=NSE
  - [ ] GET /api/stocks?search=SBI (fuzzy search)
  - [ ] Returns: ticker, exchange, company_name, sector, market_cap, last_update
  - [ ] Error handling: 404 Not Found, 400 Bad Request
  - [ ] Response time: < 200ms per query

---

## Epic-2: Valuation Analysis Context

**Goal**: Analyze financial metrics and provide valuation scoring for investment decisions.

### Story-2.1: Implement Financial Metrics Value Objects
- **Description**: Create immutable value objects for P/E, P/B, P/CF ratios
- **Effort**: 3-4 days
- **Acceptance Criteria**:
  - [ ] `PERatio` value object: validates > 0, rejects outliers (> 500)
  - [ ] `PBRatio` value object: validates > 0
  - [ ] `PriceToCashFlow` value object: validates > 0
  - [ ] `DebtMetric` value object: MoneyAmount type
  - [ ] `EPS` value object: MoneyAmount type (can be negative)
  - [ ] All immutable; unit tests for validation and equality
- **Linked to**: `spec.md:3.2` (Financial Metrics)

### Story-2.2: Implement Valuation Score Calculator
- **Description**: Compute valuation signal (Strong Buy, Buy, Hold, Sell) from metrics
- **Effort**: 4-5 days
- **Acceptance Criteria**:
  - [ ] `ValuationScore` aggregates 5 metrics into single signal
  - [ ] Strong Buy: P/E < 15, P/B < 1, P/CF < 5, low debt, positive EPS
  - [ ] Buy: 3-4 metrics align positively
  - [ ] Hold: Mixed signals (2-3 metrics positive)
  - [ ] Sell: 2+ metrics deteriorated or exceed thresholds
  - [ ] Unit tests cover all 4 signals + edge cases
  - [ ] BDD scenario: "Analyst views SBIN metrics → Score generated"
- **Linked to**: `spec.md:3.2` (Business Rules)

### Story-2.3: Time-Series Metrics Storage
- **Description**: Persist historical metrics in InfluxDB for temporal analysis
- **Effort**: 4-5 days
- **Acceptance Criteria**:
  - [ ] InfluxDB schema: measurement=stock_metrics, tags=ticker+exchange, fields=pe,pb,pcf,debt,eps
  - [ ] Metrics snapshots timestamped for historical queries
  - [ ] Retention policy: 2 years of daily snapshots
  - [ ] Query: metrics for stock X on date Y
  - [ ] Integration tests for time-range queries
- **Linked to**: `plan.md:ADR-4` (Time-Series DB)

### Story-2.4: REST API for Valuation Queries
- **Description**: Expose Valuation Analysis via HTTP REST API
- **Effort**: 2-3 days
- **Acceptance Criteria**:
  - [ ] GET /api/valuation?ticker=SBIN&exchange=NSE
  - [ ] Returns: pe_ratio, pb_ratio, pcf, debt, eps, valuation_score, last_updated
  - [ ] GET /api/valuation/history?ticker=SBIN&from=2026-01-01&to=2026-05-10
  - [ ] Error handling: 404, 400, 422 (invalid dates)
  - [ ] Response time: < 300ms

---

## Epic-3: News Context + Unified API

**Goal**: Integrate news articles with stock/valuation data for informed investment decisions.

### Story-3.1: Implement News Article Domain Model
- **Description**: Model news articles with sentiment analysis
- **Effort**: 3-4 days
- **Acceptance Criteria**:
  - [ ] `NewsArticle` aggregate: title, content, source, published_at, sentiment (positive/negative/neutral)
  - [ ] `NewsSentiment` value object with basic classification (keyword-based for MVP)
  - [ ] Unit tests for sentiment classification
  - [ ] BDD scenario: "News article processed → Sentiment assigned"
- **Linked to**: `spec.md:3.3` (News Context)

### Story-3.2: News Fetching & Curation
- **Description**: Fetch news from external API and curate by stock relevance
- **Effort**: 4-5 days
- **Acceptance Criteria**:
  - [ ] External API integration (e.g., Alpha Vantage, NewsAPI, or custom scraper)
  - [ ] News cached in MongoDB (TTL: 24 hours)
  - [ ] Filter: only news mentioning stock ticker relevant to query
  - [ ] Pagination: top 10 most recent articles per stock
  - [ ] Error handling: graceful degradation if news API unavailable
- **Linked to**: `spec.md:3.3` (News Aggregation)

### Story-3.3: Unified Stock + Valuation + News API
- **Description**: Create single endpoint combining all three contexts
- **Effort**: 3-4 days
- **Acceptance Criteria**:
  - [ ] GET /api/investment-view?ticker=SBIN&exchange=NSE
  - [ ] Returns unified JSON: stock metadata + valuation score + top news articles
  - [ ] Response structure: { stock, valuation, news[] }
  - [ ] Response time: < 500ms (includes news fetch timeout fallback)
  - [ ] BDD scenario: "Investor queries SBIN → Full investment view returned"
- **Linked to**: `spec.md:4` (Integration)

### Story-3.4: Web UI Dashboard (MVP)
- **Description**: Simple React-based dashboard for stock lookup and analysis
- **Effort**: 5-7 days
- **Acceptance Criteria**:
  - [ ] Stock search input (typeahead, ticker + exchange)
  - [ ] Display: company name, sector, market cap, valuation score (color-coded)
  - [ ] Display: P/E, P/B, P/CF, debt, EPS metrics
  - [ ] Display: top 3 news articles with sentiment indicators
  - [ ] Mobile-responsive (works on tablets, phones)
  - [ ] BDD scenario: "User searches INFY → Results displayed with color coding"
- **Linked to**: `spec.md:5` (User Interface)

---

## Testing Requirements (from tests.md)

### Unit Tests (70% of test pyramid)
- Domain value objects: Ticker, Exchange, Stock, PERatio, PBRatio, etc.
- Business rule validation: metrics thresholds, valuation signals
- Repository interfaces

### Integration Tests (20% of test pyramid)
- Context APIs (Stock, Valuation, News services)
- Database operations (MongoDB, InfluxDB)
- REST endpoint contracts

### BDD Scenarios (10% of test pyramid)
- Feature files for each epic
- Acceptance criteria verified through Gherkin scenarios

---

## Definition of Done

- [ ] Code written with >80% test coverage
- [ ] All unit tests pass locally and in CI
- [ ] All integration tests pass
- [ ] All BDD scenarios green
- [ ] Code reviewed and approved
- [ ] Documentation updated (README, API docs)
- [ ] No open linting/formatting warnings
- [ ] Performance benchmarks met (response times)
- [ ] Security review completed (OWASP top 10)

---

## Related Documents

- **Domain Model**: [nseapp-domain-model.md](./nseapp-domain-model.md)
- **Architecture**: [nseapp-architecture.md](./nseapp-architecture.md)
- **Constitution**: [tasks.md](../../tasks.md)
- **Test Strategy**: [tests.md](../../tests.md)
