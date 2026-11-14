## MODIFIED Requirements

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
