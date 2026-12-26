# Tasks: Enhance Landing Page as Dashboard

Each task is checked only when the behaviour is specified, implemented, and covered by a test.

## Specification

- [ ] Add `rest-api-endpoint` delta for `GET /api/market/indices` endpoint with `MarketIndicesResponse` model
- [ ] Add `yahoo-finance-acl` delta for chart-metadata index fetch, TTL caching, never raises
- [ ] Add `ticker-search-ui` delta for dashboard stock query behaviour and deep-linked quick view
- [ ] Add frontend: rewrite `LandingPage.tsx` as dashboard with 7 regions
- [ ] Add hook: `useMarketIndices` with TTL-aware fetch and abort
- [ ] Add hook: `useCatalogOverview` with total, sectors, sector_counts, featured_tickers
- [ ] Add hook: `useStockQuickView` with on-demand stock data fetch
- [ ] Add components: `MarketIndexStrip`, `StockQuickView`, coverage card, sector tiles
- [ ] Update `TickerSearchBox` to support direct ticker Enter and quick-view integration
- [ ] Verify demo mode (`NSEAPP_MODE=demo`) serves static indices + catalog data, zero network
- [ ] Verify live mode returns 200 with warnings when Yahoo Finance unavailable
- [ ] Run `openspec validate --all --strict --no-interactive` — all 28 specs pass
- [ ] Run `python -m pytest --cov=src --cov-fail-under=85` — coverage ≥ 85%
- [ ] Run `npm test -- --run` — all frontend tests pass
- [ ] Run `npm run build` — TypeScript compiles with no errors

## API Surface

- `GET /api/market/indices` → `MarketIndicesResponse`
  - Always 200 OK
  - `indices`: list of `MarketIndex` (value, change, change_pct, source, as_of)
  - `warnings`: per-benchmark messages when quote fetch failed
  - Demo mode: static values, `source: "demo"`
  - Live mode: best-effort from Yahoo Finance chart metadata

## Observability

- Frontend: index strip shows "Live data" or "Demo indicators shown when live unavailable"
- Warnings panel on index strip + quick view when per-benchmark failures occur
- Error retry buttons on index strip and quick view (3s backoff)
