## MODIFIED Requirements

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
