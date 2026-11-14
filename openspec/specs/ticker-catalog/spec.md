# ticker-catalog Specification

## Purpose
Provide a robust, multi-source ticker search and retrieval mechanism for the landing page,
enabling users to discover and look up any NSE stock ticker by symbol or company name,
with graceful degradation when external APIs are unavailable.

## Requirements

### Requirement: TickerCatalog search is deterministic and case-insensitive

The system SHALL provide a `TickerCatalog` service that accepts a search query string and
returns a ranked list of `TickerSuggestion` results. Search results MUST be ranked
deterministically: exact ticker match first, then ticker prefix matches, then company-name
matches, and finally alphabetical order within each group. Matching MUST be case-insensitive
for both ticker symbol and company name. The catalog MUST return at most 20 results per query.

#### Scenario: Search by ticker symbol prefix returns matching tickers
- **WHEN** `TickerCatalog.search("SB")` is called
- **THEN** results include `SBIN` (State Bank of India)
- **THEN** results are ranked with exact ticker matches first, then prefix matches, then company name matches

#### Scenario: Search by company name fragment returns matching tickers
- **WHEN** `TickerCatalog.search("Bank")` is called
- **THEN** results include `SBIN`, `HDFCBANK`, `AXISBANK`, `ICICIBANK`
- **THEN** each result contains both `ticker` and `company_name`

#### Scenario: Search is case-insensitive
- **WHEN** `TickerCatalog.search("sbin")` is called (lowercase)
- **THEN** results include `SBIN` with `company_name` "State Bank of India"

#### Scenario: Empty or whitespace-only query returns popular tickers
- **WHEN** `TickerCatalog.search("")` or `TickerCatalog.search("   ")` is called
- **THEN** a default list of popular/blue-chip NSE tickers is returned (max 20)
- **THEN** results are sorted alphabetically by ticker

#### Scenario: No matches returns empty list, not an error
- **WHEN** `TickerCatalog.search("XYZZY")` is called and no ticker matches
- **THEN** an empty list `[]` is returned
- **THEN** no exception is raised

#### Scenario: Ranking is deterministic for prefix vs name matches
- **WHEN** `TickerCatalog.search("TAT")` is called
- **THEN** tickers whose symbol starts with `TAT` are ranked before company names
  containing `TAT`
- **THEN** ties within a rank group are alphabetical

### Requirement: TickerCatalog serves the seeded catalog without MongoDB

The ticker catalog SHALL be searchable and listable from the bundled seed catalog alone.
`TickerCatalog.search()` and the `/api/tickers` and `/api/tickers/search` endpoints MUST
return correct results when MongoDB is unavailable (connection refused or not configured).
MongoDB, when available, acts as a cache: seeded entries are upserted at startup and search
reads prefer the catalog for determinism.

#### Scenario: Search works with MongoDB unavailable

- **WHEN** `TickerCatalog.search("TCS")` is called and MongoDB cannot be reached
- **THEN** the seed catalog provides matches and no exception or error is raised
- **THEN** results include `TCS` with its company name

#### Scenario: List works with MongoDB unavailable

- **WHEN** `GET /api/tickers` is requested and MongoDB cannot be reached
- **THEN** the response is `200 OK` with items from the seed catalog
- **THEN** `total` is greater than zero

#### Scenario: MongoDB tickers collection is seeded with comprehensive NSE data
- **WHEN** the application starts for the first time
- **THEN** the `tickers` collection is seeded with at least 200 NSE ticker-company mappings
- **THEN** each document contains `ticker`, `company_name`, `exchange` ("NSE"), and `sector`

#### Scenario: MongoDB text index enables efficient company name search
- **WHEN** `TickerCatalog.search("Pharmaceutical")` is called and MongoDB is available
- **THEN** the MongoDB text index on `company_name` is used for the query
- **THEN** results include `SUNPHARMA`, `DRREDDY`, `CIPLA`, etc.

### Requirement: TickerCatalog falls back to Yahoo Finance when MongoDB has no results

When MongoDB returns fewer than 5 results for a query, the catalog SHALL attempt to
supplement results from Yahoo Finance's symbol lookup. Yahoo Finance results SHALL be
marked with `source: "yahoo_finance"` in the response. Yahoo Finance failures SHALL be
silently ignored (no error propagation).

#### Scenario: Yahoo Finance supplements results when MongoDB has few matches
- **WHEN** `TickerCatalog.search("NEWTICKER")` returns only 1 result from MongoDB
- **THEN** Yahoo Finance is queried for additional matches
- **THEN** combined results are returned, deduplicated by ticker symbol

#### Scenario: Yahoo Finance failure does not break search
- **WHEN** `TickerCatalog.search("TCS")` is called and Yahoo Finance is unreachable
- **THEN** MongoDB results are still returned successfully
- **THEN** no 503 or 5xx error is raised
- **THEN** a warning is logged but not exposed to the user

#### Scenario: Yahoo Finance results are cached in MongoDB for future queries
- **WHEN** Yahoo Finance returns a ticker not already in MongoDB
- **THEN** the new ticker is inserted into the `tickers` collection
- **THEN** subsequent searches for that ticker use MongoDB only

### Requirement: GET /api/tickers/search uses TickerCatalog instead of hardcoded map

The endpoint `GET /api/tickers/search?q=QUERY` SHALL delegate to `TickerCatalog.search()`
instead of iterating over a hardcoded `ticker_map` dictionary. The query parameter `q`
SHALL accept 0-50 characters (expanded from 1-10). The response model SHALL be extended
to include `sector` and `source` fields.

#### Scenario: Search endpoint returns results from TickerCatalog
- **WHEN** `GET /api/tickers/search?q=HDFC` is requested
- **THEN** results include `HDFCBANK` and `HDFC`
- **THEN** each result has `ticker`, `company_name`, `sector`, and `source` fields

#### Scenario: Empty query returns popular tickers
- **WHEN** `GET /api/tickers/search?q=` (empty query) is requested
- **THEN** HTTP 200 is returned with a list of popular tickers
- **THEN** results are sorted alphabetically

#### Scenario: Query longer than 50 characters returns 400
- **WHEN** `GET /api/tickers/search?q=AAAA...` (51+ characters) is requested
- **THEN** HTTP 422 or 400 is returned with a descriptive error message

### Requirement: GET /api/tickers returns paginated, filterable ticker list

The endpoint `GET /api/tickers` SHALL support optional query parameters: `q` (substring
match on ticker symbol or company name, 0-50 chars), `sector` (filter by industry),
`exchange` (default NSE), `sort` (`ticker` for alphabetical, the default, or `relevance`
for best-match-first ranking; `relevance` only differs from alphabetical when `q` is set),
`page` (1-based), and `page_size` (default 20, max 100). It SHALL return a paginated
response with `items`, `total`, `page`, `page_size`, and `total_pages`. Text search,
sector filtering, sorting, and pagination MUST all be resolved server-side from the seeded
catalog, so the client never filters the full catalog itself.

#### Scenario: GET /api/tickers returns first page of all NSE tickers
- **WHEN** `GET /api/tickers` is requested with no parameters
- **THEN** response includes `items` (list of ticker objects), `total`, `page: 1`
- **THEN** `items` length is at most 20 (default page_size)

#### Scenario: Sector filter narrows results
- **WHEN** `GET /api/tickers?sector=Finance` is requested
- **THEN** all returned tickers have `sector: "Finance"`
- **THEN** `total` reflects only Finance-sector tickers

#### Scenario: Text query narrows results
- **WHEN** `GET /api/tickers?q=bank` is requested
- **THEN** every returned ticker has `bank` (case-insensitive) in its symbol or company name
- **THEN** `total` reflects only matching tickers

#### Scenario: Relevance sort ranks the best match first
- **WHEN** `GET /api/tickers?q=TCS&sort=relevance` is requested
- **THEN** the first returned item is the exact ticker `TCS`
- **THEN** an unknown `sort` value is rejected with HTTP 422

#### Scenario: Pagination works correctly
- **WHEN** `GET /api/tickers?page=2&page_size=10` is requested
- **THEN** `page` is 2, `page_size` is 10
- **THEN** `items` contains the 11th-20th tickers
- **THEN** `total_pages` is correctly calculated

### Requirement: TickerCatalog seeding provides comprehensive NSE coverage

The system SHALL include a seed data module containing at least 200 NSE
ticker-company-sector mappings covering all major sectors. The seed data SHALL be loaded
into MongoDB on first application startup when MongoDB is available. The seed data SHALL be
maintained as a Python module (not JSON) for type safety and importability, and SHALL live
in a shared, layer-friendly location outside the API layer.

#### Scenario: Seed data contains 200+ tickers across all major sectors
- **WHEN** the seed data module is inspected
- **THEN** it contains at least 200 entries
- **THEN** sectors include Finance, Technology, Energy, Pharma, Auto, FMCG, Metals, Telecom, Infra, Media

#### Scenario: Seed data is loaded idempotently
- **WHEN** the application starts twice
- **THEN** the `tickers` collection is not duplicated
- **THEN** existing tickers are updated if company_name or sector changed

#### Scenario: Seed data is importable as a Python module
- **WHEN** the seed data is imported
- **THEN** it exposes a `list[dict]` with keys `ticker`, `company_name`, `sector`

### Requirement: TickerListResponse is a defined, importable response model

The API layer SHALL define a `TickerListResponse` Pydantic model with fields `items`,
`total`, `page`, `page_size`, and `total_pages`. It SHALL be importable from the API
models module without error, and used as the response model for `GET /api/tickers`.

#### Scenario: TickerListResponse imports and validates
- **WHEN** `TickerListResponse` is imported and instantiated with sample items
- **THEN** no `ImportError` occurs
- **THEN** the instance serializes to JSON with all five expected keys

## Technical Design

### Data Flow
```
User Query → GET /api/tickers/search?q=X
  → TickerCatalog.search(q)
    → 1. Seed catalog (deterministic: exact → prefix → company name)
    → 2. MongoDB tickers collection used as an optional cache/enrichment
    → 3. If results < 5: Yahoo Finance symbol lookup (failures ignored)
    → 4. Rank, deduplicate, return top 20
```

### MongoDB Collection Schema
```json
{
  "ticker": "SBIN",
  "company_name": "State Bank of India",
  "exchange": "NSE",
  "sector": "Finance",
  "source": "seed",
  "last_updated": "2026-07-14T00:00:00Z"
}
```

### Indexes
- `{ticker: 1, exchange: 1}` — unique compound index
- `{company_name: "text"}` — text search index
- `{sector: 1}` — sector filtering index

### API Response Models
```python
class TickerSuggestion(BaseModel):
    ticker: str
    company_name: str
    sector: Optional[str] = None
    exchange: str = "NSE"
    source: str = "catalog"  # "catalog", "yahoo_finance", "seed"

class TickerListResponse(BaseModel):
    items: List[TickerSuggestion]
    total: int
    page: int
    page_size: int
    total_pages: int
```

## Out of Scope
- Fuzzy/typo-tolerant search (Phase 2)
- NSE website scraping fallback (Phase 2)
- Real-time ticker price data in search results
- User favorites / watchlist persistence
- BSE/NYSE/NASDAQ ticker catalogs (NSE only for Phase 0)
