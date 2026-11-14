# Proposal: Landing Page Ticker Search & Retrieval

## Status
🟡 Proposed — revised 2026-07-14 (adds full ticker search UI)

## Problem
The landing page ticker search (`GET /api/tickers/search`) uses a hardcoded dictionary
of only 22 NSE tickers. There is no way for users to discover the 2,000+ tickers listed
on NSE. The search is limited to exact substring matching with no ranking, no sector
information, and no fallback when the hardcoded list doesn't contain a ticker.

Additionally, Yahoo Finance (`yfinance`) has proven unreliable for NSE data — all test
tickers returned "NOT FOUND" in prior sessions. We cannot depend on it as the sole
dynamic data source.

On the client side, the current search experience is little more than a thin wrapper
over the raw API endpoint: a single text input with an unstyled suggestion list. There
is no results page, no filtering, no sorting, no pagination, no browse-by-sector, and no
deep-linkable query — a user cannot share or revisit a search.

## Proposed Solution
Create a **TickerCatalog** service backed by a MongoDB `tickers` collection seeded with
200+ NSE ticker-company-sector mappings. The catalog provides:

1. **Prefix & text search** against the local MongoDB collection (fast, reliable)
2. **Yahoo Finance fallback** when local results are sparse (opportunistic enrichment)
3. **Auto-caching** of Yahoo Finance discoveries into MongoDB
4. **Paginated listing** with sector filtering for browsing
5. **Idempotent seeding** on first startup

And a **full Ticker Search page** in the React frontend that turns the API into a real
search experience:

6. **Debounced typeahead** with keyboard navigation and accessible combobox semantics
7. **Dedicated, deep-linkable results page** (`/search?q=...`) with rich result rows
   (ticker, company name, sector, exchange)
8. **Sector filtering, sorting, and pagination** over the catalog
9. **Browse-by-sector** discovery for users who do not yet know a ticker
10. **Loading / empty / error states**, plus recent searches

## Scope
- **In scope**:
  - Backend: TickerCatalog service, MongoDB tickers collection, seed data (200+ tickers),
    updated API endpoints, updated Pydantic models
  - Frontend: full ticker search page, typeahead combobox, results list with sector
    filter / sort / pagination, browse-by-sector, deep-linkable query, and result→detail
    navigation
- **Out of scope**: Fuzzy search, NSE website scraping, real-time prices in search,
  user watchlists, multi-exchange support, authentication

## Capabilities
- **New**: `ticker-search-ui` (specs/ticker-search-ui/spec.md) — the full search page UI
- **Already specified at the base level** (no delta needed; see openspec/specs/):
  `ticker-catalog`, `rest-api-endpoint`

## Affected Components
| Component | Change |
|-----------|--------|
| `src/api/ticker_catalog.py` | **NEW** — TickerCatalog service |
| `src/api/ticker_seed.py` | **NEW** — 200+ NSE ticker seed data |
| `src/api/models.py` | **MODIFIED** — TickerSuggestion gains sector, exchange, source |
| `src/api/routes.py` | **MODIFIED** — search_tickers() and list_tickers() delegate to TickerCatalog |
| `src/api/dependencies.py` | **MODIFIED** — Wire TickerCatalog into DI |
| MongoDB | **NEW** — `tickers` collection with indexes |
| `workspace/frontend/src/pages/SearchPage.tsx` | **NEW** — full search results page |
| `workspace/frontend/src/components/TickerSearchBox.tsx` | **NEW** — accessible typeahead combobox |
| `workspace/frontend/src/components/TickerResultList.tsx` | **NEW** — result rows, filters, pagination |
| `workspace/frontend/src/hooks/useTickerSearch.ts` | **NEW** — debounced search + list hook |
| `workspace/frontend/src/services/api.ts` | **MODIFIED** — search/list client functions |
| `workspace/frontend/src/App.tsx` | **MODIFIED** — routing; landing uses the new search box |
| `workspace/frontend/package.json` | **MODIFIED** — add client router dependency |

## Risks
- Seed data may become stale over time (mitigated by Yahoo cache + Phase 2 refresh job)
- Yahoo Finance may remain unreliable (acceptable — it's a fallback, not primary)
- Adding client-side routing touches the app shell and interacts with the SPA
  deep-link fallback planned in `deploy-webapp` (see that change's web-ui-delivery spec)

## Dependencies
- Existing MongoDB connection (from valuation_analysis context)
- Existing YahooFinanceAdapter (from valuation_context)
- Client router (`react-router-dom`) for the search page — new frontend dependency
- No new Python packages required

## Related Specs
- `specs/ticker-search-ui/spec.md` — **NEW** full search page UI (this change)
- `openspec/specs/ticker-catalog/spec.md` — backend catalog BDD scenarios
- `openspec/specs/rest-api-endpoint/spec.md` — REST endpoint contract (search/list)
- `openspec/changes/deploy-webapp/specs/web-ui-delivery/spec.md` — SPA routing/deep-link fallback
- `openspec/specs/nseapp-architecture.md` — ADRs (no changes needed)
