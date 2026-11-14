## ADDED Requirements

### Requirement: NewsRepository interface provides find_by_ticker method

The `NewsRepository` interface MUST provide a `find_by_ticker` method that accepts a ticker symbol and returns a list of news articles. The method MUST support filtering by number of articles and time range.

#### Scenario: Find news articles by ticker

- **WHEN** `find_by_ticker("SBIN", limit=5, days=7)` is called
- **THEN** a list of up to 5 news articles from the last 7 days is returned
- **THEN** each article relates to the SBIN ticker

### Requirement: NewsArticle aggregate contains required fields

The `NewsArticle` aggregate MUST contain the following fields: article_id (UUID), ticker (Ticker), headline (String), summary (String), source (String), and published_at (datetime).

#### Scenario: NewsArticle has all required fields

- **WHEN** a NewsArticle is created
- **THEN** it has article_id, ticker, headline, summary, source, and published_at fields
- **THEN** all fields are populated with valid data
