# NSEApp Rewrite Architecture Plan

Version: `rewrite-plan-v0.1.0`

## 1. Intentional Architecture

Start as a modular monolith with explicit boundaries:

```text
React + TypeScript + Vite
          |
        FastAPI
          |
  Analysis application service
     |       |        |
  Market  Valuation  News ports
 provider   domain   provider
     |
Yahoo Finance adapter
```

The domain layer must not import FastAPI, React, Yahoo Finance, HTTP clients, or persistence libraries.

## 2. Bounded Contexts

### Analysis Orchestration
Coordinates ticker validation, live provider calls, valuation, historical data, warnings, and response assembly. It owns no valuation rules.

### Market Data
Owns NSE ticker normalization, company identity, current financial metrics, historical metric points, freshness, and provider translation. Yahoo Finance is an anti-corruption layer behind ports.

### Valuation
Owns immutable metric values, threshold policy, metric assessments, classification, confidence/alignment calculation, and human-readable explanations. The first strategy is `NseThresholdValuationStrategy`.

### News
Owns article-link normalization and short summaries. It must remain optional so news failure does not invalidate financial analysis.

### Browser Experience
Owns search interaction, recent-search localStorage, loading/error states, chart rendering, and presentation. It does not duplicate valuation calculations.

## 3. Ports and Adapters

Required ports:

- `MarketDataProvider`: current quote/fundamentals and one-year historical metrics
- `NewsProvider`: relevant articles and summaries
- `TickerCatalog`: local bundled NSE autocomplete catalog
- `AnalysisService`: application-facing use case

Initial adapters:

- Yahoo Finance market-data adapter using `.NS` symbols
- Free news adapter selected behind `NewsProvider`
- Versioned local NSE catalog asset
- In-memory/local browser recent-search storage

No MongoDB, Redis, or InfluxDB is required for the first rewrite. A future repository interface may add persistence after evidence demonstrates value.

## 4. Data Semantics

Every ticker query fetches current data live. Historical data requests cover one year and preserve whatever granularity the provider returns. Current analysis may be successful while historical data or news is independently unavailable.

The backend returns typed states rather than hiding missing values. Provider failures become domain-facing warnings where possible; transport failures remain explicit API errors.

## 5. Frontend Composition

The page is organized as a working analysis surface:

1. Ticker search and autocomplete
2. Recent searches
3. Company identity and last-updated state
4. Overall classification and provisional-data indicator
5. Four metric assessment panels
6. Additional warnings
7. Separate charts for all available historical financial metrics
8. News article links and summaries

Charts use separate units and must not combine ratios, currency, and EPS on one axis.

## 6. Evolutionary Architecture

The first implementation deliberately avoids distributed infrastructure. Future changes may introduce persistent historical storage, provider failover, background refresh, or service extraction only after a measured need and constitution amendment.

Reversible decisions remain behind ports. Irreversible domain decisions, especially threshold semantics and missing-data behavior, require a spec and test update before implementation.

## 7. Security and Safety

No user authentication is required initially. Secrets must remain outside source control. Provider credentials, if later required, are injected through environment configuration. The UI and API must identify the output as analytical information and not financial advice.
