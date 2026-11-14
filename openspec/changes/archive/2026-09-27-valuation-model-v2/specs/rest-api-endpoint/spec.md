## MODIFIED Requirements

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

---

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
