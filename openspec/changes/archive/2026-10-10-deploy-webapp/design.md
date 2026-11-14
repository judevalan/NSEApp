# Design: Deployable Web Application

## Context

NSEApp currently runs as a local developer setup only:

- Backend: FastAPI app assembled in `main.py`, routes in `src/api/routes.py`,
  wired via `src/api/dependencies.py`; started with `uvicorn main:app --reload`.
- Frontend: a Vite + React 19 + TypeScript + Tailwind app under
  `workspace/frontend`, whose API client hardcodes `http://localhost:8000`
  (`workspace/frontend/src/services/api.ts:4`).
- Stores: MongoDB, InfluxDB, Redis referenced by plan.md §4.3/§9 but not required
  at startup; the ticker catalog is offline-first and works without them.
- No `.env` contract, no containers, no CI/CD, CORS is `*`.

The constitution (`plan.md` §4.3, §9) already anticipates "Containerized (Docker)"
deployment and names `MONGODB_URI`, `INFLUXDB_*`, `REDIS_URL`, `CACHE_TTL_SECONDS`,
and `METRICS_POLLING_INTERVAL_MINUTES`. This change makes that concrete.

Constraints:
- Phase 0 is a monolith (ADR-1) and must stay one deployable unit by default.
- Demo mode must keep working with zero external services.
- Domain and valuation code MUST NOT change; this is a packaging/ops change.

## Goals / Non-Goals

**Goals:**
- One repeatable command for a local, production-like full stack.
- One deployable artifact (or a documented pair) that can be hosted and reached by URL.
- A single documented environment contract shared by backend, frontend, and CI.
- Boot and serve successfully when optional stores are absent.
- Automated build/test/publish so a commit becomes a running web app.

**Non-Goals:**
- Microservice extraction, Kubernetes/manifests beyond a single documented target.
- Authentication/authorization, user accounts, or watchlists.
- Changing the valuation model, domain model, or REST response contracts.
- Multi-region, autoscaling policy tuning, or paid-observability integration.
- HTTPS/certificate management (delegated to the hosting platform).

## Decisions

### D1. Single-origin by default (SPA served by the backend), split-origin optional

The production frontend build is served as static assets by the backend
(`StaticFiles` + SPA fallback) so the deployed app is one origin and one artifact.
This removes CORS from the production path and matches ADR-1 (monolith).

- Alternative: host SPA on a CDN (Vercel/Netlify) and API separately. Rejected as
  the default because it doubles the deploy surface and reintroduces CORS, but kept
  as a supported mode via `VITE_API_BASE_URL` + configured `CORS_ALLOWED_ORIGINS`.
- Alternative: nginx container fronting both. Rejected as the default (extra moving
  part); available in the dev compose as a static `web` service.

### D2. Frontend API base URL is configuration, never hardcoded

`VITE_API_BASE_URL` is read at build time; an empty/`""` value means same-origin
(relative `/api/...`). A runtime override (`window.__NSEAPP_CONFIG__`, injected by a
small `/config.js`) allows the same built artifact to be repointed without a rebuild.
The hardcoded `http://localhost:8000` is removed.

### D3. Production runtime = uvicorn with multiple workers, non-root, `$PORT`

Backend runs behind `uvicorn` with `--workers` (platform-agnostic; no gunicorn
dependency added) binding `HOST`/`PORT` from the environment. Image is multi-stage
(`python:3.12-slim`), installs from pinned `requirements.txt`, drops to a non-root
user, and declares a `HEALTHCHECK` hitting `/health`.

- Alternative: gunicorn + UvicornWorker. Rejected to avoid a new dependency; can be
  revisited if a platform requires gunicorn semantics.

### D4. Configuration via a single `src/config.py` reading environment + `.env`

A small settings object reads all variables with safe defaults (mode=live,
host=0.0.0.0, port=8000, empty store URLs, empty allowed origins), loading `.env` via
the existing `python-dotenv`. Precedence: process env > `.env` > defaults. `.env.example`
is committed; `.env` is gitignored. No secrets are committed.

### D5. Optional dependencies degrade, they do not crash the app

Store clients are constructed lazily and failures are caught; endpoints that do not
need a store (ticker catalog, demo mode, health) continue to serve. This satisfies the
existing "works without MongoDB" spec and generalizes it to Redis/InfluxDB.

### D6. Liveness and readiness are separate paths

`GET /health` keeps its always-200 liveness contract (unchanged spec). A new
`GET /health/ready` returns 200 only when critical dependencies are usable and 503
otherwise, so container/orchestrator readiness checks gate traffic without poisoning
liveness. Build metadata (version, commit, build time) is exposed on `/health`.

### D7. CI/CD is GitHub Actions; deploy target is a Docker-capable host

CI runs lint/type-check/tests for both backend and frontend and builds both. CD builds
and pushes a versioned image (git SHA + optional semver tag) and deploys it. The
default target is a Docker-capable PaaS (a single container plus managed MongoDB/Redis);
provider-agnostic steps are used, with a thin manifest for the chosen host.

## Risks / Trade-offs

- [Serving SPA from the API couples frontend release to backend release] → Keep SPA as
  static assets loaded from disk so it can be swapped without a code deploy; split
  hosting remains supported via `VITE_API_BASE_URL`.
- [CORS change breaks an unknown external consumer relying on `*`] → Default allowed
  origins is same-origin only; document and provide `CORS_ALLOWED_ORIGINS` to re-open
  explicitly. This is called out as BREAKING.
- [Image size / cold start from `slim` + yfinance] → Multi-stage build and `.dockerignore`
  exclude caches and `node_modules`; measure and pin base digest if needed.
- [Optional-dependency degradation hides real outages] → Readiness probe and health
  `dependencies` breakdown keep outages visible; `red` status still reported.
- [InfluxDB/Redis not always available yet] → They are optional in Phase 0; compose
  includes Redis and optional Influx, and the app boots without them.
- [Provider lock-in] → Keep manifests thin and Docker-based; host choice is swappable.

## Migration Plan

1. Add `.env.example`, `src/config.py`, `.dockerignore`, backend `Dockerfile`.
2. Make `main.py` use `HOST`/`PORT`, configured CORS, and optional SPA static mount.
3. Add `GET /health/ready` and build metadata; keep `/health` unchanged.
4. Point frontend at `VITE_API_BASE_URL`; add SPA base handling; rebuild dist.
5. Add `docker-compose.yml` (api, web, mongo, redis, optional influx).
6. Add `.github/workflows/ci.yml` and `cd.yml` + deploy manifest.
7. Document the environment contract and runbook in README.

Rollback: deployment is image-tagged; redeploy the previous tag. The change adds no
migrations and no schema changes, so rollback is a redeploy with no data steps.

## Open Questions

- Which Docker-capable host is the first target (Render vs Railway vs Fly vs a cloud
  VM)? The design keeps this configurable; the first `cd.yml` should name one.
- Is a managed MongoDB/Redis assumed in production, or should Phase 0 production run
  the compose stack on a single VM? Affects whether the deploy manifest is one service
  or compose.
- Should `/health/ready` treat Redis/InfluxDB as critical or advisory? Default:
  advisory (non-critical) in Phase 0, since the catalog path survives without them.
