# Capability: health-check-endpoint

**Constitution**: tasks.md Story-3.7, spec.md §8

---

## ADDED Requirements

### Requirement: GET /health returns overall status and per-dependency breakdown

`GET /health` SHALL always return HTTP 200 — the health endpoint itself MUST NOT return a
non-2xx status code regardless of the state of underlying dependencies. The JSON response body
MUST contain exactly the following top-level keys: `status`, `version`, and `dependencies`.
The `status` value MUST be one of the string literals `"green"`, `"yellow"`, or `"red"`:

- `"green"` — all dependencies are reachable and operating normally
- `"yellow"` — the system is operational but one or more dependencies are degraded or in
  demo/cache mode
- `"red"` — at least one critical dependency has failed and the system cannot serve requests

The `version` value MUST match the application version string (e.g. `"0.1.0"`).
The `dependencies` object MUST report the status of each monitored dependency.

#### Scenario: Health endpoint always returns HTTP 200

- WHEN `GET /health` is requested under any application state
- THEN the response status code is `200 OK`
- THEN the `Content-Type` header is `application/json`
- THEN the body contains the keys `status`, `version`, and `dependencies`

#### Scenario: Green status when all dependencies are healthy

- WHEN all monitored dependencies (mongodb, influxdb, redis, yahoo_finance) are reachable and operational
- THEN `body["status"]` equals `"green"`
- THEN each value in `body["dependencies"]` equals `"ok"`

#### Scenario: Red status when a critical dependency has failed

- WHEN a critical dependency (e.g. mongodb) is unreachable
- THEN `body["status"]` equals `"red"`
- THEN `body["dependencies"]["mongodb"]` equals `"unavailable"`

#### Scenario: Version matches the application version constant

- WHEN `GET /health` is requested
- THEN `body["version"]` equals `"0.1.0"` (or the current application version constant)
- THEN the value is a non-empty string

---

### Requirement: GET /health reports demo mode as yellow status

When the application is running in demo mode (`NSEAPP_MODE=demo`), the health endpoint MUST
report `status` as `"yellow"` to signal that real infrastructure is not active. The
`dependencies` object MUST include a `"demo_mode"` key with the value `"active"`. The
`dependencies` object MUST also include entries for `mongodb`, `influxdb`, `redis`, and
`yahoo_finance` so that operators can see the state of all expected infrastructure components
at a glance.

#### Scenario: Demo mode yields yellow status

- WHEN NSEAPP_MODE=demo and `GET /health` is requested
- THEN `body["status"]` equals `"yellow"`
- THEN `body["dependencies"]["demo_mode"]` equals `"active"`

#### Scenario: All four infrastructure dependencies are present in the response

- WHEN `GET /health` is requested in any mode
- THEN `body["dependencies"]` contains the key `"mongodb"`
- THEN `body["dependencies"]` contains the key `"influxdb"`
- THEN `body["dependencies"]` contains the key `"redis"`
- THEN `body["dependencies"]` contains the key `"yahoo_finance"`

#### Scenario: demo_mode key is absent when not in demo mode

- WHEN NSEAPP_MODE is set to a value other than `"demo"` (e.g. `"live"`)
- THEN `body["dependencies"]` does NOT contain the key `"demo_mode"`
- THEN `body["status"]` is `"green"` or `"red"` depending on real dependency reachability

---

### Requirement: GET /health dependency status values are human-readable strings

Every value in the `dependencies` object MUST be one of the following string literals:
`"ok"`, `"not_configured"`, `"degraded"`, or `"unavailable"`. In demo mode, all four
infrastructure dependencies (`mongodb`, `influxdb`, `redis`, `yahoo_finance`) MUST report
`"not_configured"` because no real connections are established. No numeric codes, booleans,
or `null` values are permitted as dependency status values.

#### Scenario: In demo mode all infrastructure deps report not_configured

- WHEN NSEAPP_MODE=demo and `GET /health` is requested
- THEN `body["dependencies"]["mongodb"]` equals `"not_configured"`
- THEN `body["dependencies"]["influxdb"]` equals `"not_configured"`
- THEN `body["dependencies"]["redis"]` equals `"not_configured"`
- THEN `body["dependencies"]["yahoo_finance"]` equals `"not_configured"`

#### Scenario: Dependency values are always strings from the allowed set

- WHEN `GET /health` is requested in any mode
- THEN every value in `body["dependencies"]` is one of: `"ok"`, `"not_configured"`, `"degraded"`, `"unavailable"`, or `"active"`
- THEN no value is `null`, `true`, `false`, or an integer

#### Scenario: ok is used only when a dependency is genuinely reachable

- WHEN a dependency connection check succeeds (e.g. a ping round-trip to MongoDB completes)
- THEN that dependency's value in `body["dependencies"]` is `"ok"`
- THEN the overall `body["status"]` is not `"red"`
