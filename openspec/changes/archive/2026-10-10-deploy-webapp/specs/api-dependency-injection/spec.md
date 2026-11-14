## ADDED Requirements

### Requirement: Application boots and serves when optional stores are absent

Dependency wiring SHALL construct store-backed repositories lazily and MUST NOT fail
application startup when MongoDB, Redis, or InfluxDB are absent or unreachable. The
ticker catalog, demo-mode wiring, and health endpoints MUST remain fully functional
without any external store, and any store failure MUST surface as a warning or a
dependency status rather than an unhandled startup exception.

#### Scenario: Startup succeeds with no stores configured

- **WHEN** the application starts with no MongoDB, Redis, or InfluxDB URLs configured
- **THEN** startup completes without raising
- **THEN** `GET /api/tickers` returns HTTP 200 from the seeded catalog

#### Scenario: Unreachable store does not crash startup

- **WHEN** a configured MongoDB URL is unreachable at startup
- **THEN** the application still starts
- **THEN** endpoints that do not require MongoDB continue to serve

#### Scenario: Store availability is observable

- **WHEN** a store is absent or unreachable
- **THEN** the health dependency breakdown reflects its state as `not_configured` or `unavailable`
- **THEN** no unhandled exception propagates to the client

### Requirement: Store connection settings come from the environment contract

Repository wiring SHALL read MongoDB, Redis, and InfluxDB connection settings from the
environment contract (`MONGODB_URI`, `REDIS_URL`, `INFLUXDB_URL`, `INFLUXDB_ORG`,
`INFLUXDB_BUCKET`) rather than from hardcoded localhost defaults in code. When a setting
is absent, the corresponding client MUST be treated as not configured.

#### Scenario: MongoDB URI is read from configuration

- **WHEN** `MONGODB_URI` is set to a reachable cluster URI
- **THEN** the wired repository uses that URI
- **THEN** no hardcoded `localhost` MongoDB address overrides it

#### Scenario: Absent Redis URL means no cache client

- **WHEN** `REDIS_URL` is unset
- **THEN** the application does not attempt to connect to a default localhost Redis
- **THEN** requests still succeed without caching
