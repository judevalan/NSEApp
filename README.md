# NSEApp: Stock Valuation Platform for Retail Investors

**NSEApp** is a real-time stock valuation platform that helps retail investors identify undervalued stocks on the NSE (National Stock Exchange) and global markets. Built with **Domain-Driven Design**, **Spec-Driven Development**, and **Test-Driven Development**.

---

## 🎯 Problem Statement

Retail investors struggle to evaluate stocks across multiple financial metrics simultaneously:
- P/E Ratio (Price-to-Earnings)
- P/B Ratio (Price-to-Book)
- P/CF (Price-to-Cash Flow)
- Debt levels
- Earnings per Share (EPS)
- Market sentiment (news feeds)

**Solution**: Query a stock ticker and receive a valuation assessment with reasoning explaining why a stock is undervalued or overvalued.

---

## 📋 Constitution-First Architecture

NSEApp is built using **Spec-Driven Development**: all architectural decisions, domain models, and implementation guidance are documented in versioned constitutional files **before** code is written.

### Core Constitutional Files

| File | Purpose | Status |
|------|---------|--------|
| [spec.md](./spec.md) | **Domain specification** — ubiquitous language, aggregates, events, business rules | ✅ v0.1.0 |
| [plan.md](./plan.md) | **Architecture specification** — ADRs, design patterns, deployment, databases | ✅ v0.1.0 |
| [tasks.md](./tasks.md) | **Work breakdown** — 16 stories across 3 epics (8-12 week MVP timeline) | ✅ v0.1.0 |
| [tests.md](./tests.md) | **Testing specification** — TDD/ATDD/BDD strategies, scenarios, coverage goals | ✅ v0.1.0 |
| [REFINEMENT-valuation-strategy.md](./REFINEMENT-valuation-strategy.md) | **Deep-dive** — Valuation strategy formulas, alignment scoring, edge cases | ✅ v0.1.1 |
| [CHANGELOG.md](./CHANGELOG.md) | **Version history** — Constitution releases, changes, roadmap | ✅ v0.1.0 |

**Version**: Constitution-v0.1.0 ✅ (Phase 0 MVP baseline)

---

## 🏗️ Architecture at a Glance

### Technology Stack

- **Language**: Python 3.10+
- **Web Framework**: FastAPI (REST API)
- **Primary Database**: MongoDB (stocks, rules, news)
- **Time-Series DB**: InfluxDB (stock metrics)
- **Cache**: Redis (5-min TTL metrics cache)
- **External APIs**: Yahoo Finance (metrics), News APIs
- **Deployment**: AWS/Azure/GCP
- **Testing**: Pytest (TDD), Behave (BDD), Locust (load)
- **CI/CD**: GitHub Actions

### Three Bounded Contexts

```
┌─────────────────────────────────────────────────────────────┐
│                         NSEApp Monolith                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────────┐  ┌──────────────────┐ ┌────────────┐ │
│  │ Stock Info       │  │ Valuation        │ │ News       │ │
│  │ Context          │  │ Analysis Context │ │ Context    │ │
│  │ ─────────────    │  │ ──────────────   │ │ ──────────────│
│  │ • Ticker lookup  │  │ • Metrics fetch  │ │ • Headlines│ │
│  │ • Company meta   │  │ • Alignment calc │ │ • Sentiment│ │
│  │ • Market cap     │  │ • Valuation score│ │ • Sources  │ │
│  │                  │  │ • Confidence     │ │            │ │
│  └────────┬─────────┘  └────────┬─────────┘ └────┬───────┘ │
│           │                     │                 │          │
│           └─────────────────────┴─────────────────┘          │
│                    StockQueryService                          │
│                (unified REST API endpoint)                    │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  MongoDB  │  InfluxDB  │  Redis   │  Yahoo Finance API      │
│  (stocks) │  (metrics) │  (cache) │  (real-time data)       │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### Codebase Mind Map

Condensed view of the module graph. Renders natively on GitHub and in VS Code.

```mermaid
mindmap
  root((NSEApp))
    Composition
      FastAPI
        main.py
        routes.py
        stock_query_service.py
        dependencies.py
      StockQueryService
        find_by_ticker
        assess_stock
        find news
    Stock Information
      Domain
        Stock
        Ticker
        Exchange
        StockId
      Infrastructure
        LiveStockRepository
        FakeStockRepository
    Valuation Analysis
      Domain
        FinancialMetrics
        ValuationService
        NormalValuationStrategy
        ValuationAssessment
      Infrastructure
        LiveMetricsRepository
        CachingRepository
    News
      Domain
        NewsArticle
        Sentiment
      Infrastructure
        YahooFinanceNewsRepository
        MongoNewsRepository
        FakeNewsRepository
    Shared ACL
      YahooFinanceClient
        quoteSummary + chart fallback
        crumb + cache + retry
    Data Stores
      MongoDB
        stocks
        news_articles
      InfluxDB
        stock_metrics
      Redis
        metrics cache 60s
```

For the full, auto-generated version (68 nodes) and the draggable graph:

| View | File | How to open |
|---|---|---|
| Full mind map | [`KNOWLEDGE-GRAPH-MINDMAP.mmd`](./KNOWLEDGE-GRAPH-MINDMAP.mmd) | paste into [mermaid.live](https://mermaid.live) |
| Force-directed, draggable | [`KNOWLEDGE-GRAPH.html`](./KNOWLEDGE-GRAPH.html) | open in a browser, no install |
| Import edges | [`CODEBASE-GRAPH.mmd`](./CODEBASE-GRAPH.mmd) | Mermaid flowchart |
| Machine-readable | [`KNOWLEDGE-GRAPH.json`](./KNOWLEDGE-GRAPH.json) | `import json` |

Regenerate all four:

```bash
python tools/gen_graph.py          # json + mmd + mindmap
python tools/gen_force_graph.py    # interactive html
```

### Core Domain Model

**4 Aggregates**:
1. **Stock** — Ticker, company name, sector, market cap
2. **FinancialMetrics** — P/E, P/B, P/CF, Debt, EPS (immutable value objects)
3. **ValuationAssessment** — Alignment scores, confidence, reasoning
4. **NewsArticle** — Headline, summary, source, published date

**Valuation Logic**:
- ALL 4 metrics must align (P/E ≤ 15, P/B ≤ 1, P/CF ≤ 5, Debt < 5B) → **UNDERVALUED**
- Alignment score per metric: 0-100
- Confidence = avg(alignment scores) - 5% freshness buffer
- Special handling for: negative EPS, new IPOs, extreme debt

See [REFINEMENT-valuation-strategy.md](./REFINEMENT-valuation-strategy.md) for detailed formulas.

---

## 🚀 Getting Started

### 1. Clone & Setup

```bash
# Clone repository
git clone <repo-url> NSEApp
cd NSEApp

# Verify constitution
cat spec.md plan.md tasks.md tests.md
```

### 2. Read the Constitution (15-20 min)

1. **spec.md** (5 min) — Understand the domain: stocks, valuation, news
2. **plan.md** (5 min) — Learn architecture: monolith, 3 contexts, databases
3. **tasks.md** (5 min) — See the 16 stories across 3 epics
4. **tests.md** (5 min) — Understand testing strategy

### 3. Development Environment

```bash
# Create Python environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies (when ready)
pip install fastapi uvicorn pymongo influxdb-client redis pytest behave
```

### 4. Start Implementation

Begin with **Story-1.1: Stock Domain Model** (tasks.md > Epic-1)

```python
# src/stock_context/domain/ticker.py
class Ticker:
    """Value object for stock ticker validation"""
    def __init__(self, symbol: str):
        if not symbol or len(symbol) > 10:
            raise ValueError(f"Invalid ticker: {symbol}")
        self._symbol = symbol.upper()
```

Reference [spec.md](./spec.md#31-stock-aggregate) for domain invariants.

---

## 🐳 Deployment

### Configuration contract

All runtime configuration is environment-driven (`env` > `.env` > safe defaults).
Copy `.env.example` to `.env` and edit as needed. Secrets are never logged and
`.env` is git-ignored.

| Variable | Default | Purpose |
|----------|---------|---------|
| `NSEAPP_MODE` | `live` | `live` (real data) or `demo` (fixtures) |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Bind address the API listens on |
| `CORS_ALLOWED_ORIGINS` | *(empty)* | Comma-separated allowed origins. **Empty = same-origin only**; `*` must be explicit |
| `PUBLIC_BASE_URL` | *(empty)* | Public URL advertised in `/` and OpenAPI server metadata |
| `MONGODB_URI` | *(empty)* | MongoDB connection string (unset = not configured) |
| `REDIS_URL` | *(empty)* | Redis connection string (unset = not configured) |
| `INFLUXDB_URL` / `INFLUXDB_ORG` / `INFLUXDB_BUCKET` / `INFLUXDB_TOKEN` | *(empty)* | InfluxDB settings; optional in demo mode |
| `APP_VERSION` / `GIT_COMMIT` / `BUILD_TIME` | *(empty)* | Non-secret build metadata surfaced by `/health` |
| `READINESS_REQUIRED_DEPS` | *(empty)* | Comma-separated deps (`mongodb`, `influxdb`, `redis`) that must be healthy for `/health/ready` |
| `VITE_API_BASE_URL` | *(empty)* | Frontend API origin. **Empty = same-origin** (`/api/...`) |

The backend boots and serves the ticker catalog and stock API even when no store
is configured; only the optional stores degrade. Liveness is `GET /health`
(always the process's own status); readiness is `GET /health/ready` (503 when a
required dependency is unhealthy).

### Local full stack (Docker)

```bash
cp .env.example .env          # optional overrides
docker compose up --build     # api + web + mongo + redis (health-gated start)

# optional time-series store
docker compose --profile influx up

docker compose down           # stop, keep data volumes
docker compose down -v        # stop and DELETE stored data (deliberate reset)
```

- API: <http://localhost:8000> (`/health`, `/health/ready`, `/api/tickers`)
- Web: <http://localhost:8080> (nginx serving the SPA, proxying `/api` to `api`)
- The `api` image also serves the built SPA itself, so a single container is a
  complete same-origin deployment.

### Production start command

The image defaults to `HOST=0.0.0.0`, `PORT=8000`, and two workers; the platform
can override `HOST`/`PORT`/`WEB_CONCURRENCY`:

```bash
HOST=0.0.0.0 PORT=$PORT uvicorn main:app --workers 2
```

For local development the reload flow is unchanged:

```bash
python main.py            # reload enabled unless NSEAPP_MODE=demo
```

### Hosted deployment

1. Push a tag (`git tag v1.0.0 && git push --tags`) to trigger
   `.github/workflows/cd.yml`, which builds and publishes
   `ghcr.io/<owner>/<repo>-api` and `-web` tagged with the version **and** commit SHA.
2. On a Docker-capable host, pull the image and run it with the environment
   contract above (`NSEAPP_MODE`, `CORS_ALLOWED_ORIGINS`, `PUBLIC_BASE_URL`,
   store URLs). Never bake secrets into the image.
3. Rollback = redeploy a previous image tag/SHA (every release is tagged with both).

CI (`.github/workflows/ci.yml`) runs backend tests + lint/type-check and the
frontend build on every push/PR.

### Split hosting (CDN frontend + API)

To serve the SPA from a CDN/static host and the API elsewhere:

1. Build the frontend with the API origin baked in, **or** override it at
   runtime without rebuilding by editing `config.js` next to `index.html`:

   ```js
   window.__NSEAPP_CONFIG__ = { apiBaseUrl: "https://api.example.com" };
   ```

   `VITE_API_BASE_URL` is used at build time; `window.__NSEAPP_CONFIG__.apiBaseUrl`
   wins at runtime. Empty means same-origin.
2. Set `CORS_ALLOWED_ORIGINS` on the API to the SPA's origin(s), e.g.
   `CORS_ALLOWED_ORIGINS=https://app.example.com`. Leave it empty for same-origin.

---

## 📊 Valuation Assessment Example

**Request**:
```json
GET /api/stocks/TCS
```

**Response** (undervalued):
```json
{
  "ticker": "TCS",
  "company_name": "Tata Consultancy Services",
  "valuation": {
    "score": "UNDERVALUED",
    "confidence": 0.92,
    "metrics": {
      "pe_ratio": 12.5,
      "pe_alignment": 100,
      "pb_ratio": 0.8,
      "pb_alignment": 100,
      "pcf": 4.2,
      "pcf_alignment": 100,
      "debt": "2.1B",
      "debt_alignment": 100
    },
    "reasoning": "All 4 metrics align: P/E (12.5 < 15), P/B (0.8 < 1.0), P/CF (4.2 < 5), Debt (2.1B < 5B). Confidence: 100% alignment - 5% freshness = 95%. Last updated 2 min ago.",
    "last_updated": "2025-05-03T14:32:00Z"
  },
  "news": [
    {"headline": "TCS Q4 profit beats estimates", "source": "Reuters", "published": "2025-05-01"}
  ]
}
```

---

## 🎓 Key Architectural Decisions (ADRs)

See [plan.md](./plan.md#1-architectural-decision-records) for full details:

| ADR | Decision | Rationale |
|-----|----------|-----------|
| ADR-1 | **Monolithic** Phase 0 | Simplicity; microservices in Phase 1 |
| ADR-2 | **Synchronous** inter-context communication | Fast MVP; event-driven in Phase 1 |
| ADR-3 | **Database isolation** per context | No shared schema coupling |
| ADR-4 | **InfluxDB** for metrics (not relational) | Time-series optimized; compression friendly |
| ADR-5 | **Redis cache** with 5-min TTL | Aligns with Yahoo Finance polling frequency |

---

## 📅 Implementation Timeline

**Phase 0 MVP: 8-12 weeks**

| Weeks | Epic | Focus |
|-------|------|-------|
| 1-2 | Epic-1 | Stock Information (domain model, repository, data seeding) |
| 2-3 | Epic-2 | Valuation Analysis (metrics, strategy, assessment) |
| 4-5 | Epic-3 | News & Unified API (news adapter, stock query service, REST endpoint) |
| 6-8 | Cross-cutting | Metrics polling job, health checks, CI/CD, integration tests |
| 9-12 | Refinement | Performance tuning, load testing, production hardening |

See [tasks.md](./tasks.md) for detailed story breakdown with effort estimates.

---

## 🧪 Testing Strategy

**Test Pyramid** (70% unit / 20% integration / 10% E2E):

```
        E2E
       /   \
      / API  \
     /________\
    /           \
   / Integration \
  /_______________\
 /                   \
/   Unit (TDD)        \
/_____________________\
```

Example BDD scenario (from [tests.md](./tests.md)):

```gherkin
Feature: Stock Valuation
  Scenario: Query undervalued stock - all metrics align
    Given a stock TCS with metrics
      | metric | value |
      | pe    | 12.5  |
      | pb    | 0.8   |
      | pcf   | 4.2   |
      | debt  | 2.1B  |
    When I request valuation
    Then score is UNDERVALUED
    And confidence >= 90%
    And reasoning explains all 4 metrics
```

Run tests during implementation:
```bash
pytest tests/unit/            # Unit tests
pytest tests/integration/     # Integration tests  
behave tests/features/        # BDD scenarios
locust -f tests/load/         # Load testing
```

---

## 📖 Documentation Structure

```
NSEApp/
├── README.md                           (this file)
├── CHANGELOG.md                        (constitution versions)
├── spec.md                             (domain specification)
├── plan.md                             (architecture specification)
├── tasks.md                            (story breakdown)
├── tests.md                            (testing specification)
├── REFINEMENT-valuation-strategy.md   (pattern deep-dive)
├── PHASE4-VALIDATION-CHECKLIST.md     (constitutional validation)
│
├── src/                                (implementation - not yet started)
│   ├── stock_context/
│   ├── valuation_context/
│   └── news_context/
│
└── tests/                              (test suites - not yet started)
    ├── unit/
    ├── integration/
    └── features/
```

---

## 🔄 Constitution-Driven Development

NSEApp follows **Spec-Driven Development**:

1. **Specification-first** — Write constitution before code
2. **Traceable** — Every story links to spec sections
3. **Versioned** — Constitution versions tagged in git (e.g., `constitution-v0.1.0`)
4. **Living** — Evolves with codebase (Phase 1/2 updates documented)

### Baseline Commit

The constitution is now validated and ready. To lock Phase 0:

```bash
cd d:\Jude\Codex\NSEApp
git add spec.md plan.md tasks.md tests.md REFINEMENT-valuation-strategy.md CHANGELOG.md README.md
git commit -m "Constitution v0.1.0: NSEApp MVP specification

Spec-Driven Development baseline for Phase 0:
- Domain: 3 bounded contexts, 4 aggregates, 5 value objects
- Architecture: Monolithic, 5 ADRs, 3 databases
- Implementation: 16 stories across 3 epics (8-12 weeks)
- Testing: TDD/ATDD/BDD with 85% coverage target
- Validation: ✅ Complete coverage, ✅ Full traceability

Next: Begin Story-1.1 (Stock Domain Model, 3-5 days)"
git tag -a constitution-v0.1.0 -m "Baseline constitutional commit for Phase 0 MVP"
git push origin main --tags
```

---

## 🤝 Contributing

All code changes should reference the constitution:

```bash
# Create feature branch
git checkout -b feature/story-1-1-stock-domain

# Make changes, commit with reference
git commit -m "implement: Stock value object (spec.md#3.1, tasks.md:Story-1.1)"

# Pull request references story
# PR Title: "Story-1.1: Stock Domain Model"
# PR Body: "Implements spec.md section 3.1 and tasks.md Story-1.1"
```

---

## 📞 Support

- **Domain questions** → See [spec.md](./spec.md)
- **Architecture questions** → See [plan.md](./plan.md)
- **Implementation questions** → See [tasks.md](./tasks.md) and [tests.md](./tests.md)
- **Valuation logic** → See [REFINEMENT-valuation-strategy.md](./REFINEMENT-valuation-strategy.md)
- **Constitution versions** → See [CHANGELOG.md](./CHANGELOG.md)

---

## 📝 License

© 2026 NSEApp. All rights reserved.

---

## ✅ Validation Status

| Component | Status | Confidence |
|-----------|--------|-----------|
| Domain Model | ✅ Complete | 99% |
| Architecture | ✅ Locked | 99% |
| Work Breakdown | ✅ 16 Stories | 95% |
| Testing Strategy | ✅ Defined | 90% |
| Valuation Logic | ✅ Refined | 98% |
| Constitution | ✅ v0.1.0 Ready | ⭐⭐⭐⭐⭐ |

**Status**: Ready for implementation. Begin Story-1.1 (Stock Domain Model).

---

**Last Updated**: 2025-05-03  
**Constitution Version**: v0.1.0  
**Phase**: 0 (MVP)  
**Next Review**: After Story-1.4 completion (end of Epic-1)
