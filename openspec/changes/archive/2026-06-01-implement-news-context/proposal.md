# Implement News Context

> **Reconstructed record.** This archive was rebuilt on 2026-11-14 from the
> `news-context` specification's own metadata (`changes: implement-news-context`,
> created 2026-05-31, completed 2026-06-01), the delivered source under
> `src/news_context/`, and 74 passing tests. It is not a contemporaneous
> artifact. See `RECONSTRUCTED.md`.

## Summary

Deliver the News bounded context: a `NewsArticle` aggregate, a `NewsRepository`
interface, MongoDB and in-memory implementations, a Yahoo Finance news adapter,
and the service/background job that fetch and persist articles.

## Why

The unified stock response is meant to show company-specific news alongside
metrics and valuation. Without a news context the API could only return stock
and valuation data, and news would be re-fetched ad hoc on every request.

## What Changes

- Add the `NewsArticle` aggregate with sentiment and source attribution.
- Add the `NewsRepository` contract (`find_by_ticker`, `find_by_url`, `save`,
  `exists`).
- Add `MongoNewsRepository` for production and `FakeNewsRepository` for tests.
- Add Yahoo Finance news fetching (`YahooFinanceNewsAdapter`,
  `YahooFinanceNewsRepository`).
- Add `NewsService` and the background fetch job with de-duplication by URL.
- Wire the repository into API dependency injection and the unified stock query.

## Scope

### In Scope
- News domain, repository contract, implementations, fetching service, DI wiring
- Unit tests for every delivered component

### Out of Scope
- A standalone news HTTP endpoint (carried into `harden-live-data-pipeline`)
- Sentiment scoring beyond the classification supplied by the source
- Paid news providers

## Approach

1. Model `NewsArticle` and `Sentiment` as immutable domain objects.
2. Define the repository interface and implement Mongo and fake adapters.
3. Adapt Yahoo Finance results into domain articles, de-duplicating by URL.
4. Orchestrate fetching in `NewsService` with error isolation.
5. Wire into `src/api/dependencies.py` and the unified stock query.
6. Cover the domain and infrastructure with unit tests.

## Success Criteria

- [x] `NewsArticle` validates all business rules
- [x] `NewsRepository` defines the query/persistence contract
- [x] MongoDB and in-memory implementations exist
- [x] Yahoo Finance articles are fetched and de-duplicated
- [x] News is returned by `GET /api/stocks/{ticker}?include=news`
- [x] 74 news-context tests pass
