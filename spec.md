# NSEApp Specification (spec.md)
## Domain Model, Bounded Contexts, Business Rules

**Constitution Version**: `spec-v0.1.0`  
**Last Updated**: May 3, 2026  
**Scope**: Phase 0 (MVP) – NSE and Global Stock Market Analysis Platform

---

## 1. Problem Statement & Domain Overview

### Problem Space
Retail investors need a unified platform to query stock tickers and access comprehensive financial metrics (P/E Ratio, Price to Book Ratio, Price to Cash Flow, Debt levels, Earnings Per Share) along with real-time news feeds—enabling data-driven investment decisions across NSE and global stock markets.

### Business Context
- **Primary Domain**: Stock market valuation analysis for retail investors
- **Geography**: NSE (National Stock Exchange) primary; global markets in Phase 1+
- **Success Metrics**: 
  1. P/E Ratio < 15 (or 20-25 for second-tier companies)
  2. P/B Ratio < 1 (or < 1.5 for banking stocks)
  3. Price-to-Cash Flow < 10x (< 5x = highly undervalued)
  4. Low/no debt on company books

---

## 2. Ubiquitous Language

Domain terminology shared across all stakeholders (investors, domain experts, developers):

| Term | Definition |
|------|-----------|
| **Stock** | A publicly traded company's equity security; identified by ticker symbol |
| **Ticker** | Unique stock symbol (e.g., "SBIN", "TCS", "INFY") |
| **Blue-chip Stock** | Established, large-cap company with stable earnings and low volatility |
| **Second-grade Consideration** | Mid-cap companies with higher risk/reward; growth potential but less stability |
| **Valuation** | Assessment of whether a stock is undervalued, fairly valued, or overvalued |
| **Undervalued** | Stock trading below intrinsic value; P/CF < 5x, P/E < 15, P/B < 1 |
| **Fairly Valued** | Stock trading near fair market value; metrics within normal ranges |
| **Overvalued** | Stock trading above intrinsic value; metrics exceed healthy thresholds |
| **Debt-free** | Company with minimal or zero debt on balance sheet |
| **Low Leverage** | Company with manageable debt relative to earnings and assets |
| **Valuation Signal** | Strong buy (all metrics align positively), hold (mixed), or sell (metrics deteriorate) |
| **Financial Metric** | Key ratio derived from financial statements (P/E, P/B, P/CF, EPS, Debt) |
| **News Feed** | Curated articles, announcements, earnings updates relevant to stock price movements |

---

## 3. Core Domain Model

### 3.1 Stock Aggregate (Bounded Context: Stock Information)

**Root Entity**: `Stock`

The Stock aggregate is the primary domain model representing a publicly traded equity.

#### Attributes:
- **StockId** (Aggregate Root ID): Unique identifier combining Ticker + Exchange
- **Ticker** (Value Object): Stock symbol; immutable, validated (uppercase alphanumeric)
- **CompanyName** (String): Legal name of company
- **Sector** (String): Industry classification (Finance, Technology, Healthcare, etc.)
- **MarketCap** (MoneyAmount): Market capitalization
- **Exchange** (Enum): Listed exchange (NSE, BSE, NYSE, NASDAQ, etc.)
- **LastUpdate** (Timestamp): When metrics were last refreshed from external source

#### Business Rules:
- Every Stock must have a valid Ticker and Exchange
- StockId is immutable throughout the Stock's lifecycle
- A Stock can only be queried if current metrics exist in Time-series DB (< 5 minutes old)

#### Responsibilities:
- Represent a publicly traded stock with core identity and metadata
- Serve as entry point (root) for valuation and news context queries
- Track data freshness (when metrics were last updated)

---

### 3.2 Financial Metrics Aggregate (Bounded Context: Valuation Analysis)

**Root Entity**: `FinancialMetrics`

Immutable snapshots of financial ratios for a stock at a point in time.

#### Value Objects:
- **PERatio** (Numeric): Price-to-Earnings ratio; immutable, validated (> 0)
  - Success threshold: < 15 (undervalued), < 20-25 (second-tier consideration)
- **PBRatio** (Numeric): Price-to-Book ratio; immutable, validated (> 0)
  - Success threshold: < 1 (undervalued), < 1.5 (banking stocks especially)
- **PriceToCashFlow** (Numeric): Price-to-Cash Flow ratio; immutable, validated (> 0)
  - Success threshold: < 10x (attractive), < 5x (highly undervalued)
- **DebtMetric** (MoneyAmount): Total debt on company books; immutable
  - Success threshold: Low/zero debt preferred
- **EPS** (MoneyAmount): Earnings Per Share; immutable, can be negative (losses)
- **MetricTimestamp** (Timestamp): When this metric snapshot was recorded

#### Consistency Model:
- Strong consistency within FinancialMetrics aggregate (all ratios computed together)
- Eventual consistency with Stock Information context (metrics lag queries by 1-5 min)

#### Business Rules:
- All metrics must come from same data source snapshot to ensure consistency
- Metrics older than 5 minutes are marked "stale" in API responses
- Historical metrics retained for temporal analysis (Phase 2+)

---

### 3.3 Valuation Assessment Aggregate (Bounded Context: Valuation Analysis)

> **SUPERSEDED by `openspec/changes/valuation-model-v2` (2026-09-27).**
> The fixed MVP thresholds below are no longer the behaviour. The model now
> produces a continuous composite score in `[-1, 1]` from weighted, individually
> abstaining signals, resolved against sector profiles, with the score band
> applied last. Current requirements:
> `openspec/changes/valuation-model-v2/specs/valuation-weighting/spec.md`,
> `.../specs/sector-benchmarking/spec.md`, `.../specs/valuation-assessment/spec.md`.
> The text is kept as the design record of where this came from, not as a
> description of the system.

**Root Entity**: `ValuationAssessment`

Domain judgment of stock valuation based on metric thresholds.

#### Value Objects:
- **ValuationScore** (Enum): `UNDERVALUED | FAIRLY_VALUED | OVERVALUED`
- **ScoringReason** (String): Explanation of which metrics drove the assessment
  - Example: "P/E 12 (< 15) + P/B 0.8 (< 1) + P/CF 6 (< 10) = UNDERVALUED"
- **ConfidenceLevel** (Numeric 0-100): How confident is this assessment?
  - 100: All metrics align perfectly
  - 50-99: Most metrics align
  - < 50: Conflicting signals

#### Thresholds (MVP Phase 0):  *(superseded — see the note above)*
- **Undervalued**: P/E < 15 AND P/B < 1 AND P/CF < 10 AND Debt is low
- **Fairly Valued**: Some metrics green, some yellow
- **Overvalued**: Multiple metrics exceed thresholds; high debt

#### Consistency Model:
- Computed fresh for each query (no caching of assessment result itself)
- Caches underlying metric queries (Time-series DB)

---

### 3.4 News Aggregate (Bounded Context: News Context)

**Root Entity**: `NewsArticle`

Curated news items relevant to stock price movements.

#### Attributes:
- **ArticleId** (Unique ID): Identifier from external news source
- **StockTicker** (Ticker): Which stock this article relates to
- **Headline** (String): Article headline
- **Summary** (String): Brief article summary (100-200 words)
- **Source** (String): News source (Bloomberg, Reuters, Economic Times, etc.)
- **PublishedAt** (Timestamp): When article was published
- **FetchedAt** (Timestamp): When article was fetched into NSEApp
- **Sentiment** (Enum): `POSITIVE | NEUTRAL | NEGATIVE` (Phase 1+: AI-detected)
- **Relevance** (Numeric 0-100): How relevant to stock price? (Phase 1+: ML-scored)

#### Consistency Model:
- News articles cached in MongoDB; eventually consistent with external news feeds
- Refresh frequency: Every 30 minutes or event-driven (Phase 1+)

#### Business Rules:
- Only news from last 7 days is returned in MVP queries
- Articles are immutable once fetched
- Duplicate articles detected via URL hash (avoid redundancy)

---

### 3.5 User Aggregate (Bounded Context: User Management)

**Root Entity**: `User`

User account for personalized features (watchlists, alerts).

#### Attributes:
- **UserId** (UUID): Unique identifier
- **Email** (String): User's email address; unique, validated
- **PasswordHash** (String): Bcrypt-hashed password; never stored plaintext
- **PreferredCurrency** (Enum): User's preferred display currency (INR, USD, EUR, GBP, JPY, AUD, CAD)
- **PreferredProfile** (Enum): Investor profile (CONSERVATIVE, MODERATE, AGGRESSIVE)
- **CreatedAt** (Timestamp): Account creation time
- **LastLogin** (Timestamp): Last successful login

#### Business Rules:
- Email must be unique across all users
- Password must meet minimum requirements (8+ chars, 1 uppercase, 1 number)
- JWT tokens used for session management (access + refresh tokens)

#### Consistency Model:
- User data strongly consistent (immediate write/read)
- Session tokens cached in Redis for fast validation

---

### 3.6 Watchlist Aggregate (Bounded Context: User Management)

**Root Entity**: `Watchlist`

User-curated list of stocks for quick access.

#### Attributes:
- **WatchlistId** (UUID): Unique identifier
- **UserId** (UUID): Owner of this watchlist
- **Name** (String): User-defined name (e.g., "Tech Growth", "Dividend Stocks")
- **Tickers** (List[Ticker]): Stocks in this watchlist
- **CreatedAt** (Timestamp): Creation time
- **UpdatedAt** (Timestamp): Last modification time

#### Business Rules:
- Maximum 10 watchlists per user
- Maximum 50 tickers per watchlist
- UserId is immutable (watchlist belongs to creator forever)
- Tickers must be validated against Stock Information context

#### Consistency Model:
- Watchlist data strongly consistent
- Denormalized stock details cached for fast read (eventual consistency with stock data)

---

### 3.7 Alert Aggregate (Bounded Context: User Management)

**Root Entity**: `Alert`

User-defined notification triggers for valuation conditions.

#### Attributes:
- **AlertId** (UUID): Unique identifier
- **UserId** (UUID): Owner of this alert
- **Ticker** (Ticker): Stock to monitor
- **Condition** (Enum): `UNDERVALUED | OVERVALUED | P/E_ABOVE | P/E_BELOW | P/B_ABOVE | P/B_BELOW`
- **Threshold** (Numeric): Value that triggers alert (e.g., P/E > 25)
- **Enabled** (Boolean): Whether alert is active
- **CreatedAt** (Timestamp): Creation time
- **LastTriggered** (Timestamp): Last time condition was met (for deduplication)

#### Business Rules:
- Alert deduplication: don't re-notify within 24 hours for same condition
- Alert evaluation runs every 5 minutes
- Notification channels: Email (Phase 1), Webhook (Phase 2), Push/SMS (Phase 2)

#### Consistency Model:
- Alert data strongly consistent
- Alert evaluation is eventual (5-minute lag acceptable)

---

## 4. Bounded Contexts

### 4.1 Stock Information Context
**Responsibility**: Manage stock tickers, company metadata, market data  
**Aggregate Root**: `Stock`  
**Data Owner**: MongoDB collection `stocks`  
**Key Use Cases**:
- Query stock by ticker
- Retrieve company metadata (sector, market cap, exchange)
- Validate ticker exists and is tradeable

### 4.2 Valuation Analysis Context
**Responsibility**: Compare metrics against thresholds; compute valuation scores  
**Aggregate Root**: `FinancialMetrics`, `ValuationAssessment`  
**Data Owner**: MongoDB collection `valuation_rules`; Time-series DB (`InfluxDB/TimescaleDB`) for metric history  
**Key Use Cases**:
- Retrieve current financial metrics for a stock
- Compute valuation assessment (undervalued/fairly valued/overvalued)
- Apply configurable valuation rules (Strategy pattern for future personalization)

### 4.3 News Context
**Responsibility**: Fetch, filter, and manage news feeds relevant to stocks  
**Aggregate Root**: `NewsArticle`  
**Data Owner**: MongoDB collection `news_articles`  
**Key Use Cases**:
- Retrieve recent news for a stock
- Filter news by recency, source, sentiment (Phase 1+)
- Display news summary in unified stock query response

---

## 5. Domain Events

Events represent state changes that matter to domain experts:

| Event | Triggered By | Listeners | Business Meaning |
|-------|--------------|-----------|------------------|
| **StockMetricsUpdated** | Polling job from Yahoo Finance | Valuation, News contexts | New financial data available; reassess valuations |
| **ValuationAssessmentChanged** | Valuation context | News context (Phase 1+) | Stock moved from undervalued → fairly valued; may trigger alerts |
| **NewsArticlePublished** | News fetcher | Stock context (for recency) | New article relevant to stock; may indicate price catalyst |
| **StockQueryExecuted** | REST API handler | Analytics (Phase 2+) | Track user query patterns for read model optimization |

---

## 6. Consistency & Data Freshness

### Strong Consistency
- Within Stock aggregate: All attributes (ticker, company name, sector) consistent
- Within FinancialMetrics: All ratios from same snapshot
- Within ValuationAssessment: Score derived from consistent metric set

### Eventual Consistency
- Stock Information ↔ Valuation Analysis: Metrics lag by 1-5 minutes (Yahoo Finance polling frequency)
- Valuation Analysis ↔ News Context: News updates independently; may be older than metrics
- API response indicates `data_age` for user transparency

### Data Freshness Targets (MVP)
- **Metrics**: Real-time polling every 1-5 minutes from Yahoo Finance
- **News**: Refresh every 30 minutes (Phase 0); event-driven in Phase 1+
- **Valuation Assessment**: Computed fresh each query (sub-100ms via caching)

---

## 7. Non-Functional Requirements

| Requirement | Target | Rationale |
|------------|--------|-----------|
| **Query Latency** | < 500ms for `/api/stocks/{ticker}` | Retail investor expectations; quick decision-making |
| **Uptime SLA** | 99.5% | Market hours reliability; acceptable downtime ~2 hours/month |
| **Data Accuracy** | < 5 min delay vs. market | Real-time := < 5 min; acceptable for retail investors |
| **Concurrent Users** | 10K (Phase 0); 100K (Phase 2) | Monolith sufficient Phase 0; scale to microservices Phase 1+ |
| **Query Volume** | 1M queries/day (Phase 0) | ~10-20 queries per active user daily average |
| **Metric Coverage** | All NSE stocks initially | ~2K stocks; extend global Phase 1+ |

---

## 8. Evolution & Future Phases

### Phase 0 (MVP) Scope
- Single monolithic codebase; synchronous inter-context communication
- Real-time metric polling; basic news fetching
- Single unified API endpoint: `GET /api/stocks/{ticker}`

### Phase 1 (Q3 2026)
- Extract contexts to microservices (ADR-2-Phase1)
- User accounts + watchlists + alerts (Epic-4)
- Event-driven communication between contexts (Epic-5)
- Saga pattern for multi-step workflows (ADR-6)
- Configurable valuation rules per investor profile (Strategy pattern expansion)
- Global markets (NYSE, NASDAQ, BSE) (Epic-6)
- Multi-currency support (INR, USD, EUR, GBP, JPY)
- Multiple data providers (Yahoo Finance, Alpha Vantage, Polygon)

### Phase 2 (Q4 2026)
- CQRS: Separate read models for different investor profiles
- Event sourcing: Audit trail of investment decisions
- AI-powered recommendations + backtesting
- Advanced filtering (dividend yield, growth rate, sector comparison)

---

## 9. Constraints & Assumptions

### Constraints
- **Technology Stack**: Python (FastAPI), MongoDB, InfluxDB/TimescaleDB, Redis, AWS/Azure/GCP
- **External Dependency**: Yahoo Finance API (primary metrics source); fallback to cached data if unavailable
- **Data Ownership**: Each bounded context owns its MongoDB collections; no shared database

### Assumptions
- Retail investors trust public financial data (P/E, P/B ratios) as decision factors
- Yahoo Finance provides accurate, timely financial metrics
- NSE stock list is stable (new IPOs added periodically, not continuously)
- User queries are read-heavy; minimal write operations (Phase 0; Phase 1+ adds personalization writes)

---

## 10. References & Versioning

- **DDD Principles**: Bounded Contexts, Aggregates, Value Objects, Domain Events
- **Design Patterns**: Repository (data access), Strategy (valuation rules), Anti-Corruption Layer (Yahoo Finance wrapper)
- **Testing Approach**: TDD (unit), ATDD (integration), BDD (investor workflows)

**Constitution Version History**:
- `spec-v0.1.0` (May 3, 2026): Initial MVP specification
- `spec-v0.2.0` (May 30, 2026): Added Phase 1 aggregates (User, Watchlist, Alert), expanded Phase 1 scope
