# rest-api-endpoint Specification

## Purpose
Defines the public HTTP surface of NSEApp: unified stock responses for
`GET /api/stocks/{ticker}`, an offline-first ticker list and search service backed by a
seeded catalog (no MongoDB or network required), and per-dependency health reporting.
Responses expose stock, metrics, valuation, news, data freshness, and warnings in a
stable, importable Pydantic contract.
## Requirements

### Requirement: GET /api/stocks/{ticker} returns a unified stock response

The endpoint `GET /api/stocks/{ticker}` SHALL return HTTP 200 with a JSON body that conforms
to the `StockResponse` Pydantic model. The response MUST include the following top-level keys:
`stock`, `metrics`, `valuation`, `news`, `data_freshness`, and `warnings`. The `ticker` path
parameter MUST be treated as case-insensitive; the implementation MUST convert it to uppercase
internally before passing it to `StockQueryService`. When no `exchange` query parameter is
provided, NSE MUST be assumed as the default exchange.

The `valuation` object MUST conform to the expanded `ValuationData` model and MUST include:
`score`, `reason`, `confidence`, `intrinsic_value`, `intrinsic_low`, `intrinsic_high`,
`upside_pct`, `composite_score`, `contributions`, `method_weights`, `peer_percentiles`,
`data_coverage`, and `dcf_assumptions`. All numeric fields MUST be nullable, and a `None`
MUST serialise as JSON `null` rather than `0`; a missing intrinsic value MUST NOT be
serialised as `0`. The `contributions` array MUST serialise each contribution's signal name,
raw value, normalised score, base weight, availability flag, effective weight, and weighted
contribution. The `stock` object MUST include `industry` in addition to `sector` when the
industry is known.

The existing optional `?include` filter SHALL continue to support `valuation`; requesting
`valuation` MUST return the enriched block, and omitting it MUST return `null` for that key
without affecting the others.

#### Scenario: Happy-path 200 with all fields present

- WHEN `GET /api/stocks/sbin` is requested (lowercase ticker)
- THEN the response status is `200 OK`
- THEN the JSON body contains keys `stock`, `metrics`, `valuation`, `news`,
  `data_freshness`, and `warnings`
- THEN `body["stock"]["ticker"]` equals `"SBIN"` (uppercased)
- THEN the response `Content-Type` header is `application/json`

#### Scenario: Ticker is normalised to uppercase regardless of input casing

- WHEN `GET /api/stocks/TcS` is requested
- THEN the service is called with `"TCS"` (not `"TcS"`)
- THEN `body["stock"]["ticker"]` equals `"TCS"`

#### Scenario: Default exchange is NSE when not specified

- WHEN `GET /api/stocks/INFY` is requested with no `exchange` query parameter
- THEN the stock is looked up against the NSE exchange
- THEN `body["stock"]["exchange"]` equals `"NSE"` (or the equivalent domain value)

#### Scenario: Response body conforms to StockResponse schema

- WHEN `GET /api/stocks/RELIANCE` returns HTTP 200
- THEN the response body validates successfully against the `StockResponse` Pydantic model
- THEN no extra undocumented keys are present at the top level of the response

#### Scenario: Valuation block carries intrinsic value and weighting

- WHEN `GET /api/stocks/RELIANCE?include=valuation` returns HTTP 200
- THEN `body["valuation"]` contains `intrinsic_value`, `intrinsic_low`, `intrinsic_high`,
  `upside_pct`, `composite_score`, `contributions`, `method_weights`, `peer_percentiles`,
  `data_coverage`, and `dcf_assumptions`
- THEN `body["valuation"]["contributions"]` is an array whose entries each carry a signal
  name, an effective weight, and a weighted contribution

#### Scenario: Unavailable intrinsic value serialises as null, not zero

- WHEN no intrinsic value method produced a value for the requested ticker
- THEN `body["valuation"]["intrinsic_value"]` is `null`
- THEN `body["valuation"]["upside_pct"]` is `null`
- THEN neither field is `0`

#### Scenario: Industry is reported alongside sector

- WHEN `GET /api/stocks/TCS` returns HTTP 200 and the industry is known
- THEN `body["stock"]` includes an `industry` key
- THEN the `industry` value is a non-empty string

#### Scenario: Unknown industry serialises as null

- WHEN the requested ticker has no industry on record
- THEN `body["stock"]["industry"]` is `null`
- THEN the response is still `200 OK`

### Requirement: GET /api/stocks/{ticker} returns 404 for unknown tickers

When `StockQueryService.query` raises `StockNotFoundError`, the REST endpoint MUST translate
that domain exception into an HTTP 404 response. The JSON body MUST be
`{"detail": "Ticker '<TICKER>' not found"}` where `<TICKER>` is the uppercased ticker symbol.
No stack trace or internal error detail MUST be exposed in the response body.

#### Scenario: Unknown ticker yields HTTP 404

- WHEN `GET /api/stocks/FAKECO` is requested and the ticker does not exist
- THEN the response status is `404 Not Found`
- THEN `body["detail"]` equals `"Ticker 'FAKECO' not found"`

#### Scenario: 404 body contains no stack trace or internal error information

- WHEN a 404 response is returned
- THEN the JSON body has exactly one key: `"detail"`
- THEN the value of `"detail"` does not contain Python traceback text

#### Scenario: StockNotFoundError is the only trigger for 404

- WHEN `StockQueryService.query` raises any exception other than `StockNotFoundError`
- THEN the response status is NOT `404`
- THEN a `500` (or appropriate non-404 error) is returned instead

### Requirement: GET /api/stocks/{ticker} supports optional ?include filter

The endpoint MUST accept an optional `include` query parameter as a comma-separated list of section names. Valid section names are `metrics`, `valuation`, and `news`. When `include` is omitted, all three sections MUST be returned. When a section name is absent from the `include` value, the corresponding field in the response MUST be `null` (for `metrics` and `valuation`) or `[]` (for `news`). Unknown section names in `include` MUST be silently ignored.

#### Scenario: ?include=valuation returns only valuation; others are null/empty

- WHEN `GET /api/stocks/TCS?include=valuation` is requested
- THEN `body["valuation"]` is a non-null object
- THEN `body["metrics"]` is `null`
- THEN `body["news"]` is `[]`

#### Scenario: Omitting include returns all three sections

- WHEN `GET /api/stocks/HDFCBANK` is requested with no `include` parameter
- THEN `body["metrics"]` is non-null
- THEN `body["valuation"]` is non-null (or null only if metrics are missing — see degradation requirement)
- THEN `body["news"]` is present (list, possibly empty)

#### Scenario: ?include=metrics,news returns metrics and news; valuation is null

- WHEN `GET /api/stocks/WIPRO?include=metrics,news` is requested
- THEN `body["metrics"]` is non-null
- THEN `body["news"]` is a list
- THEN `body["valuation"]` is `null`

#### Scenario: Unknown section names in include are ignored without error

- WHEN `GET /api/stocks/SBIN?include=valuation,unknown_section` is requested
- THEN the response status is `200`
- THEN `body["valuation"]` is non-null
- THEN no `422 Unprocessable Entity` or `400 Bad Request` is returned

### Requirement: GET /api/stocks/{ticker} returns partial response with warnings on degradation

The endpoint MUST return HTTP 200 when `StockQueryService.query` returns a result with `valuation=None` (due to `MetricsNotFoundError`). The `valuation` field in the JSON response MUST be `null`, and the `warnings` array MUST be non-empty, containing at least one human-readable string explaining the degradation. HTTP 503 or any 5xx status MUST NOT be returned for partial data scenarios.

#### Scenario: Partial valuation returns HTTP 200 with null valuation and non-empty warnings

- WHEN `StockQueryService.query` returns a result with `valuation=None` and at least one warning
- THEN the endpoint responds with `200 OK`
- THEN `body["valuation"]` is `null`
- THEN `body["warnings"]` is a non-empty array of strings

#### Scenario: warnings field is always an array (never null or absent)

- WHEN any `200` response is returned from the endpoint
- THEN `body["warnings"]` is a JSON array (possibly empty)
- THEN `body["warnings"]` is never `null` or missing from the response body

#### Scenario: Degraded response does not use 503 Service Unavailable

- WHEN valuation data is unavailable but the stock record exists
- THEN the response status code is `200`, not `503` or any other 5xx code

### Requirement: REST endpoint responds within 500ms

In demo mode, all data is served from in-memory repositories with no I/O. The endpoint MUST
complete and return a response within 500 milliseconds under normal demo-mode load. This
latency requirement is traceable to spec.md §7. The requirement applies to single sequential
requests; concurrent load testing is out of scope for Phase 0.

The valuation model introduced peer group resolution and market environment resolution,
which MUST NOT be allowed to breach this budget. Peer resolution MUST be served from the
per-sector/industry cache and MUST be bounded by a configured maximum peer count and a
configured resolution timeout; market environment resolution MUST be served from its TTL
cache. When either resolver exceeds its timeout, the endpoint MUST return the assessment
computed from whatever inputs resolved within the budget, together with a warning naming the
degraded input, rather than blocking the response or omitting it.

#### Scenario: Demo-mode response completes under 500ms

- WHEN `GET /api/stocks/BAJFINANCE` is requested in NSEAPP_MODE=demo
- THEN the wall-clock response time is less than 500 milliseconds
- THEN no external network calls are made (all data served from memory)

#### Scenario: Latency requirement is documented in spec.md §7

- WHEN spec.md §7 (Non-Functional Requirements) is reviewed
- THEN a latency threshold of 500ms (or stricter) is stated for the stock query endpoint
- THEN the requirement is explicitly scoped to demo / in-memory mode for Phase 0

#### Scenario: Peer resolution is served from cache

- WHEN two sequential requests in demo mode resolve the peer group for the same sector
- THEN the second request performs no peer resolution work
- THEN the second response is produced within the same latency budget

#### Scenario: Slow peer resolution degrades instead of blocking

- WHEN peer resolution exceeds the configured resolution timeout
- THEN the endpoint still returns HTTP 200
- THEN the assessment is computed from the resolved inputs only
- THEN the response `warnings` includes an entry naming the degraded peer data
- THEN the response is still returned within the 500 millisecond budget

### Requirement: GET /api/tickers returns a valid popular-tickers list

The endpoint `GET /api/tickers` SHALL return HTTP 200 with a JSON body conforming to a
defined `TickerListResponse` model containing `items` (list of `TickerSuggestion`),
`total`, `page`, `page_size`, and `total_pages`. It MUST work without MongoDB and without
any external API; the seeded catalog is the default source. It SHALL accept the optional
`q`, `sector`, `sort`, `page`, and `page_size` query parameters and resolve query matching,
filtering, sorting, and pagination server-side. The response model MUST be importable and
rendered as JSON without raising `ImportError`.

#### Scenario: Popular tickers list is returned without external services

- WHEN `GET /api/tickers` is requested with no dependencies (no MongoDB, no network)
- THEN the response status is `200 OK`
- THEN the JSON body contains `items`, `total`, `page`, `page_size`, and `total_pages`
- THEN `len(items)` equals `total` for the first page and `items` is non-empty

#### Scenario: Server-side query and sort are applied

- WHEN `GET /api/tickers?q=bank&sector=Finance&sort=ticker` is requested
- THEN every returned item matches `bank` and belongs to the `Finance` sector
- THEN the response is `200 OK`

#### Scenario: Header/footer module imports without error

- WHEN the module defining `TickerListResponse` and `TickerSuggestion` is imported
- THEN no `ImportError` is raised for the response models

### Requirement: GET /api/tickers/search returns suggestions from the catalog

The endpoint `GET /api/tickers/search?q=QUERY` SHALL return HTTP 200 with a JSON body
carrying a list of `TickerSuggestion` results (each with `ticker`, `company_name`,
`sector`, `source`, `exchange`). The search MUST be case-insensitive, MUST match ticker
symbol prefix OR company-name fragment, and MUST return results even when MongoDB is
unavailable (seeded catalog fallback). An empty `q` SHALL return popular tickers
alphabetically. It SHALL NOT raise `ImportError` or `500`.

#### Scenario: Symbol prefix and name-fragment searches return matches

- WHEN `GET /api/tickers/search?q=SB` and `GET /api/tickers/search?q=BANK` are requested with no MongoDB available
- THEN both responses are `200 OK`
- THEN each response body is a non-empty list of suggestion objects
- THEN suggestions include `SBIN` (and banks for the second query)

#### Scenario: Empty query returns popular tickers without error

- WHEN `GET /api/tickers/search?q=` is requested
- THEN the response is `200 OK` with a non-empty, alphabetically sorted list

### Requirement: GET /api/stocks/{ticker} reports data freshness for live data

When data is fetched live (`NSEAPP_MODE=live`), the `GET /api/stocks/{ticker}` response SHALL
include a `data_freshness` section conveying the metrics timestamp, the ticker's
`last_updated` timestamp, and the age of the metrics in minutes. When metrics are older than
the freshness threshold the response SHALL surface a warning while still returning HTTP 200.

#### Scenario: Live response includes data_freshness with age

- WHEN `GET /api/stocks/SBIN` returns metrics fetched from Yahoo Finance
- THEN the JSON body contains `data_freshness` with metrics age in minutes
- THEN the response status is `200 OK`

#### Scenario: Metrics freshness warning appears with a stale timestamp

- WHEN the fetched metrics timestamp is older than 5 minutes
- THEN the response includes a human-readable warning referencing the staleness
- THEN the response status remains `200 OK`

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
