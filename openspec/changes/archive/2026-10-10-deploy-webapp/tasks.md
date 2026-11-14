# Tasks: Make NSEApp a Deployable Web Application

## 1. Configuration contract

- [x] 1.1 Create `.env.example` listing backend, frontend, and store variables (`NSEAPP_MODE`, `HOST`, `PORT`, `CORS_ALLOWED_ORIGINS`, `PUBLIC_BASE_URL`, `MONGODB_URI`, `REDIS_URL`, `INFLUXDB_URL`, `INFLUXDB_ORG`, `INFLUXDB_BUCKET`, `INFLUXDB_TOKEN`, `APP_VERSION`, `GIT_COMMIT`, `BUILD_TIME`, `VITE_API_BASE_URL`) with non-secret placeholders and comments
- [x] 1.2 Add `.env` to `.gitignore`; confirm `.env.example` remains tracked
- [x] 1.3 Create `src/config.py` exposing a settings object that reads env > `.env` (via `python-dotenv`) > defaults, with safe defaults (`live`, `0.0.0.0`, `8000`, empty store URLs, empty origins)
- [x] 1.4 Implement `CORS_ALLOWED_ORIGINS` parsing (comma-separated, trimmed, empty means same-origin only, never wildcard unless explicitly `*`)
- [x] 1.5 Ensure secret values (`MONGODB_URI`, `REDIS_URL`, Influx token) are never logged at startup
- [x] 1.6 Add unit tests for precedence, defaults, and origin parsing

## 2. Backend runtime and container

- [x] 2.1 Update `main.py` to read `HOST`/`PORT` from settings, apply configured CORS origins, and stop defaulting to `*`
- [x] 2.2 Keep the existing `--reload` developer flow working and document the production start command (uvicorn with `--workers`)
- [x] 2.3 Add `GET /health/ready` returning 200 when serviceable and 503 when a critical dependency is unusable; leave `GET /health` always-200
- [x] 2.4 Add non-secret build metadata (version, commit, build time) to the health surface, omitting fields that are unset
- [x] 2.5 Report deployed `version` and optional `PUBLIC_BASE_URL` in root/server metadata; never advertise localhost in production config
- [x] 2.6 Create multi-stage `Dockerfile` (slim Python base, pinned `requirements.txt`, non-root user, entrypoint honoring `HOST`/`PORT`)
- [x] 2.7 Create `.dockerignore` excluding `.venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `node_modules`, logs, and coverage artifacts
- [x] 2.8 Add a container `HEALTHCHECK` probing `GET /health` that does not fail when optional stores are absent

## 3. Frontend delivery

- [x] 3.1 Replace the hardcoded `http://localhost:8000` in `workspace/frontend/src/services/api.ts` with `VITE_API_BASE_URL` (empty = same-origin relative requests)
- [x] 3.2 Add a runtime config override (e.g. `/config.js` setting `window.__NSEAPP_CONFIG__`) so one built artifact can be repointed without a rebuild
- [x] 3.3 Ensure `vite build` emits a static production artifact with hashed JS/CSS assets
- [x] 3.4 Choose and implement SPA serving with deep-link fallback to `index.html` while keeping `/api/*` routed to the API and unknown API paths returning JSON 404
- [x] 3.5 Add static asset caching headers for hashed assets
- [x] 3.6 Verify a build with no `VITE_API_BASE_URL` works same-origin and a configured build targets the configured origin

## 4. Local full-stack orchestration

- [x] 4.1 Create `docker-compose.yml` with `api`, `web`, `mongo`, and `redis` services; keep InfluxDB optional (profile or commented section)
- [x] 4.2 Add healthchecks for `mongo`/`redis` and use `depends_on` health conditions for `api`/`web` (no fixed sleeps)
- [x] 4.3 Add named volumes for persistent store data and document deliberate reset
- [x] 4.4 Wire service environment from `.env` and expose documented host ports
- [ ] 4.5 Add a smoke check: `GET /health` returns 200 on the exposed API port after `compose up` (blocked: Docker not available in this environment)

## 5. Environment resilience

- [x] 5.1 Make store-backed repository wiring lazy in `src/api/dependencies.py` so absent/unreachable MongoDB, Redis, or InfluxDB does not raise at startup
- [x] 5.2 Read `MONGODB_URI`, `REDIS_URL`, and `INFLUXDB_*` via `src/config.py`; treat absent settings as not configured (no hardcoded localhost)
- [x] 5.3 Surface store failures as warnings or health dependency status instead of unhandled exceptions
- [x] 5.4 Add tests: startup with no stores configured; `GET /api/tickers` returns 200 without stores; unreachable Mongo does not crash startup

## 6. CI/CD and deployment

- [x] 6.1 Add `.github/workflows/ci.yml` running backend install + tests + lint/type-check and frontend install + lint + build on push/PR
- [x] 6.2 Ensure CI fails the change when any backend test or frontend build step fails
- [x] 6.3 Add `.github/workflows/cd.yml` that builds the backend image and publishes it tagged with the commit SHA (and a semantic version tag on releases)
- [x] 6.4 Add a deploy manifest/pipeline for the chosen Docker-capable host, consuming configuration from the environment contract with no committed secrets
- [ ] 6.5 Verify rollback by redeploying a previous image tag (blocked: requires a running registry/host)

## 7. Documentation and validation

- [x] 7.1 Update `README.md` with a deployment section: local full-stack command, environment contract, production start command, and hosted deployment steps
- [x] 7.2 Document the split-hosting option (CDN frontend + API) and required `VITE_API_BASE_URL` / `CORS_ALLOWED_ORIGINS`
- [x] 7.3 Run the backend test suite and frontend lint/build; confirm green
- [ ] 7.4 Perform an end-to-end smoke test against the composed stack: search a ticker, open a stock, check `/health` and `/health/ready` (blocked: Docker not available in this environment)
- [x] 7.5 Confirm no hardcoded `localhost` API base remains in frontend source and that CORS defaults are no longer wildcard
