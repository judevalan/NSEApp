# rest-api-endpoint Specification

## Purpose
Define the REST API endpoint `GET /api/stocks/{ticker}` that returns a unified stock response including stock data, metrics, valuation, and news. The endpoint SHALL support optional filtering via query parameters and SHALL handle graceful degradation with warnings when data is unavailable.

## ADDED Requirements
### Requirement: GET /api/stocks/{ticker} returns a unified stock response

The endpoint `GET /api/stocks/{ticker}` SHALL return HTTP 200 with a JSON body that conforms
to the `StockResponse` Pydantic model. The response MUST include the following top-level keys:
`stock`, `metrics`, `valuation`, `news`, `data_freshness`, and `warnings`. The `ticker` path
parameter MUST be treated as case-insensitive; the implementation MUST convert it to uppercase
internally before passing it to `StockQueryService`. When no `exchange` query parameter is
provided, NSE MUST be assumed as the default exchange.

#### Scenario: Happy-path 200 with all fields present

- WHEN `GET /api/stocks/sbin` is requested (lowercase ticker)
- THEN the response status is `200 OK`
- THEN the JSON body contains keys `stock`, `metrics`, `valuation`, `news`, `data_freshness`, and `warnings`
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

---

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

---

### Requirement: GET /api/stocks/{ticker} supports optional ?include filter

The endpoint MUST accept an optional `include` query parameter as a comma-separated list of
section names. Valid section names are `metrics`, `valuation`, and `news`. When `include` is
omitted, all three sections SHALL be returned. When a section name is absent from the `include`
value, the corresponding field in the response MUST be `null` (for `metrics` and `valuation`)
or `[]` (for `news`). Unknown section names in `include` MUST be silently ignored.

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

---

### Requirement: GET /api/stocks/{ticker} SHALL return partial response with warnings on degradation

The endpoint SHALL return HTTP 200 when `StockQueryService.query` returns a result with `valuation=None` (due to
`MetricsNotFoundError`). The `valuation` field in the JSON response MUST be `null`, and the `warnings` array MUST be non-empty,
containing at least one human-readable string explaining the degradation. HTTP 503 or any
5xx status MUST NOT be returned for partial data scenarios.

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

---

### Requirement: REST endpoint SHALL respond within 500ms

The endpoint SHALL complete and return a response within 500 milliseconds under normal demo-mode load.
This latency requirement is traceable to spec.md §7. The requirement applies to single
sequential requests; concurrent load testing is out of scope for Phase 0.

#### Scenario: Demo-mode response completes under 500ms

- WHEN `GET /api/stocks/BAJFINANCE` is requested in NSEAPP_MODE=demo
- THEN the wall-clock response time is less than 500 milliseconds
- THEN no external network calls are made (all data served from memory)

#### Scenario: Latency requirement is documented in spec.md §7

- WHEN spec.md §7 (Non-Functional Requirements) is reviewed
- THEN a latency threshold of 500ms (or stricter) is stated for the stock query endpoint
- THEN the requirement is explicitly scoped to demo / in-memory mode for Phase 0