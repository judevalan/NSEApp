## ADDED Requirements

### Requirement: GET /health probes configured dependencies with real checks

Dependency health MUST be determined by an actual probe rather than a constant.
A dependency that is not configured MUST be reported as `yellow`, not `green`.
Probes MUST use short timeouts so `/health` remains responsive.

#### Scenario: Configured MongoDB is reachable

- **WHEN** `MONGODB_URI` is set and the ping succeeds
- **THEN** `/health` reports `mongodb.status = "green"`

#### Scenario: Configured MongoDB is unreachable

- **WHEN** `MONGODB_URI` is set and the ping fails
- **THEN** `/health` reports `mongodb.status = "red"`
- **AND** the overall status is `red`

#### Scenario: Dependency is not configured

- **WHEN** Redis is not configured in the environment
- **THEN** `/health` reports `redis.status = "yellow"`
- **AND** readiness is not blocked unless Redis is listed in `READINESS_REQUIRED_DEPS`
