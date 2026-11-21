# NSEApp: Stock Valuation Platform for Retail Investors

NSEApp is a stock research and valuation application for NSE-listed companies. It combines stock and financial data from Yahoo Finance with sector and peer comparisons to produce a valuation assessment, evidence coverage, and available news. The assessment is informational and is not investment advice.

The repository contains a FastAPI backend and a React, TypeScript, and Vite frontend. The backend can run without configured databases; ticker discovery uses a bundled catalog, while live market data requires network access to Yahoo Finance.

## Features

- Search and browse the bundled NSE ticker catalog.
- Retrieve stock details, financial metrics, valuation assessments, and news.
- Compare valuation signals against sector profiles and peers; unavailable evidence is reported rather than treated as a definitive signal.
- Monitor process health and dependency readiness.
- Run the API alone, develop the frontend separately, or start the Docker Compose stack.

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

- **Backend**: Python 3.10+, FastAPI, Pydantic
- **Frontend**: React, TypeScript, Vite
- **Live market data**: Yahoo Finance through `yfinance`
- **Optional stores**: MongoDB, InfluxDB, and Redis
- **Tests**: Pytest and Vitest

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

The valuation strategy combines available relative, intrinsic-value, and growth
signals using sector and peer context. Data availability affects coverage and
confidence; the application does not rely on fixed universal ratio thresholds.
See the [valuation strategy specification](./openspec/specs/valuation-strategy/spec.md)
and related valuation capabilities for the normative behavior.

---

## 🚀 Getting Started

### Backend

```bash
git clone <repository-url>
cd NSEApp

python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

python -m pip install -r requirements.txt
python main.py
```

The API is available at <http://localhost:8000>; interactive documentation is
at <http://localhost:8000/docs>. Set `NSEAPP_MODE=demo` to use fixture data.
Runtime settings are documented in [.env.example](./.env.example); copy it to
`.env` to configure the local process. Do not commit secrets.

### Frontend

```bash
cd workspace/frontend
npm ci
npm run dev
```

Vite prints the frontend URL. `VITE_API_BASE_URL` configures a separately
hosted API; when empty, the frontend uses a same-origin `/api` URL.

## API

| Method | Path | Purpose |
|--------|------|---------|
| `GET` | `/api/tickers` | Browse, filter, and paginate the bundled ticker catalog |
| `GET` | `/api/tickers/search?q=SBIN` | Search tickers by symbol or company name |
| `GET` | `/api/stocks/SBIN` | Retrieve stock, metrics, valuation, and news data |
| `GET` | `/health` | Report dependency health |
| `GET` | `/health/ready` | Check readiness against configured required dependencies |
| `GET` | `/docs` | Open interactive API documentation |

Stock requests accept an optional `exchange` parameter and an `include` list
(`stock`, `metrics`, `valuation`, `news`). For example:

```text
/api/stocks/INFY?exchange=NSE&include=stock,metrics,valuation
```

Ticker discovery uses the local catalog. Live market data depends on Yahoo
Finance availability; check response warnings and freshness when interpreting
results.

---

## 🐳 Deployment

### Configuration contract

Runtime configuration is environment-driven (process environment > `.env` >
safe defaults). Copy `.env.example` to `.env` and edit as needed. The local
`.env` file is git-ignored; never commit secrets.

| Variable | Default | Purpose |
|----------|---------|---------|
| `NSEAPP_MODE` | `live` | `live` (real data) or `demo` (fixtures) |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | Bind address the API listens on |
| `CORS_ALLOWED_ORIGINS` | *(empty)* | Comma-separated allowed origins. **Empty = same-origin only**; `*` must be explicit |
| `PUBLIC_BASE_URL` | *(empty)* | Public URL advertised in `/` and OpenAPI server metadata |
| `MONGODB_URI` | *(empty)* | MongoDB connection string (unset = not configured) |
| `REDIS_URL` | *(empty)* | Redis connection string (unset = not configured) |
| `INFLUXDB_URL` / `INFLUXDB_ORG` / `INFLUXDB_BUCKET` / `INFLUXDB_TOKEN` | *(empty)* | InfluxDB settings; optional in demo mode |
| `APP_VERSION` / `GIT_COMMIT` / `BUILD_TIME` | `1.0.0` / empty / empty | Non-secret build metadata surfaced by `/health` |
| `READINESS_REQUIRED_DEPS` | *(empty)* | Comma-separated deps (`mongodb`, `influxdb`, `redis`) that must be healthy for `/health/ready` |
| `VITE_API_BASE_URL` | *(empty)* | Frontend API origin. **Empty = same-origin** (`/api/...`) |

The backend boots and serves the ticker catalog and stock API even when no store
The ticker catalog works without a database. `GET /health` reports dependency
status, while `GET /health/ready` reports readiness against any dependencies
listed in `READINESS_REQUIRED_DEPS`.
## API Example

### Local full stack (Docker)

```bash
cp .env.example .env          # optional overrides
docker compose up --build     # api + web + mongo + redis (health-gated start)

# optional time-series store
docker compose --profile influx up --build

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

Query `GET /api/stocks/TCS` for the current response schema. Use the generated
API documentation at <http://localhost:8000/docs> rather than relying on a
sample payload that may not reflect the available data or current model.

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

**Historical Phase 0 estimate; not the current project schedule.**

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

The test suite includes unit, integration, and BDD tests. The commands below
match the current CI gates; [tests.md](./tests.md) is a frozen historical strategy.

Run the backend tests and required coverage gate from the repository root:
```bash
python -m pytest --cov=src --cov-report=term-missing --cov-fail-under=85
```

Run frontend tests and build from `workspace/frontend` with `npm test -- --run`
and `npm run build`. Validate specifications with
`openspec validate --all --strict --no-interactive`.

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
│   ├── specs/                          (authoritative capability specs)
│   ├── changes/                        (active changes + archive/)
│   ├── legacy/                         (retired, non-authoritative)
│   └── README.md                       (workflow and CLI)
│
├── src/                                (implementation)
│   ├── stock_context/
│   ├── valuation_context/
│   └── news_context/
│
├── tests/                              (backend tests)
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

## Validation

CI validates OpenSpec, runs the backend coverage gate, and checks the frontend
with lint, tests, and a production build. See the [Testing Strategy](#-testing-strategy)
section for the local commands; current results are reported by CI.
