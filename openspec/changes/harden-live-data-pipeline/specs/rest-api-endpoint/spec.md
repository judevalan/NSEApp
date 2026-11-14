## ADDED Requirements

### Requirement: GET /api/news/{ticker} returns recent news articles

The API MUST expose a standalone news endpoint so clients can retrieve news
without requesting the full stock response. The response MUST contain the same
article fields as the `news` section of `GET /api/stocks/{ticker}`, ordered
newest first.

#### Scenario: News exists for a ticker

- **WHEN** `GET /api/news/SBIN` is called and articles exist
- **THEN** the response is `200` with a `articles` list ordered newest first
- **AND** each article includes `article_id`, `ticker`, `headline`, `summary`,
  `source`, and `published_at`

#### Scenario: No news exists for a ticker

- **WHEN** `GET /api/news/SBIN` is called and no articles are available
- **THEN** the response is `200` with an empty `articles` list
- **AND** a warning explains that news is currently unavailable

### Requirement: GET /api/metrics/cache reports cache and rate-limit counters

The API MUST expose cache effectiveness and upstream rate-limit counters in a
machine-readable form. Counters MUST be process-lifetime monotonic integers.

#### Scenario: Cache counters are reported

- **WHEN** `GET /api/metrics/cache` is called after at least one cached read
- **THEN** the response contains `hits`, `misses`, and `hit_ratio`
- **AND** `hit_ratio` is `hits / (hits + misses)`, or `0` when no reads occurred

#### Scenario: Rate-limit responses are counted

- **WHEN** Yahoo Finance returns `429` for a live request
- **THEN** the rate-limit counter increases
- **AND** the next metrics response includes the updated count

### Requirement: API errors share one response envelope

All handled API errors MUST be returned through a single exception middleware
using a consistent envelope so clients do not need to branch on handler.

#### Scenario: Unknown ticker uses the error envelope

- **WHEN** `GET /api/stocks/UNKNOWN` is called
- **THEN** the response is `404` with `error.code = "STOCK_NOT_FOUND"`
- **AND** `error.message` is human-readable
- **AND** the response body contains no traceback

#### Scenario: Upstream failure uses the error envelope

- **WHEN** a live dependency raises an unexpected exception
- **THEN** the response is `503` with `error.code = "UPSTREAM_UNAVAILABLE"`
- **AND** a correlation identifier is included for support
