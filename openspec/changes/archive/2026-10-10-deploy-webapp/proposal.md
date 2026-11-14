# Proposal: Make NSEApp a Deployable Web Application

## Why

NSEApp is a working FastAPI backend plus a Vite/React frontend, but nothing packages
or configures it as a product someone else can run. The frontend hardcodes
`http://localhost:8000` (`workspace/frontend/src/services/api.ts:4`), the backend is only
launched with `uvicorn main:app --reload` (`main.py:25`), CORS allows `*`
(`main.py:98`), there is no container image, no environment contract, no full-stack
run command, and no CI/CD. The next milestone is a **deployable web app**: one command
locally, and a repeatable path to a hosted URL.

## What Changes

- Package the backend as a production container (multi-stage `Dockerfile`, non-root
  user, pinned dependencies, `$PORT`, container `HEALTHCHECK`).
- Package the frontend as a production build served with SPA fallback and an
  environment-driven API base URL — remove the hardcoded `localhost` base URL.
- Add a full-stack local orchestration (`docker-compose`) that brings up web + api and
  the backing stores (MongoDB, Redis; InfluxDB optional) with one command.
- Define a deployment configuration contract: documented environment variables,
  `.env.example`, config precedence, allowed CORS origins from configuration, and mode
  selection.
- Make the runtime tolerate absent MongoDB/Redis/InfluxDB so the app boots and serves
  catalog-backed endpoints without them.
- Add a release pipeline: CI (lint, test, build) plus container publish and a deploy
  manifest/pipeline for a target host.
- Add a readiness probe and build metadata (version, commit, build time) to the health
  surface, keeping the existing liveness semantics.
- **BREAKING**: Production builds no longer default CORS to `*`; allowed origins come
  from configuration. The frontend must be built with a reachable API base URL.

## Capabilities

### New Capabilities
- `deployment-configuration`: The environment-variable contract, `.env.example`,
  config loading precedence, allowed-origins configuration, and secret handling that
  every runtime component reads from a single documented source.
- `backend-containerization`: The production backend image and runtime — multi-stage
  Dockerfile, non-root execution, pinned dependencies, `$PORT` binding, `.dockerignore`,
  and a container healthcheck.
- `web-ui-delivery`: The production frontend artifact and how it is served — build
  output, configurable API base URL, SPA routing fallback, same-origin API strategy, and
  static asset caching.
- `local-stack-orchestration`: The one-command local full stack (web, api, MongoDB,
  Redis, optional InfluxDB) with health-gated startup, volumes, and documented ports.
- `release-pipeline`: Continuous integration (lint, type-check, test, build) and the
  release path (versioned container images, deploy manifests/pipeline, environment
  promotion) that turns a commit into a running web app.

### Modified Capabilities
- `rest-api-endpoint`: CORS allowed origins are sourced from configuration instead of
  `*`, and the root/server metadata advertises the deployed version and base URL.
- `health-check-endpoint`: Adds an explicit readiness signal and build/commit metadata
  while preserving the always-`200` liveness contract.
- `api-dependency-injection`: Application boots and serves requests when MongoDB,
  Redis, or InfluxDB are not configured; connection endpoints are read from the
  environment.

## Impact

- **Backend**: `main.py`, `src/api/dependencies.py`, `src/api/health.py`, CORS config;
  new `Dockerfile`, `.dockerignore`, `docker-compose.yml`, `.env.example`.
- **Frontend**: `workspace/frontend/src/services/api.ts`, `vite.config.ts`,
  build output; a serving strategy (static host or served by the API container).
- **Ops**: new `.github/workflows/*` CI/CD, deploy manifests, and a documented
  environment contract.
- **Docs**: README/deployment runbook updates; no domain-model or valuation changes.
- **Compatibility**: default behavior changes for CORS and frontend API base URL;
  local `--reload` development flow remains available.
