# Enhance Landing Page as a Dashboard

## Summary

Transform the NSEApp landing page (`/`) into a full dashboard experience with:
- A queryable stock autocomplete in the hero area
- Market index strip (NIFTY 50, NIFTY BANK, SENSEX, INDIA VIX)
- Coverage summary (ticker count, sector distribution)
- Featured tickers grid and sector discovery tiles
- Inline stock quick view with valuation verdict, metrics, and "Open full report" CTA
- Recent searches persistence and deep-linked `?ticker=XX` state
- Responsive layout and accessible combobox behaviour

## Why

The current landing page is a simple hero with a search box and a static "Popular tickers" list. Users expect a dashboard-style overview: live benchmarks, at-a-glance coverage, and the ability to quickly query any stock without immediately navigating away. This change is additive — no existing routes or API contracts are modified, and demo mode remains fully functional.

## Approach

1. **Frontend** (`workspace/frontend/src/pages/LandingPage.tsx`): Rewrite the landing page as a dashboard with seven regions: hero query form, market index strip, coverage card, featured tickers grid, sector tiles, recent searches, and stock quick view.
2. **Backend** (`src/api/market_indices.py`): New `GET /api/market/indices` endpoint serving benchmarks from Yahoo Finance with TTL caching, demo-mode static values, and graceful degradation (always 200, warnings on failure).
3. **Hooks** (`workspace/frontend/src/hooks/`): `useMarketIndices`, `useCatalogOverview`, `useStockQuickView` — encapsulate data fetching, abort logic, and TTL behaviour.
4. **API** (`src/api/routes.py`, `src/api/models.py`): New route `/api/market/indices` and response models `MarketIndex`, `MarketIndicesResponse`.
5. **OpenSpec deltas**: Add requirements to `ticker-search-ui`, `rest-api-endpoint`, and `yahoo-finance-acl` capabilities; no existing specs are modified.

## Scope

### In Scope

- Dashboard landing page at `/` with hero stock query, index strip, coverage, featured/sector tiles
- Inline stock quick view (verdict badge, P/E, P/B, ROE, dividend, valuation summary, warnings, CTA)
- Market indices: NIFTY 50, NIFTY BANK, SENSEX, INDIA VIX from Yahoo Finance (`v8/finance/chart`), 60s TTL
- Demo mode: deterministic static values with `source: "demo"`, zero network calls
- URL deep-linking: `/?ticker=SBIN` drives the quick view; shareable and back/forward-safe
- Recent searches: `localStorage` capped at 6, surface on focus, clearable
- All existing routes (`/search`, `/stock/:ticker`) unchanged
- Existing `ticker-search-ui` requirements (debounced typeahead, WAI-ARIA, recent searches, sector filtering) preserved
- Responsive Tailwind styling, keyboard-navigable, touch-friendly

### Out of Scope

- Real-time price history / moving averages
- NIFTY 50 constituent rebalancing
- Authentication or watchlist persistence
- Backend market data pipeline changes beyond the new `/api/market/indices` endpoint
- New data sources beyond Yahoo Finance chart metadata

## Risks

- **Yahoo Finance availability**: The chart endpoint may be rate-limited or require session setup. The design degrades gracefully: live mode returns 200 with warnings when quotes fail; demo mode serves static values.
- **Over-fetch on dashboard mount**: The catalog overview (`/api/tickers`, page=1, page_size=200) reads 200 items from the seed cache — no network required, but adds ~200ms on first visit. This is acceptable for a dashboard landing.
- **URL param confusion**: `/?ticker=SBIN` and `/search?q=SBIN` both work but behave differently (quick view vs. results page). The UI clearly distinguishes them, and the `?ticker` param takes priority for the quick view.

## Success Criteria

- [ ] Dashboard renders at `/` with all seven regions (hero, indices, coverage, featured, sectors, recent, quick view)
- [ ] `/?ticker=SBIN` shows the stock quick view with valuation data and "Open full report →" navigates to `/stock/SBIN`
- [ ] Market index strip shows NIFTY 50, NIFTY BANK, SENSEX, INDIA VIX with live prices when available, demo values otherwise
- [ ] Coverage card shows ticker count and sector distribution from the seed catalog
- [ ] Featured tickers grid shows 4 cards from the catalog; clicking navigates to quick view
- [ ] Sector tiles navigate to `/search?sector=Finance` etc.
- [ ] Recent searches persist in `localStorage`, surface on focus, are clearable
- [ ] Demo mode (`NSEAPP_MODE=demo`) serves static data with no network calls and `source: "demo"` labels
- [ ] Live mode returns 200 OK even when Yahoo Finance is unreachable; per-benchmark warnings are shown
- [ ] All existing tests pass (`npm test -- --run`, `python -m pytest --cov=src --cov-fail-under=85`)
- [ ] `openspec validate --all --strict --no-interactive` passes

## Dependencies

- New backend capability: `specs/rest-api-endpoint/spec.md` — ADDED: `GET /api/market/indices` requirement
- New ACL capability: `specs/yahoo-finance-acl/spec.md` — ADDED: chart-metadata index fetch, never raises, TTL cached
- Updated `ticker-search-ui` — no spec changes required (behaviour preserved)
- Frontend: Tailwind responsive utilities, lucide-react icons, react-router-dom for navigation
