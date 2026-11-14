# deployment-configuration Specification

## Purpose
Defines the deployment contract for NSEApp: a single `.env.example` describing every
variable, one settings module (`src/config.py`) as the only reader of the environment,
explicit precedence (process environment over `.env` over defaults), CORS origins as
configuration rather than a wildcard default, and strict secrets hygiene.

## Requirements

### Requirement: Single documented environment contract

The system SHALL define every deployment variable in one committed `.env.example`
file, grouped by backend, frontend, and optional data stores. The example file MUST
list each variable with a non-secret placeholder and a comment naming its purpose and
allowed values. The application MUST read configuration through a single settings
module (`src/config.py`) so that no runtime component reads raw environment variables
ad hoc.

#### Scenario: Example contract is complete and non-secret

- **WHEN** `.env.example` is inspected
- **THEN** it contains `NSEAPP_MODE`, `HOST`, `PORT`, `CORS_ALLOWED_ORIGINS`, `MONGODB_URI`, `REDIS_URL`, and the `INFLUXDB_*` variables
- **THEN** no value in the file is a live credential or non-empty secret

#### Scenario: Settings module is the single source of configuration

- **WHEN** `src/config.py` is imported
- **THEN** it exposes the full set of deployment variables with typed defaults
- **THEN** importing it does not raise when variables are unset

### Requirement: Configuration precedence is environment over file over defaults

Configuration resolution SHALL apply process environment variables first, then values
from a local `.env` file if present, then built-in defaults. A missing `.env` file MUST
NOT cause an error. Defaults MUST be safe for local development: `NSEAPP_MODE=live`,
`HOST=0.0.0.0`, `PORT=8000`, empty store URLs, and empty allowed origins.

#### Scenario: Process environment wins over .env

- **WHEN** `.env` sets `PORT=8000` and the process environment sets `PORT=9000`
- **THEN** the resolved port is `9000`

#### Scenario: Defaults apply when nothing is set

- **WHEN** no environment variables and no `.env` file are present
- **THEN** the resolved settings report `NSEAPP_MODE=live`, `HOST=0.0.0.0`, and `PORT=8000`
- **THEN** the store URLs resolve to empty values without raising

### Requirement: Allowed CORS origins are configuration, not wildcard

The allowed CORS origins SHALL be read from `CORS_ALLOWED_ORIGINS` as a comma-separated
list. When it is empty, the default allowed origin MUST be same-origin only (no
wildcard). The value `*` MUST only be used when explicitly configured. The parsed list
MUST be applied to the application's CORS middleware.

#### Scenario: Empty configuration yields no wildcard origin

- **WHEN** `CORS_ALLOWED_ORIGINS` is unset
- **THEN** the application does not configure `allow_origins=["*"]`
- **THEN** cross-origin browser requests from arbitrary origins are not permitted

#### Scenario: Explicit origins are parsed and applied

- **WHEN** `CORS_ALLOWED_ORIGINS=https://app.example.com,https://staging.example.com` is set
- **THEN** the CORS middleware allows exactly those two origins
- **THEN** trailing whitespace around entries is trimmed

### Requirement: Secrets are never committed

The repository SHALL ignore the local `.env` file and any credential material via
`.gitignore`. The settings module MUST NOT log the values of secret variables such as
`MONGODB_URI`, `REDIS_URL`, or the InfluxDB token. Build metadata (version, commit,
build time) is non-secret and MAY be injected as environment variables by CI.

#### Scenario: .env is ignored by version control

- **WHEN** the repository ignore rules are inspected
- **THEN** `.env` is matched and would not be committed
- **THEN** `.env.example` is tracked

#### Scenario: Secret values are not written to logs at startup

- **WHEN** the application starts with a `MONGODB_URI` containing credentials
- **THEN** startup logs do not contain the credential-bearing URI