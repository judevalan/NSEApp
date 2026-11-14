# NSEApp Rewrite Tasks

Version: `rewrite-tasks-v0.1.0`

## Phase 0: Domain Foundation

- [ ] Define immutable NSE ticker value object and local catalog contract. (spec 2, plan 3)
- [ ] Define metric value objects supporting missing, negative, stale, and outlier states. (spec 4-5)
- [x] Implement threshold policy: P/E `<15`, P/B `<1`, P/CF `<5`, debt `<INR 5B`. (spec 4)
- [ ] Implement per-metric assessment and explanation objects. (spec 5)
- [ ] Implement classification and provisional incomplete-data behavior. (spec 4)
- [ ] Implement deterministic confidence/alignment calculation and document its formula. (spec 4, plan 3)

## Phase 1: Provider and Application Layer

- [ ] Define `MarketDataProvider`, `NewsProvider`, and `TickerCatalog` ports. (plan 3)
- [ ] Implement Yahoo Finance `.NS` adapter for current metrics. (spec 6)
- [ ] Implement Yahoo Finance one-year historical metrics adapter using provider-native granularity. (spec 6)
- [ ] Implement local bundled NSE ticker catalog and autocomplete query. (plan 3)
- [ ] Implement news adapter returning links, source/date, and short summaries. (spec 6)
- [ ] Implement analysis orchestration with independent current, history, and news failure states. (spec 3, 7)
- [ ] Expose a typed FastAPI analysis endpoint for one NSE ticker. (plan 1)

## Phase 2: Browser Experience

- [ ] Build React ticker search with autocomplete and validation. (spec 3, 7)
- [ ] Add recent searches using localStorage. (spec 3, 7)
- [ ] Render classification, provisional indicator, and analytical-information disclaimer. (spec 7-8)
- [ ] Render four metric panels with value, threshold, state, and explanation. (spec 5)
- [ ] Render prominent warnings independently from metric panels. (spec 5, 7)
- [ ] Render separate one-year charts for all available historical metrics. (spec 7)
- [ ] Render news links and short summaries with independent loading/error state. (spec 6-7)

## Phase 3: Verification and Hardening

- [ ] Add provider contract tests with deterministic fake responses.
- [ ] Add opt-in live Yahoo Finance tests excluded from the normal suite.
- [ ] Add API integration tests for complete, partial, and provider-failure analyses.
- [ ] Add browser tests for search, recent history, explanations, warnings, charts, and news states.
- [ ] Run accessibility, lint, typecheck, backend tests, and frontend build.
- [ ] Record discoveries and amendments before introducing persistence, caching, or service extraction.

## Definition of Done

A task is complete only when its linked specification is implemented, its focused test passes, its failure behavior is represented, and the constitution reference appears in the change description or test name. No task may silently change threshold semantics.
