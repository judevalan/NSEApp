# web-ui-delivery Specification

## Purpose
Defines how the built frontend is configured, built, and served in production: an API
base URL that comes from configuration (with a runtime override, never a hardcoded
host), a static production build with no Node.js runtime at serve time, and SPA
deep-link fallback that never shadows API routes and returns JSON 404 for unknown API
paths.

## Requirements

### Requirement: Frontend API base URL is configuration with no hardcoded host

The frontend SHALL derive its API base URL from configuration, not a hardcoded
`http://localhost:8000`. At build time it MUST read `VITE_API_BASE_URL`; when that value
is unset or empty, the client MUST use same-origin relative requests (for example
`/api/...`). The application MUST additionally support a runtime override so a single
built artifact can be repointed to a different API origin without a rebuild.

#### Scenario: Hardcoded localhost base URL is removed

- **WHEN** the frontend API client source is inspected
- **THEN** it does not contain a literal `http://localhost:8000`
- **THEN** the base URL comes from configuration

#### Scenario: Empty base URL produces same-origin requests

- **WHEN** the frontend is built with `VITE_API_BASE_URL` unset
- **THEN** requests are issued relative to the page origin (for example `GET /api/stocks/SBIN`)

#### Scenario: Configured base URL is used

- **WHEN** the frontend is built with `VITE_API_BASE_URL=https://api.example.com`
- **THEN** the client issues requests to `https://api.example.com/api/...`

#### Scenario: Runtime override repoints a built artifact

- **WHEN** a runtime configuration value sets the API base URL after the bundle is built
- **THEN** the client uses the runtime value for subsequent requests
- **THEN** no rebuild of the bundle is required

### Requirement: Production frontend build is a static artifact

The frontend SHALL produce a production build (`vite build`) that outputs static assets
(HTML, JS, CSS) to a distributable directory. The build MUST NOT require a Node.js
runtime at serve time, and static assets MUST be cacheable by content/filename.

#### Scenario: Production build emits static assets

- **WHEN** the frontend build command is run
- **THEN** it exits successfully and produces `index.html` plus hashed JS/CSS assets
- **THEN** no server process is required to render the application HTML

### Requirement: Served application supports SPA deep-link fallback

When the built frontend is served, unknown non-API paths SHALL return the SPA entry
document (`index.html`) so client-side routes and deep links resolve, while paths under
the API prefix MUST continue to reach the API and unknown API paths MUST return JSON
404 rather than the SPA document.

#### Scenario: Deep link returns the SPA entry document

- **WHEN** a browser requests a client-side route such as `/stock/TCS`
- **THEN** the response is the SPA `index.html`
- **THEN** the client application renders the route

#### Scenario: API paths are not shadowed by the SPA fallback

- **WHEN** `GET /api/stocks/SBIN` is requested
- **THEN** the request is handled by the API and returns a JSON body
- **THEN** the SPA `index.html` is not returned

#### Scenario: Unknown API path returns JSON 404

- **WHEN** `GET /api/does-not-exist` is requested
- **THEN** the response status is `404`
- **THEN** the response body is JSON, not the SPA document