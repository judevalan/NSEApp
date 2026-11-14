# Capability: ticker-catalog

## MODIFIED Requirements

### Requirement: TickerCatalog serves the seeded catalog without MongoDB

The ticker catalog SHALL be searchable and listable from the bundled seed catalog alone.
`TickerCatalog.search()` and the `/api/tickers` and `/api/tickers/search` endpoints MUST
return correct results when MongoDB is unavailable (connection refused or not
configured). MongoDB, when available, acts as a cache: seeded entries are upserted at
startup and search reads prefer the catalog for determinism.

#### Scenario: Search works with MongoDB unavailable

- **WHEN** `TickerCatalog.search("TCS")` is called and MongoDB cannot be reached
- **THEN** the seed catalog provides matches and no exception or error is raised
- **THEN** results include `TCS` with its company name

#### Scenario: List works with MongoDB unavailable

- **WHEN** `GET /api/tickers` is requested and MongoDB cannot be reached
- **THEN** the response is `200 OK` with items from the seed catalog
- **THEN** `total` is greater than zero

### Requirement: TickerCatalog search is deterministic and case-insensitive

Search results MUST be ranked deterministically: exact ticker match first, then ticker
prefix matches, then company-name matches, and finally alphabetical order within each
group. Matching MUST be case-insensitive for both ticker symbol and company name.

#### Scenario: Ranking is deterministic for prefix vs name matches

- **WHEN** `TickerCatalog.search("TAT")` is called
- **THEN** tickers whose symbol starts with `TAT` are ranked before company names
  containing `TAT`
- **THEN** ties within a rank group are alphabetical

## ADDED Requirements

### Requirement: TickerListResponse is a defined, importable response model

The API layer SHALL define a `TickerListResponse` Pydantic model with fields `items`,
`total`, `page`, `page_size`, and `total_pages`. It SHALL be importable from the API
models module without error, and used as the response model for `GET /api/tickers`.

#### Scenario: TickerListResponse imports and validates

- **WHEN** `TickerListResponse` is imported and instantiated with sample items
- **THEN** no `ImportError` occurs
- **THEN** the instance serializes to JSON with all five expected keys