## ADDED Requirements

### Requirement: GET /api/market/indices returns market benchmarks

The endpoint `GET /api/market/indices` SHALL return HTTP 200 with a JSON body conforming to the `MarketIndicesResponse` Pydantic model. The response MUST include the top-level keys `indices` (list of `MarketIndex`) and `as_of` (ISO-8601 timestamp). The `warnings` key MAY be present and, if so, MUST be a JSON array of human-readable strings, each naming a per-benchmark failure. When a benchmark quote cannot be fetched, it MUST be omitted from the `indices` list and a warning MUST be added rather than returning a 5xx status. The endpoint MUST support demo mode (`NSEAPP_MODE=demo`) serving deterministic static data with `source: "demo"` and zero network calls. The `MarketIndex` model MUST carry the fields `symbol`, `name`, `value`, `previous_close`, `change`, `change_pct`, `currency`, `as_of`, and `source`. Numeric fields that are unavailable MUST serialise as `null`, not `0`.

#### Scenario: Live mode returns benchmarks with warnings on per-benchmark failure

- **WHEN** `GET /api/market/indices` is requested with `NSEAPP_MODE=live` and Yahoo Finance chart metadata is partially available (e.g. NIFTY 50 returns a price but NIFTY BANK fails)
- **THEN** the response status is `200 OK`
- **THEN** the `indices` list contains only the benchmarks with successfully fetched quotes
- **THEN** the `warnings` array lists each benchmark that failed, e.g. `["Index ^NSEBANK (NIFTY BANK): quote had no price data"]`
- **THEN** no 5xx status is returned; the endpoint never returns 503 or any other 5xx code for partial data

#### Scenario: Demo mode returns static benchmarks

- **WHEN** `GET /api/market/indices` is requested with `NSEAPP_MODE=demo`
- **THEN** the response status is `200 OK`
- **THEN** the `indices` list contains exactly four `MarketIndex` objects with `source: "demo"`
- **THEN** `as_of` is an ISO-8601 timestamp reflecting the demo generation time
- **THEN** `warnings` is an empty array `[]`
- **THEN** no network calls are made (the client must not reach Yahoo Finance)

#### Scenario: MarketIndex fields and null serialisation

- **WHEN** a `MarketIndex` is serialised to JSON and a field such as `value` or `change_pct` is `None`
- **THEN** the JSON output contains `null` for that key, not `0`
- **THEN** the `MarketIndicesResponse` serialises `warnings` as a JSON array (possibly empty), never `null` or absent
