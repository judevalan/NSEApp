# backend-containerization Specification

## Purpose
Defines how the FastAPI backend is packaged as a reproducible, non-root production
container image: a multi-stage build from pinned dependencies, runtime-only contents,
environment-provided bind address, and a liveness healthcheck that tolerates absent
optional data stores.

## Requirements

### Requirement: Backend is built as a reproducible production container image

The repository SHALL include a multi-stage `Dockerfile` that builds the FastAPI backend
from pinned dependencies in `requirements.txt` onto a slim Python base image. The final
image MUST contain only runtime dependencies and application code, MUST NOT include
`node_modules`, test caches, `.venv`, or `__pycache__`, and MUST be buildable without
network access beyond the declared package indexes.

#### Scenario: Image builds successfully from a clean checkout

- **WHEN** `docker build .` is run on a clean checkout
- **THEN** the build completes successfully
- **THEN** the resulting image starts the application without an import error

#### Scenario: Build context excludes development artifacts

- **WHEN** the `.dockerignore` is applied during the build
- **THEN** `.venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `node_modules`, and log files are excluded from the image

### Requirement: Container runs as a non-root user

The production image SHALL create and switch to a non-root user before the application
entrypoint executes. The container MUST NOT run the application as `root`.

#### Scenario: Process runs without root privileges

- **WHEN** the container is started
- **THEN** the application process user is not `root`
- **THEN** the application still reads its configuration and serves requests

### Requirement: Container binds the platform-provided port

The application MUST read `HOST` and `PORT` from the environment and bind to them at
startup, defaulting to `0.0.0.0:8000` when unset. The image MUST NOT hardcode a port in
its entrypoint in a way that ignores an injected `PORT`.

#### Scenario: Injected PORT is honored

- **WHEN** the container is started with `PORT=10000`
- **THEN** the server listens on port `10000`
- **THEN** `GET /health` responds on that port

#### Scenario: Default port applies when unset

- **WHEN** the container is started with no `PORT`
- **THEN** the server listens on port `8000`

### Requirement: Container declares a liveness healthcheck

The image SHALL declare a Docker `HEALTHCHECK` that probes `GET /health` and reports the
container healthy only when the endpoint returns HTTP 200. The healthcheck MUST NOT fail
merely because optional data stores are absent.

#### Scenario: Healthcheck passes for a healthy container

- **WHEN** the container is running and `GET /health` returns 200
- **THEN** the container health status is `healthy`

#### Scenario: Healthcheck does not fail on absent optional stores

- **WHEN** the container runs without MongoDB, Redis, or InfluxDB configured
- **THEN** `GET /health` still returns 200
- **THEN** the container health status is `healthy`