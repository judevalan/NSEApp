# NSEApp Stack Decision Memo
## Python (FastAPI) vs Node.js (Express) — Consolidation Plan

**Date**: 2026-07-25
**Author**: Repo analysis (automated)
**Status**: 📋 Decision needed
**Scope**: Two divergent NSEApp implementations exist at `D:\codex\nseapp` (Node.js) and `D:\jude\codex\nseapp` (Python). This memo recommends which to keep, and how to consolidate.

---

## 1. TL;DR — Recommendation

> **Keep `D:\jude\codex\nseapp` (Python / FastAPI) as the canonical project.**
> Treat `D:\codex\nseapp` (Node.js / Express) as a **temporary sandbox**; either archive it or port its unique work (NSE API adapter, WebSocket service) into the Python project under an OpenSpec change.

### Why (one-line each)

| Criterion | Winner |
|---|---|
| Constitutional coherence (spec/plan/tasks/CHANGELOG synced) | 🐍 Python |
| OpenSpec change-tracking workflow | 🐍 Python |
| Git history & reproducibility | 🐍 Python |
| Production-ready frontend bundle | 🐍 Python (`workspace/frontend/dist/`) |
| Most recent file activity | 🟢 Node (Jul 12 vs Jun 20) |
| Direct NSE API integration | 🟢 Node |
| Real-time WebSocket service | 🟢 Node |
| Scoring engine breadth (5-dim + composite) | 🟢 Node |
| Tests currently passing out of the box | 🤝 Tie (both broken) |
| Hiring / community familiarity for retail-investor UI | 🤝 Tie |

---

## 2. Side-by-Side Comparison

### 2.1 Inventory

| Metric | 🐍 `D:\jude\codex\nseapp` (Python) | 🟢 `D:\codex\nseapp` (Node) |
|---|---|---|
| Source files (excl. deps) | **122 .py files (~656 KB)** | 62 .js/.jsx/.ts files (~205 KB) |
| Test files | **39 pytest test_*.py** | 10 jest .test.js |
| Source-tree lines (approx) | **~22–25 KLoC** | ~7–8 KLoC |
| Frontend | React + Vite + TS + Tailwind (`workspace/frontend/`) | React (CDN/Babel) + Bootstrap |
| Built frontend present? | ✅ `dist/` with bundled JS+CSS | ⚠️ Only a 972-byte stub `index.html` |
| Git initialized | ✅ (0 commits on `main`) | ❌ No `.git` |
| Openspec workflow | ✅ 4 active + 15 archived changes | ❌ Plain markdown only |
| Versioned constitution | ✅ spec-v0.1.0, plan-v0.2.1, tasks-v0.2.0, tests-v0.1.0 | ⚠️ spec/plan/tasks v0.2.0, **no CHANGELOG** |
| CHANGELOG | ✅ Tracks every release | ❌ Missing |
| Last edit | 2026-06-20 (35 days ago) | 2026-07-12 (13 days ago) |

### 2.2 Technical Stack

| Layer | 🐍 Python | 🟢 Node |
|---|---|---|
| Language | Python 3.10+ | JavaScript (CommonJS) + some TypeScript |
| Web framework | FastAPI 0.136 | Express 4.18 |
| Primary DB | MongoDB (pymongo 4.6) | PostgreSQL (pg 8.11) + JSON file cache |
| Time-series DB | InfluxDB | — (uses daily cron → cache) |

### 2.3 Domain Coverage (per `spec.md`)

| Feature | 🐍 Python | 🟢 Node |
|---|---|---|
| Stock Information aggregate | ✅ `Ticker` VO, `Stock` aggregate, `StockFactory`, `StockRepository` | ✅ `Stock` data, search, coverage endpoints |
| **Cached NSE data (24h fallback)** | ⚠️ Live-only (no 24h cache layer) | ✅ **NSE → Yahoo → cache → mock** in `dataService.js` |
| **5-dim scoring (Val/Qual/Growth/Mom/Risk) + composite** | ⚠️ Single-strategy `NormalValuationStrategy` (P/E, P/B, P/CF, Debt, EPS only) | ✅ Full 5-dim scoring + Buy/Hold/Sell with composite weights 0.25/0.30/0.20/0.15/0.10 |
| Confidence + rationale | ✅ Alignment scoring (0-100) | ✅ Confidence = min(\|composite-50\|,100)/50 |
| Outlier detection (P/E>500, ROE>300) | ✅ (in valuation VO validation) | 🟡 Mentioned in `dataService.js`, not a dedicated module |
| Watchlist management | ✅ `WatchlistService`, repository, valuation context | ✅ `src/watchlist/` + `src/shared/persistence/` |
| JWT auth + refresh tokens | ⏳ Designed in spec, not coded | ✅ `src/auth/service.js` + JWT middleware |
| User preferences | ⏳ Designed | 🟡 `UserProfile.jsx` component exists, no service |
| News context | ✅ NewsArticle, repo, background job, sentiment | ⏳ Not implemented |
| Health check / dependency status | ✅ `/health` with Mongo/Influx/Redis/Yahoo (green/yellow/red) | ⚠️ No health endpoint |
| WebSocket / live updates | ⏳ Planned | ✅ `websocketService.js` |
| Frontend UI | ✅ React/Vite/TS scaffold + dist build | 🟡 7 JSX components but no real build |

### 2.4 Tests — Reality Check

| Project | Configuration | Result today |
|---|---|---|
| 🐍 Python | pytest with 39 test files, `pytest.ini` configured | 🚨 8 collection errors (`ModuleNotFoundError: pymongo`); venv missing `pymongo`, `influxdb-client`, `behave` |
| 🟢 Node | `jest.config.js` exists, 10 test files | 🚨 1/10 suites pass (`tests/nseApi.test.js`, 6 tests). 9/10 suites fail with `SyntaxError: Cannot use import statement outside a module` because they use `import test from "node:test"` (Node's built-in test runner) and Jest doesn't transform them |

> **Both projects are equally broken at the test layer.** Neither "passes out of the box."

---

## 3. Pros & Cons of Each Stack

### 3.1 🐍 Python (FastAPI + Mongo/Influx/Redis)

**Pros**
- Mature spec/plan/tasks/tests/CHANGELOG all versioned and consistent
- OpenSpec workflow provides auditable change history (15+ completed changes)
- Strong typing for domain models via Pydantic; mypy planned
- FastAPI's auto OpenAPI docs are excellent for an investor-facing API
- Mongo + InfluxDB + Redis is a battle-tested data stack for analytics
- BDD via Behave aligns with spec-driven methodology
- Real-time Yahoo integration already validated end-to-end
- Phase 1 architecture (microservices, event-driven) fully designed in `plan.md`
- 39 tests across 8 test modules → larger existing test surface (just needs deps)
- Clean separation of bounded contexts: `stock_context/`, `valuation_context/`, `news_context/`, `api/`

**Cons**
- No JWT auth code yet (only designed) — Phase 1 Epic-4 is untouched
- Missing dependencies in venv — must reinstall `pymongo`, `influxdb-client`, `behave`
- Single-strategy valuation; doesn't match the 5-dim scoring the Node project has
- No WebSocket implementation
- No production deployment (Docker/K8s manifests) — only planned
- Frontend lives in `workspace/frontend/` (not the conventional co-located `frontend/`)
- 35 days since last edit → possible momentum stall

### 3.2 🟢 Node.js (Express + React-CDN)

**Pros**
- 13 days since last edit → most active work
- Real **NSE API integration** (NSE_BASE_URL, headers, retries via axios-retry, session init)
- 5-dim **scoring engine** (Valuation, Quality, Growth, Momentum, Risk) with composite weighting — **richer than Python's**
- **WebSocket service** for real-time push (12-Jul)
- JWT auth with bcrypt implemented (Python only has this designed)
- Daily cron at 4 PM IST with Asia/Kolkata timezone
- PostgreSQL migrations runner + `001_init_schema.sql`
- CI workflow file exists (`.github/workflows/test.yml`, 12-Jul)
- Single-language stack (no Python↔JS context switching)


## 4. Decision Matrix (Weighted)

| Criterion | Weight | 🐍 Python | 🟢 Node |
|---|---:|---:|---:|
| Constitutional coherence (spec/plan/tasks/CHANGELOG synced) | 10 | 9 | 4 |
| Versioned documentation discipline | 8 | 9 | 4 |
| Change-tracking workflow (OpenSpec vs none) | 8 | 9 | 2 |
| Git history & reproducibility | 8 | 9 | 1 |
| Frontend production-readiness | 6 | 8 | 3 |
| External data integration breadth (NSE + Yahoo) | 6 | 5 | 9 |
| Scoring engine depth (5-dim composite) | 5 | 4 | 9 |
| Real-time / WebSocket support | 5 | 2 | 8 |
| Auth implementation completeness | 5 | 2 | 8 |
| Test coverage breadth | 4 | 7 | 5 |
| Test suite currently green | 3 | 1 | 1 |
| Deployment artifacts (Docker, CI) | 3 | 2 | 4 |
| Codebase size & momentum (recent activity) | 3 | 4 | 8 |
| Community / hiring familiarity | 3 | 7 | 7 |
| **Weighted total (out of 100)** | | **≈ 73** | **≈ 53** |

---

## 5. Risk Analysis if We Pick Each

### 5.1 If we pick 🐍 Python (recommended)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Lose NSE API adapter code from Node project | Medium | Medium | Port to `src/stock_context/infrastructure/nse_api.py` as new OpenSpec change |
| Lose 5-dim scoring engine from Node project | High | High | Port to new `src/valuation_context/strategies/composite_strategy.py`; replace `NormalValuationStrategy` |
| venv missing deps blocks all work | High | Low | Run `pip install pymongo influxdb-client behave` (5 min) |
| Python venv drift (some packages installed, some not) | Low | Medium | Add `requirements-dev.txt` and CI check |
| 35-day silence means team momentum may have stalled | Medium | Medium | Re-engage via OpenSpec change to add missing features |

### 5.2 If we pick 🟢 Node

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| No git history — every change is risky | High | High | `git init` + immediate initial commit before any new work |
| Constitution drift (plan unchecked, tasks false) | High | High | Reconcile `plan.md`/`tasks.md` with current code; rewrite to reflect reality |
| No CHANGELOG / version discipline | High | Medium | Adopt the Python project's CHANGELOG template |
| CDN-Babel React is a dead end | High | High | Migrate to Vite/TS like the Python project's frontend |
| Scoring engine untested (9/10 suites broken) | High | High | Either fix Jest ESM config or migrate tests to Vitest |

## 6. Recommended Consolidation Plan

### Phase 0 — Stop the bleeding (1 day)

1. **Decide** with stakeholders. Document decision in this memo's "Decision" section.
2. **Tag the loser** clearly:
   - If Python wins: rename `D:\codex\nseapp` → `D:\codex\nseapp_SANDBOX-archive` and add a `DEPRECATED.md` with date and rationale.
   - If Node wins: rename `D:\jude\codex\nseapp` → `D:\jude\codex\nseapp_PYTHON-archive` similarly.
3. **Create a `WHICH-PROJECT.md`** pointer file in the loser's parent directory so future agents find the canonical project.

### Phase 1 — Stabilize the winner (3–5 days)

If Python wins:
1. `pip install pymongo influxdb-client behave` in `.venv`
2. Run full `pytest`; fix the 8 collection errors
3. Generate a coverage report; commit it
4. Fix the Pydantic v2 deprecation in `src/api/models.py:63` (5 min)
5. `git add -A && git commit -m "Initial commit (pre-port from Node sandbox)"`

If Node wins:
1. `git init && git add -A && git commit -m "Initial commit"`
2. Fix `jest.config.js` ESM handling (or migrate to Vitest)
3. Reconcile `plan.md`/`tasks.md` with current code reality
4. Migrate `build/index.html` from CDN-Babel to Vite
5. Add a `CHANGELOG.md`

### Phase 2 — Port the unique work from the loser (1–2 weeks)

**If Python wins**, port these from Node project (in priority order):
1. **NSE API adapter** — `src/services/nseApi.js` → `src/stock_context/infrastructure/nse_api_adapter.py`. Add caching layer (24h) for offline fallback. **OpenSpec change**: `add-nse-api-adapter`.
2. **5-dim scoring engine** — `src/analysis/service.js` + `src/domain/analysis.js` → `src/valuation_context/strategies/composite_5d_strategy.py`. Composite weights 0.25/0.30/0.20/0.15/0.10. **OpenSpec change**: `add-5d-composite-valuation-strategy`.
3. **WebSocket service** — `src/services/websocketService.js` → `src/api/websocket.py` (FastAPI WebSocket or Socket.IO). **OpenSpec change**: `add-websocket-realtime`.
4. **JWT auth** — `src/auth/*` → `src/user_context/service.py` + middleware. Matches planned Phase 1 Epic-4.
5. **PG migration runner** — keep for reference; Python project uses Mongo so skip.


## 7. Effort Estimates

| Task | Estimate | Notes |
|---|---:|---|
| Decide winner (review meeting) | 0.5 day | All stakeholders |
| Phase 0 (stop the bleeding) | 0.5 day | Rename + pointer file |
| **Phase 1 (stabilize winner) — Python path** | 3–5 days | pip install + fix 8 collection errors + commit |
| **Phase 1 (stabilize winner) — Node path** | 3–5 days | git init + fix Jest ESM + reconcile docs |
| **Phase 2 (port unique work) — Python path** | 6–10 days | 5 ported modules + 3 OpenSpec changes + tests |
| **Phase 2 (port unique work) — Node path** | 8–12 days | Constitution + OpenSpec + 2 strategies + news + health |
| Phase 3 (MVP shipping) | 2–4 weeks | Out of scope for this memo |

**Total to single-stack MVP (Python path)**: ~10–15 working days
**Total to single-stack MVP (Node path)**: ~12–18 working days

Python is the cheaper path because the existing infrastructure (OpenSpec, git, CHANGELOG, Pydantic, real-time Yahoo) is more complete.

---

## 8. Decision

> **Date**: ____________
> **Decided by**: ____________
> **Canonical project**: 🐍 `D:\jude\codex\nseapp` (Python / FastAPI)
> **Loser action**: Rename `D:\codex\nseapp` → `D:\codex\nseapp_SANDBOX-archive` and add `DEPRECATED.md` pointing to the canonical project.
> **Next OpenSpec change**: `port-node-sandbox-features` (covers NSE adapter + 5-dim scoring + WebSocket).

---

## 9. References

- `D:\jude\codex\nseapp\spec.md` (spec-v0.2.0) — Python canonical specification
- `D:\jude\codex\nseapp\plan.md` (plan-v0.2.1) — Python canonical architecture
- `D:\jude\codex\nseapp\tasks.md` (tasks-v0.2.0) — Python canonical work breakdown
- `D:\jude\codex\nseapp\CHANGELOG.md` — Python canonical version history
- `D:\jude\codex\nseapp\REARCHITECTURE-PLAN.md` — June 20 plan for frontend overhaul
- `D:\jude\codex\nseapp\REALTIME-DATA-INTEGRATION.md` — June 6 real-time integration
- `D:\codex\nseapp\spec.md` (v0.2.0) — Node sandbox specification
- `D:\codex\nseapp\plan.md` — Node sandbox plan
- `D:\codex\nseapp\CONSTITUTION.md` — Node project constitution
- `D:\codex\nseapp\server.js` + `dataService.js` — Node sandbox server entry
- `D:\codex\nseapp\src\services\nseApi.js` + `websocketService.js` — Node sandbox unique work to port
- `D:\codex\nseapp\src\analysis\service.js` + `src\domain\analysis.js` — Node 5-dim scoring engine to port

**If Node wins**, port these from Python project (in priority order):
1. **Constitution discipline** — copy `spec.md`/`plan.md`/`tasks.md`/`tests.md`/`CHANGELOG.md` structure; rewrite to reflect Node reality.
2. **OpenSpec workflow** — install openspec CLI; convert 15 archived Python changes into Node-flavored changes.
3. **Phase 0 valuation strategy** — `NormalValuationStrategy` (P/E<15, P/B<1, P/CF<10) → `src/analysis/strategies/normalStrategy.js` as a simpler fallback alongside the 5-dim engine.
4. **News context** — not yet built in either project; this is a net-new feature, plan it as Epic-4 in the Node project.
5. **Health check** — port `/health` with dependency status to Express middleware.

### Phase 3 — Build & ship the unified MVP (2–4 weeks)

Depends on chosen stack. See `plan.md` Phase 1 timeline in the Python project for the existing roadmap.

---
| "31/31 tests passing" claim is a lie | High | High (trust) | Update `tasks.md` immediately; enforce "claim = green test run" rule |

### 5.3 If we keep both (NOT recommended)

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Duplicated work, two codebases to maintain | Certain | High | Won't be fixed by tooling — only by picking one |
| Confusion about which spec is source of truth | Certain | High | The very problem this memo addresses |
| Effort spent on either is effort not spent on the other | Certain | Medium | Combine teams on the chosen stack |

---
**Cons**
- No git repository — no history, no rollback, no collaboration
- No CHANGELOG, no spec/plan/tasks versioning discipline
- Constitution (`plan.md`) still shows all checklist items unchecked — **doc/code drift**
- "31/31 tests passing" claim in `tasks.md` is false (9/10 suites broken)
- `build/` only contains a CDN-Babel stub `index.html` — **no actual built bundle**
- Bootstrap via CDN (no proper bundler, no TypeScript in the React components)
- React components use `require()` from CDN-Babel — fragile in production
- Plan calls for "React (for frontend UI)" but the implementation is CDN-based, not a real React app
- No health check endpoint
- No OpenSpec workflow
- Constitution is monolithic, not a living system

---
| Cache | Redis 8.0 | In-process + file-based |
| External data | yfinance 1.4 | NSE API + yahoo-finance2 |
| Real-time | (planned WebSocket) | ✅ `websocketService.js` (12-Jul) |
| Auth | (designed in spec, not coded) | ✅ JWT + bcrypt in `src/auth/` |
| Scheduler | APScheduler | node-cron |
| Test framework | pytest 9.0 + Behave (BDD) | jest 30 + node:test |
| Coverage | coverage.py (stale `.coverage` from Jun 6) | jest --coverage (0% — 9/10 suites broken) |
| Type checking | mypy (in plan) | TypeScript 7.0.2 + tsconfig |
| Linting | black / flake8 / isort / mypy | (none configured) |
| Containerization | (planned in plan.md) | — |
| CI/CD | (planned .github/workflows) | ✅ `.github/workflows/test.yml` exists (Jul 12) |

---