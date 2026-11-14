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

## 📋 Specification-First Architecture

NSEApp is built using **Spec-Driven Development**. The authoritative
specification is the OpenSpec capability set:

- **[`openspec/specs/`](./openspec/specs/)** — one directory per capability, with
  normative requirements and Gherkin scenarios.
- **[`openspec/changes/`](./openspec/changes/)** — the only place behaviour is
  proposed and archived.

CI enforces `openspec validate --all --strict`, and the backend coverage gate is
85%. See [`openspec/README.md`](./openspec/README.md) for the workflow.

### Frozen constitution (Phase 0 baseline)

The four constitution documents explain intent and architecture. They are frozen
at the versions below and do **not** override the capability specs.

| File | Purpose | Version |
|------|---------|--------|
| [spec.md](./spec.md) | **Domain specification** — ubiquitous language, aggregates, events, business rules | v0.1.0 |
| [plan.md](./plan.md) | **Architecture specification** — ADRs, design patterns, deployment, databases | v0.2.1 |
| [tasks.md](./tasks.md) | **Work breakdown** — Phase 0 stories and acceptance criteria | v0.1.0 |
| [tests.md](./tests.md) | **Testing strategy** — TDD/ATDD/BDD approach and coverage goals | v0.1.0 |
| [REFINEMENT-valuation-strategy.md](./REFINEMENT-valuation-strategy.md) | **Deep-dive** — valuation strategy formulas, alignment scoring, edge cases | v0.1.1 |
| [CHANGELOG.md](./CHANGELOG.md) | **Version history** — constitution releases and governance changes | — |

**Governance baseline**: `constitution-v0.2.0` (2026-11-14). The tag marks the
spec-governance reset; per-file versions above remain authoritative.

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

**Valuation Logic** (current model):

- Sector-relative signals (P/E, P/B, P/CF, PEG, leverage) scored against a
  peer group and sector profile, not fixed absolute thresholds.
- Growth adjustment and intrinsic-value methods (DCF, Graham number,
  peer-implied value) contribute where inputs are available.
- A weighted composite produces `UNDERVALUED`, `FAIRLY_VALUED`, or `OVERVALUED`
  with confidence and data-coverage reporting; missing evidence lowers coverage
  instead of producing a confident call.

The normative contract is
[`openspec/specs/valuation-strategy/`](./openspec/specs/valuation-strategy/) and
the related `valuation-*` capabilities. The historical refinement document
predates the September 2026 rewrite and is retained for context only.

---

## 🚀 Getting Started

### 1. Clone & setup

```bash
git clone <repo-url> NSEApp
cd NSEApp

python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Read the specs (15-20 min)

1. [`openspec/specs/`](./openspec/specs/) — current behaviour (authoritative)
2. [`openspec/README.md`](./openspec/README.md) — workflow, CLI, archive policy
3. [`spec.md`](./spec.md) / [`plan.md`](./plan.md) — domain and architecture intent (frozen)
4. [`openspec/legacy/`](./openspec/legacy/) — retired documents (historical only)

### 3. Validate and run

```bash
openspec validate --all --strict --no-interactive
python -m pytest
python main.py                 # API at http://localhost:8000

cd workspace/frontend
npm ci && npm run dev          # SPA dev server
```

### 4. Start a change

```bash
openspec new change <change-name>
# write proposal.md, tasks.md, and specs/<capability>/spec.md
```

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
├── CHANGELOG.md                        (constitution + governance history)
├── spec.md / plan.md / tasks.md / tests.md   (frozen Phase 0 constitution)
├── REFINEMENT-valuation-strategy.md   (valuation deep-dive)
├── PHASE4-VALIDATION-CHECKLIST.md     (historical validation checklist)
│
├── openspec/
│   ├── specs/                          (authoritative capability specs, 27)
│   ├── changes/                        (active changes + archive/)
│   ├── legacy/                         (retired, non-authoritative)
│   └── README.md                       (workflow and CLI)
│
├── src/                                (implementation)
│   ├── stock_context/
│   ├── valuation_context/
│   └── news_context/
│
├── tests/                              (1,335 backend tests)
│   ├── unit/
│   └── integration/
│
└── workspace/frontend/                 (React SPA, Vitest)
```

---

## 🔄 Spec-Driven Development

NSEApp follows **Spec-Driven Development** through OpenSpec:

1. **Specification-first** — validate, then create a change before writing code.
2. **Traceable** — requirements and scenarios map to named capabilities and tests.
3. **Versioned** — constitution and governance states are tagged in git.
4. **Enforced** — CI fails on an invalid spec or coverage below 85%.

### Daily workflow

```bash
openspec validate --all --strict --no-interactive
openspec new change <change-name>
# edit proposal.md, tasks.md, specs/<capability>/spec.md
python -m pytest
openspec archive <change-name> --yes      # or --skip-specs with a recorded reason
```

### Baseline

The `pre-governance-baseline` tag is the snapshot taken before the 2026-11-14
remediation. `constitution-v0.2.0` marks the governance reset that introduced
spec validation, the coverage gate, and the single-source-of-truth layout.

---

## 🤝 Contributing

All code changes reference an OpenSpec change and its capability spec:

```bash
# Create a feature branch and an OpenSpec change
git checkout -b feature/<change-name>
openspec new change <change-name>

# Implement, with tests
git commit -m "feat(<capability>): <summary> (see openspec/changes/<change-name>)"

# Validate and archive
openspec validate --all --strict --no-interactive
openspec archive <change-name> --yes
```

Direct edits to `openspec/specs/` outside a change are not accepted; propose a
delta instead.

---

## 📞 Support

- **Current behaviour** → See [`openspec/specs/`](./openspec/specs/) and [openspec/README.md](./openspec/README.md)
- **Domain intent** → See [spec.md](./spec.md)
- **Architecture intent** → See [plan.md](./plan.md)
- **Testing strategy** → See [tests.md](./tests.md)
- **Valuation logic** → See [REFINEMENT-valuation-strategy.md](./REFINEMENT-valuation-strategy.md)
- **Version history** → See [CHANGELOG.md](./CHANGELOG.md)

---

## 📝 License

© 2026 NSEApp. All rights reserved.

---

## ✅ Validation Status

| Component | Status |
|-----------|--------|
| Capability specs | ✅ 27 capabilities, strict-valid |
| OpenSpec changes | ✅ 1 active (`harden-live-data-pipeline`) |
| Backend tests | ✅ 1,335 passing |
| Backend coverage | ✅ 87% (gate: 85%) |
| Frontend tests | ✅ 16 passing |
| CI gates | ✅ specs, coverage, frontend tests |

**Status**: Implemented and governed. See `openspec/changes/` for active work.

---

**Last Updated**: 2026-11-14  
**Governance baseline**: `constitution-v0.2.0`  
**Specification**: [`openspec/specs/`](./openspec/specs/)
