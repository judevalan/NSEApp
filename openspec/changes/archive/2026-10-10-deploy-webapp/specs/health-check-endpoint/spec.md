## ADDED Requirements

### Requirement: GET /health/ready is a readiness probe for orchestrators

The system SHALL provide `GET /health/ready` that returns HTTP 200 only when the
application can serve requests, and HTTP 503 when a critical dependency is unusable. It
MUST be distinct from `/health`, which remains an always-200 liveness probe. In Phase 0,
the ticker catalog and demo-mode paths are always serviceable, so readiness MUST report
ready when MongoDB, Redis, and InfluxDB are absent.

#### Scenario: Readiness is 200 when optional stores are absent

- **WHEN** `GET /health/ready` is requested with no MongoDB, Redis, or InfluxDB configured
- **THEN** the response status is `200 OK`
- **THEN** the body reports a ready state

#### Scenario: Readiness is 503 when a critical dependency is unusable

- **WHEN** a dependency designated critical for serving is unreachable
- **THEN** `GET /health/ready` returns `503 Service Unavailable`
- **THEN** the body names the unavailable dependency

#### Scenario: Liveness remains independent of readiness

- **WHEN** `GET /health/ready` would return 503
- **THEN** `GET /health` still returns `200 OK`

### Requirement: Health surface exposes build metadata

The health response SHALL include non-secret build metadata: application version, the
deployed commit identifier, and the build timestamp when provided by the environment.
Fields that are not provided MUST be omitted or reported as unknown rather than
fabricated.

#### Scenario: Build metadata is reported when injected

- **WHEN** the application runs with version, commit, and build-time variables set
- **THEN** the health response includes those values
- **THEN** none of the values is a secret or credential

#### Scenario: Missing build metadata does not break health

- **WHEN** the build metadata variables are unset
- **THEN** `GET /health` still returns `200 OK`
- **THEN** the response remains valid without the optional metadata fields
