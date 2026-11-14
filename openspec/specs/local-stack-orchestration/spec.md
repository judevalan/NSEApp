# local-stack-orchestration Specification

## Purpose
Defines the one-command local runtime for NSEApp via `docker-compose`: the API, the
served frontend, and the backing data stores, with health-gated startup ordering and
named volumes so state survives restarts.

## Requirements

### Requirement: One command starts the full local stack

The repository SHALL provide a `docker-compose.yml` that starts the backend API, the
served frontend, and the backing stores (MongoDB and Redis, with InfluxDB optional). A
single documented command MUST bring the entire stack up, and the API MUST become
reachable at a documented host port once its dependencies are ready.

#### Scenario: Single command brings the stack up

- **WHEN** the documented compose command is run on a clean machine
- **THEN** the api, web, mongo, and redis services start
- **THEN** `GET /health` on the exposed API port returns HTTP 200

#### Scenario: Optional InfluxDB can be enabled without editing code

- **WHEN** the optional InfluxDB service is enabled in compose
- **THEN** the API starts with the corresponding `INFLUXDB_*` variables set
- **THEN** the application does not require code changes to use it

### Requirement: Service startup is health-gated

The compose stack SHALL express dependency ordering so that the API and web services
start only after their required dependencies are healthy, using healthchecks rather than
fixed sleeps. The application MUST tolerate a backing store that is still starting.

#### Scenario: API waits for its data stores

- **WHEN** the stack is started and MongoDB/Redis are still initializing
- **THEN** the API container is not reported ready until those services pass their healthchecks

#### Scenario: No fixed sleeps are used for ordering

- **WHEN** the compose file is inspected
- **THEN** service ordering uses `depends_on` with health conditions
- **THEN** it does not rely solely on long fixed delays

### Requirement: State persists across stack restarts

Data stores SHALL use named volumes so that data survives `docker compose down` and is
only removed when volumes are explicitly deleted. The API and web services MUST NOT be
the source of truth for persistent state.

#### Scenario: Data survives a restart

- **WHEN** the stack is stopped and started again without removing volumes
- **THEN** previously seeded catalog data for MongoDB is still present

#### Scenario: Volumes can be reset deliberately

- **WHEN** the stack is brought down with volume removal
- **THEN** the stores start empty on the next run