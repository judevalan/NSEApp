# Capability: rest-api-endpoint

## ADDED Requirements

### Requirement: GET /api/tickers returns a valid popular-tickers list

The endpoint `GET /api/tickers` SHALL return HTTP 200 with a JSON body conforming to a
defined `TickerListResponse` model containing `items` (list of `TickerSuggestion`),
`total`, `page`, `page_size`, and `total_pages`. It MUST work without MongoDB and without
any external API; the seeded catalog is the default source. The response model MUST be
importable and rendered as JSON without raising `ImportError`.

#### Scenario: Popular tickers list is returned without external services

- **WHEN** `GET /api/tickers` is requested with no dependencies (no MongoDB, no network)
- **THEN** the response status is `200 OK`
- **THEN** the JSON body contains `items`, `total`, `page`, `page_size`, and `total_pages`
- **THEN** `len(items)` equals `total` for the first page and `items` is non-empty

#### Scenario: Header/footer module imports without error

- **WHEN** the module defining `TickerListResponse` and `TickerSuggestion` is imported
- **THEN** no `ImportError` is raised for the response models

### Requirement: GET /api/tickers/search returns suggestions from the catalog

The endpoint `GET /api/tickers/search?q=QUERY` SHALL return HTTP 200 with a JSON body
carrying a list of `TickerSuggestion` results (each with `ticker`, `company_name`,
`sector`, `source`, `exchange`). The search MUST be case-insensitive, MUST match ticker
symbol prefix OR company-name fragment, and MUST return results even when MongoDB is
unavailable (seeded catalog fallback). An empty `q` SHALL return popular tickers
alphabetically. It SHALL NOT raise `ImportError` or `500`.

#### Scenario: Symbol prefix and name-fragment searches return matches

- **WHEN** `GET /api/tickers/search?q=SB` and `GET /api/tickers/search?q=BANK` are
  requested with no MongoDB available
- **THEN** both responses are `200 OK`
- **THEN** each response body is a non-empty list of suggestion objects
- **THEN** suggestions include `SBIN` (and banks for the second query)

#### Scenario: Empty query returns popular tickers without error

- **WHEN** `GET /api/tickers/search?q=` is requested
- **THEN** the response is `200 OK` with a non-empty, alphabetically sorted list

### Requirement: GET /api/stocks/{ticker} reports data freshness for live data

When data is fetched live (NSEAPP_MODE=live), the `GET /api/stocks/{ticker}` response
SHALL include a `data_freshness` section conveying the metrics timestamp, the ticker's
`last_updated` timestamp, and the age of the metrics in minutes. When metrics are older
than the freshness threshold the response SHALL surface a warning while still returning
HTTP 200.

#### Scenario: Live response includes data_freshness with age

- **WHEN** `GET /api/stocks/SBIN` returns metrics fetched from Yahoo Finance
- **THEN** the JSON body contains `data_freshness` with metrics age in minutes
- **THEN** the response status is `200 OK`

#### Scenario: Metrics freshness warning appears with a stale timestamp

- **WHEN** the fetched metrics timestamp is older than 5 minutes
- **THEN** the response includes a human-readable warning referencing the staleness
- **THEN** the response status remains `200 OK`