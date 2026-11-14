# Design: Ticker Catalog — Landing Page Search & Retrieval

## Context
The current landing page ticker search (`GET /api/tickers/search`) uses a hardcoded
`ticker_map` dictionary of 22 tickers in `src/api/routes.py`. This is not scalable,
not dynamic, and provides no path to discover the 2,000+ tickers listed on NSE.

Yahoo Finance (`yfinance`) is unreliable for NSE data — all test tickers returned
"NOT FOUND" in prior sessions. We need a persistent local catalog as the primary
data source, with Yahoo Finance as a supplementary fallback.

## Goals
1. Replace hardcoded 22-ticker map with a persistent, queryable ticker catalog
2. Support prefix search, substring search, and sector filtering
3. Seed with 200+ NSE tickers covering all major sectors
4. Gracefully degrade when Yahoo Finance is unavailable
5. Cache Yahoo Finance discoveries in the local catalog

## Non-Goals
- Real-time price data in search results (use existing `/api/stocks/{ticker}` for that)
- Fuzzy/typo-tolerant search (Phase 2)
- User-specific watchlists or favorites
- Multi-exchange support (BSE, NYSE) — NSE only for now

## Architecture

### New Components

```
src/api/
  ticker_catalog.py          ← NEW: TickerCatalog service class
  ticker_seed.py             ← NEW: 200+ NSE ticker seed data
  models.py                  ← MODIFIED: TickerSuggestion gains sector, source fields
  routes.py                  ← MODIFIED: search_tickers() delegates to TickerCatalog
  dependencies.py            ← MODIFIED: Wire TickerCatalog into DI
```

### Component: TickerCatalog (`src/api/ticker_catalog.py`)

```python
class TickerCatalog:
    """
    Multi-source ticker search with MongoDB primary + Yahoo Finance fallback.
    """
    def __init__(self, mongo_db: Database, yahoo_adapter: YahooFinanceAdapter | None = None):
        self._collection = mongo_db["tickers"]
        self._yahoo = yahoo_adapter

    async def search(self, query: str, limit: int = 20) -> list[TickerSuggestion]:
        """Search tickers by symbol or company name."""
        ...

    async def list_all(self, sector: str | None = None,
                       exchange: str = "NSE",
                       page: int = 1, page_size: int = 20) -> TickerListResponse:
        """Paginated listing with optional sector filter."""
        ...

    async def seed_if_empty(self) -> int:
        """Load seed data into MongoDB if collection is empty. Returns count inserted."""
        ...

    async def _search_mongo(self, query: str, limit: int) -> list[TickerSuggestion]:
        """Query MongoDB with $text search + $regex prefix matching."""
        ...

    async def _search_yahoo(self, query: str, limit: int) -> list[TickerSuggestion]:
        """Fallback: query Yahoo Finance symbol lookup."""
        ...

    async def _cache_yahoo_results(self, suggestions: list[TickerSuggestion]) -> None:
        """Insert new Yahoo-discovered tickers into MongoDB."""
        ...
```

### Search Algorithm

1. **Normalize query**: strip whitespace, uppercase
2. **MongoDB query** (primary):
   - If query looks like a ticker prefix (1-5 chars, alphanumeric):
     - `$regex: "^QUERY"` on `ticker` field, sorted by ticker ASC
   - If query looks like a company name (longer, contains spaces or non-alphanumeric):
     - `$text: {$search: QUERY}` on `company_name` text index
   - Combined: run both, merge results with ticker matches first
3. **Yahoo Finance fallback** (if MongoDB returns < 5 results):
   - Call `yfinance.Search(query, max_results=10)`
   - Filter to `.NS` suffix tickers only
   - Map to `TickerSuggestion` with `source="yahoo_finance"`
4. **Cache**: Insert any new Yahoo-discovered tickers into MongoDB
5. **Rank & return**: Deduplicate by ticker, sort by relevance (exact ticker > prefix > name match), limit to `limit`

### Seed Data (`src/api/ticker_seed.py`)

A Python module containing `NSE_TICKERS: list[dict]` with 200+ entries covering:

| Sector | Count | Examples |
|--------|-------|----------|
| Finance/Banking | 30 | SBIN, HDFCBANK, ICICIBANK, AXISBANK, KOTAKBANK, BAJFINANCE |
| Technology/IT | 25 | TCS, INFY, WIPRO, HCLTECH, TECHM, LTI |
| Energy/Oil & Gas | 20 | RELIANCE, ONGC, NTPC, POWERGRID, IOC, BPCL, GAIL |
| Pharmaceuticals | 25 | SUNPHARMA, DRREDDY, CIPLA, DIVISLAB, BIOCON, LUPIN |
| Automobile | 20 | TATAMOTORS, MARUTI, M&M, BAJAJ-AUTO, EICHERMOT, HEROMOTOCO |
| FMCG | 20 | HINDUNILVR, ITC, NESTLE, BRITANNIA, DABUR, MARICO, GODREJCP |
| Metals & Mining | 20 | TATASTEEL, JSWSTEEL, HINDALCO, VEDL, JINDALSTEL, SAIL |
| Telecom | 10 | BHARTIARTL, IDEA, TATACOMM, RCOM |
| Infrastructure/Construction | 15 | LT, ADANIPORTS, ADANIENT, ULTRACEMCO, AMBUJACEM |
| Media & Entertainment | 10 | ZEEL, SUNTV, PVR, INOXLEISUR |
| Other | 15 | Various conglomerates, retail, chemicals |

### MongoDB Setup

Collection: `tickers` in the existing MongoDB database (from `valuation_analysis` context).

Indexes (created on first seed):
```javascript
db.tickers.createIndex({ticker: 1, exchange: 1}, {unique: true})
db.tickers.createIndex({company_name: "text"})
db.tickers.createIndex({sector: 1})
```

### API Changes

#### Modified: `GET /api/tickers/search`
- `q` parameter: 0-50 chars (was 1-10)
- Delegates to `TickerCatalog.search(q)`
- Response: `list[TickerSuggestion]` with new `sector` and `source` fields

#### Modified: `GET /api/tickers`
- New optional params: `sector`, `exchange`, `page`, `page_size`
- Response changed from `list[TickerSuggestion]` to `TickerListResponse` (paginated)
- Delegates to `TickerCatalog.list_all()`

#### Modified: `TickerSuggestion` model
```python
class TickerSuggestion(BaseModel):
    ticker: str
    company_name: str
    sector: Optional[str] = None      # NEW
    exchange: str = "NSE"             # NEW
    source: str = "catalog"           # NEW: "catalog" | "yahoo_finance" | "seed"
```

### Dependency Injection

```python
# src/api/dependencies.py

def get_ticker_catalog() -> TickerCatalog:
    """Returns a TickerCatalog wired to MongoDB and Yahoo Finance."""
    mongo_db = get_mongo_db()  # existing
    yahoo = YahooFinanceAdapter()  # existing from valuation_context
    catalog = TickerCatalog(mongo_db, yahoo)
    # Seed on first call (idempotent)
    catalog.seed_if_empty()
    return catalog
```

### Startup Flow

```
Application startup (lifespan in main.py)
  → get_ticker_catalog() called
    → TickerCatalog.__init__(mongo_db, yahoo_adapter)
    → seed_if_empty()
      → Check if tickers collection has documents
      → If empty: insert NSE_TICKERS from ticker_seed.py
      → Create indexes
      → Return count inserted
```

## Risks & Mitigations

| Risk | Mitigation |
|------|------------|
| Yahoo Finance still not returning NSE data | Yahoo is fallback only; MongoDB seed data is primary |
| Seed data becomes stale (new listings, delistings) | Phase 2: periodic refresh job; Yahoo cache adds new discoveries |
| MongoDB unavailable | Application fails fast at startup with clear error |
| Text search performance on 200+ docs | MongoDB text index handles this efficiently; 200 docs is trivial |
| Duplicate tickers from multiple sources | Unique compound index on (ticker, exchange) prevents duplicates |

## Frontend: Full Ticker Search Page (UI)

### Context
Today the search experience lives entirely in `workspace/frontend/src/App.tsx`: a single
`<input>` plus a raw suggestion dropdown that maps 1:1 to `/api/tickers/search`. There is
no results page, no filtering, sorting, pagination, browse-by-sector, or deep-linkable
query. The frontend has no router (single-view state machine) and no data-fetching layer
beyond `axios`.

### Goals
1. Turn the endpoint into a real search page a user can share and revisit
2. Debounced typeahead with keyboard and screen-reader support
3. Sector filter, sorting, pagination over the catalog
4. Browse-by-sector for discovery when the user has no specific ticker
5. Clear loading, empty, and error states

### Non-Goals
- Client-side full-catalog search (catalog filtering stays server-driven)
- Fuzzy/typo-tolerant matching (Phase 2, shared with the API)
- Watchlists/favorites, saved searches beyond recent-query history
- Design-system overhaul; the page reuses existing Tailwind styling conventions

### Architecture

```
workspace/frontend/src/
  App.tsx                          ← MODIFIED: routing shell
  pages/SearchPage.tsx             ← NEW: /search — results, filters, pagination
  components/TickerSearchBox.tsx   ← NEW: accessible combobox (typeahead)
  components/TickerResultList.tsx  ← NEW: rows + filter/sort controls + pager
  components/SectorBrowser.tsx     ← NEW: browse-by-sector grid
  hooks/useTickerSearch.ts         ← NEW: debounced search (AbortController)
  hooks/useTickerList.ts           ← NEW: paginated/filtered list query
  services/api.ts                  ← MODIFIED: searchTickers/listTickers clients
```

### Routes
| Route | View |
|-------|------|
| `/` | Landing: hero + `TickerSearchBox` + popular/browse-by-sector |
| `/search?q=&sector=&sort=&page=` | Full results page (source of truth is the URL) |
| `/stock/:ticker` | Existing `StockDetail` view |

The URL is the source of truth for query, sector, sort, and page, so a search is
deep-linkable and back/forward work.

### Data Flow
```
User types in TickerSearchBox
  → debounce 250ms → GET /api/tickers/search?q=...
    → suggestions dropdown (keyboard + ARIA)
User submits / lands on /search
  → useTickerList → GET /api/tickers?sector=&page=&page_size=&sort=
    → TickerResultList renders rows, filters, pager
User selects a row
  → navigate(`/stock/${ticker}`)
Empty query page
  → SectorBrowser → click sector → /search?sector=Finance
```

### Decisions
- **Server-driven filtering/pagination.** Use the existing `/api/tickers`
  (`sector`, `page`, `page_size`) and `/api/tickers/search` endpoints; do not load the
  whole catalog into the client. Rationale: catalog is 200+ and growing; keeps client
  light and results consistent with the API contract.
  - Alternative: client-side filtering of a fetched list. Rejected; duplicates ranking
    logic and breaks at scale.
- **Add `react-router-dom` for routing.** Full search page, shareable URLs, and the
  planned SPA deep-link fallback (`deploy-webapp`) all require real routes.
  - Alternative: URL query params + History API by hand or a state machine. Rejected;
    reinvents routing and complicates `/stock/:ticker`.
- **Custom debounced hook, no data-fetching library.** A small `useTickerSearch` hook
  with a 250ms debounce and `AbortController` cancellation matches the current
  no-React-Query codebase.
  - Alternative: `@tanstack/react-query`. Rejected for now to avoid a heavier dependency
    footprint; can be adopted later without changing the API contract.
- **Accessible combobox, not a `<datalist>`.** Implement the WAI-ARIA combobox pattern
  (roles `combobox`/`listbox`/`option`, `aria-activedescendant`, arrow/Enter/Esc) so
  keyboard and screen-reader users get the same discovery path.
- **Recent searches in `localStorage`.** Lightweight, no backend; capped list.

### Risks / Trade-offs
- [New client router interacts with the SPA fallback in deploy-webapp] → The
  `web-ui-delivery` spec already defines deep-link fallback to `index.html`; ensure
  `/search` and `/stock/*` are covered.
- [Debounce + server round-trips can feel laggy on slow networks] → Show a subtle inline
  spinner and keep the previous results visible; cancel in-flight requests on new input.
- [Sector names must be consistent between seed data and the filter UI] → Derive sector
  options from the API (`/api/tickers` distinct sectors or a documented fixed list),
  not a hardcoded frontend list.
- [Valuation badge in rows adds N+1 requests] → Optional; only show badges when data is
  already available or when explicitly enabled; default result rows carry catalog fields
  only (ticker, name, sector, exchange).

### Migration Path (UI)
1. Add `react-router-dom`; wrap the app in a router; move landing into `/`.
2. Add `searchTickers` (extended) and `listTickers` clients in `services/api.ts`.
3. Build `TickerSearchBox` (combobox) and replace the in-`App.tsx` input.
4. Build `SearchPage`, `TickerResultList`, and `SectorBrowser`; wire URL params.
5. Keep `StockDetail` reachable at `/stock/:ticker`; row selection navigates there.
6. Add loading / empty / error states and recent-search persistence.

## ADR Impact
- **ADR-1 (Monolithic)**: TickerCatalog is a service within the monolithic app, consistent
- **ADR-2 (Synchronous)**: Search is synchronous (sub-50ms from MongoDB), Yahoo fallback may add latency
- **ADR-3 (DB Isolation)**: Tickers collection is in the same MongoDB but logically belongs to API layer; acceptable for cross-cutting concern
- **ADR-4 (Time-Series DB)**: Not affected

## Migration Path
1. Add `ticker_catalog.py`, `ticker_seed.py`
2. Update `models.py` with new TickerSuggestion fields
3. Update `routes.py` to delegate to TickerCatalog
4. Update `dependencies.py` to wire TickerCatalog
5. Existing `/api/tickers/search` behavior is preserved (same response shape + new fields)
6. Existing `/api/tickers` gains pagination but default behavior unchanged
7. No database migration needed — new collection created on first seed