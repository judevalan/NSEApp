# Tasks: Implement News Context

> Reconstructed on 2026-11-14. Checked items are verified against the delivered
> code and tests; see `RECONSTRUCTED.md`.

## Domain

- [x] Implement `NewsArticle` aggregate (`src/news_context/domain/news_article.py`)
- [x] Implement `Sentiment` enum (`src/news_context/domain/sentiment.py`)
- [x] Implement news domain exceptions (`src/news_context/domain/exceptions.py`)
- [x] Enforce business rules (valid ticker/headline, no future `published_at`,
      sentiment score bounds, immutability)

## Repository

- [x] Define `NewsRepository` interface (`src/news_context/repository.py`)
- [x] Implement `MongoNewsRepository` with query indexes
- [x] Implement `FakeNewsRepository` for tests
- [x] De-duplicate stored articles by URL

## Fetching

- [x] Implement `YahooFinanceNewsAdapter`
- [x] Implement `YahooFinanceNewsRepository`
- [x] Implement `NewsService` with per-ticker error isolation
- [x] Implement the background fetch job

## API Wiring

- [x] Wire `NewsRepository` into `src/api/dependencies.py`
- [x] Include news in the unified stock query (`?include=news`)

## Testing

- [x] Domain tests (`tests/unit/news_context/domain/`)
- [x] Fake repository tests (`tests/unit/news_context/infrastructure/`)
- [x] Yahoo adapter tests (`tests/unit/news_context/infrastructure/`)
- [x] Service and background job tests (`tests/unit/news_context/`)
- [x] All 74 news-context tests pass

## Carried Forward

- [ ] Standalone news endpoint (tracked in `harden-live-data-pipeline`)
- [ ] Automated BDD pilot for news scenarios (Phase 5 traceability work)
