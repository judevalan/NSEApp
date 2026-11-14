# Tasks: Landing Page Ticker Search & Retrieval

## Phase 1: Core Infrastructure

- [x] 1.1 Create `src/api/ticker_seed.py` with 200+ NSE ticker entries across 10+ sectors
- [x] 1.2 Create `src/api/ticker_catalog.py` with `TickerCatalog` class:
  - `__init__` accepting MongoDB Database and optional YahooFinanceAdapter
  - `search(query, limit=20)` method with MongoDB primary + Yahoo fallback
  - `list_all(sector, exchange, page, page_size)` paginated listing
  - `seed_if_empty()` idempotent seeding
  - `_search_mongo(query, limit)` with $regex prefix + $text search
  - `_search_yahoo(query, limit)` fallback
  - `_cache_yahoo_results(suggestions)` upsert
- [x] 1.3 Update `src/api/models.py`:
  - Add `sector`, `exchange`, `source` fields to `TickerSuggestion`
  - Add `TickerListResponse` paginated response model
- [x] 1.4 Update `src/api/dependencies.py`:
  - Add `get_ticker_catalog()` dependency
  - Wire MongoDB + YahooFinanceAdapter

## Phase 2: API Endpoint Migration

- [x] 2.1 Refactor `GET /api/tickers/search` in `routes.py`:
  - Delegate to `TickerCatalog.search(q)`
  - Expand `q` validation to 0-50 chars
  - Return enriched `TickerSuggestion` with sector/source
- [x] 2.2 Refactor `GET /api/tickers` in `routes.py`:
  - Add optional `sector`, `exchange`, `page`, `page_size` params
  - Add optional `q` and `sort` params (server-driven search; `sort` is `ticker`|`relevance`)
  - Delegate to `TickerCatalog.list_all()` (with `q` filter + relevance scoring)
  - Return `TickerListResponse` (paginated)
- [x] 2.3 Remove hardcoded `ticker_map` and `POPULAR_NSE_TICKERS` from routes.py

## Phase 3: Testing

- [x] 3.1 Unit tests for `TickerCatalog.search()`:
  - Prefix search returns matching tickers
  - Company name search returns matching tickers
  - Empty query returns popular tickers
  - No-match returns empty list
  - Case insensitivity
  - Yahoo Finance fallback when MongoDB sparse
  - Yahoo Finance failure graceful degradation
- [x] 3.2 Unit tests for `TickerCatalog.list_all()`:
  - Default pagination
  - Sector filtering
  - Page navigation
- [x] 3.3 Unit tests for `TickerCatalog.seed_if_empty()`:
  - Seeds empty collection
  - Idempotent (no duplicates on second call)
- [x] 3.4 Integration tests for API endpoints:
  - `GET /api/tickers/search?q=HDFC` returns results
  - `GET /api/tickers/search?q=` returns popular tickers
  - `GET /api/tickers` returns paginated response
  - `GET /api/tickers?sector=Finance` filters correctly
  - `GET /api/tickers?q=...&sort=relevance` search/filter/sort combinations

## Phase 4: Frontend Scaffolding

- [x] 4.1 Add `react-router-dom` to `workspace/frontend/package.json`
- [x] 4.2 Wrap the app in a router; move the existing landing view to `/` and `StockDetail` to `/stock/:ticker`
- [x] 4.3 Extend `workspace/frontend/src/services/api.ts` with `searchTickers(query)` (sector/source fields) and `listTickers({ sector, page, pageSize, sort, q })`
- [x] 4.4 Add `workspace/frontend/src/hooks/useTickerSearch.ts` (250ms debounce + `AbortController` cancellation)
- [x] 4.5 Add `workspace/frontend/src/hooks/useTickerList.ts` (server-driven sector/page/sort query)

## Phase 5: Search UI Components

- [x] 5.1 Build `components/TickerSearchBox.tsx` as a WAI-ARIA combobox (`role=combobox`, `aria-expanded`, `aria-controls`, `aria-activedescendant`; roles `listbox`/`option`)
- [x] 5.2 Add keyboard navigation: Down/Up move active option, Enter selects, Escape dismisses
- [x] 5.3 Build `components/TickerResultList.tsx` with rich rows (ticker, company name, sector, exchange) and matched-substring highlighting
- [x] 5.4 Add sector filter, sort, and pagination controls to the results page; derive sector options from the catalog
- [x] 5.5 Build `components/SectorBrowser.tsx` for browse-by-sector discovery
- [x] 5.6 Build `pages/SearchPage.tsx` treating the URL query string as source of truth (`q`, `sector`, `sort`, `page`)
- [x] 5.7 Navigate result row selection to `/stock/:ticker`

## Phase 6: States, Accessibility, and Polish

- [x] 6.1 Implement loading, empty (no results), and error (with retry) states; never render a failed request as an empty result
- [x] 6.2 Persist capped recent searches in `localStorage`; surface on empty focused search box; allow clearing
- [x] 6.3 Verify responsive layout at mobile and desktop widths using existing Tailwind conventions
- [x] 6.4 Verify keyboard tab order and focus management across the page

## Phase 7: Frontend Tests

- [x] 7.1 Unit tests for `useTickerSearch` debounce and cancellation behavior
- [x] 7.2 Component tests for `TickerSearchBox` keyboard navigation and ARIA attributes
- [x] 7.3 Component tests for `SearchPage`: filter/sort/pagination update the URL and refetch
- [x] 7.4 Render tests for loading, empty, and error states

## Phase 8: Validation

- [x] 8.1 Run full backend test suite: `pytest tests/ -v`
- [x] 8.2 Run frontend lint and build: `npm run lint` and `npm run build` in `workspace/frontend`
- [x] 8.3 Manual smoke test: start server, hit `/api/tickers/search?q=SBIN`
- [ ] 8.4 Manual UI smoke test: type in the search box, submit, apply sector filter, sort, paginate, and open a result detail (blocked: no browser available in this environment)
- [ ] 8.5 Verify deep-linking: open `/search?q=bank&sector=Finance` directly and confirm state is restored (blocked: no browser available in this environment)
- [ ] 8.6 Verify MongoDB `tickers` collection has 200+ documents after seed (blocked: no live MongoDB in this environment; covered by `seed_if_empty` tests)
- [ ] 8.7 Verify indexes exist: `ticker_exchange_unique`, `company_name_text`, `sector_1` (blocked: no live MongoDB in this environment; `ensure_indexes()` covers creation)