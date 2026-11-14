## ADDED Requirements

### Requirement: REST API applies configured CORS origins

The REST application SHALL configure CORS from `CORS_ALLOWED_ORIGINS` rather than
defaulting to a wildcard. When the variable is empty, no wildcard origin MUST be
configured, so that production deployments are same-origin by default. When origins are
configured, only those origins MUST be allowed. The existing `GET`-only method
restriction MUST be preserved unless explicitly widened by configuration.

#### Scenario: Wildcard is not the default

- **WHEN** the application starts with `CORS_ALLOWED_ORIGINS` unset
- **THEN** the CORS middleware is not configured with `allow_origins=["*"]`
- **THEN** API responses still serve same-origin requests

#### Scenario: Configured origins are enforced

- **WHEN** the application starts with `CORS_ALLOWED_ORIGINS=https://app.example.com`
- **THEN** a preflight request from `https://app.example.com` is allowed
- **THEN** a request from an unlisted origin is not granted CORS access

### Requirement: API exposes its base URL and version in server metadata

The application's root/server metadata SHALL report the deployed application version
and the public base URL when configured, so that clients and operators can discover the
running version. When a public base URL is not configured, the metadata MUST omit it
rather than emit a misleading value.

#### Scenario: Root metadata reports the running version

- **WHEN** `GET /` is requested
- **THEN** the response includes the application `version`
- **THEN** the version matches the value used by the health endpoint

#### Scenario: Public base URL is reported when configured

- **WHEN** a public base URL is configured in the environment
- **THEN** the root metadata includes that base URL
- **THEN** no localhost URL is advertised in production configuration
