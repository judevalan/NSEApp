# NSEApp Rewrite Specification

Version: `rewrite-spec-v0.1.0`

## 1. Purpose and Scope

NSEApp is a personal browser application for analyzing NSE-listed stocks from a ticker symbol. It fetches live financial data, classifies valuation using four authoritative thresholds, explains each metric, displays warnings, shows one year of historical financial metrics, and provides relevant news article links with short summaries.

The rewrite is a complete replacement. It does not preserve API compatibility, storage compatibility, or the existing deployment shape. The current application is a source of domain examples and regression evidence.

Out of scope for the initial rewrite: authentication, multi-user workflows, payments, global exchanges, portfolio execution, automated trading, and BUY/HOLD/SELL recommendations.

## 2. Ubiquitous Language

| Term | Meaning |
|---|---|
| NSE ticker | Uppercase symbol identifying an NSE-listed stock, mapped to Yahoo Finance with the `.NS` suffix |
| Current metric | A financial metric fetched for the requested stock during the current analysis |
| Historical metric | A dated metric value returned by the provider for the previous year |
| Metric assessment | PASS, FAIL, UNAVAILABLE, or WARNING state for one metric |
| Valuation classification | UNDERVALUED, FAIRLY_VALUED, or OVERVALUED |
| Warning | Information that limits interpretation without necessarily preventing a result |
| Provider | External adapter supplying market, financial, historical, or news data |
| Analysis | A complete response for one ticker, including metrics, classification, explanations, warnings, history, and news |

## 3. Core Workflow

1. User enters an NSE ticker.
2. The UI validates and normalizes the ticker, then offers local-catalog autocomplete.
3. The backend fetches current data live for every submitted query.
4. The backend fetches up to one year of historical financial metrics using the provider's available granularity.
5. The valuation domain evaluates each authoritative metric independently.
6. The response includes an overall classification, per-metric explanations, confidence/alignment information, warnings, historical data, and news links with short summaries.
7. The browser stores recent searches in localStorage.

## 4. Authoritative Valuation Rules

A metric passes only when the strict condition is true:

- P/E `< 15`
- P/B `< 1`
- P/CF `< 5`
- Absolute debt `< INR 5,000,000,000` (INR 5 billion)

`UNDERVALUED` is possible only when all four metrics pass. `FAIRLY_VALUED` is the provisional classification for mixed available results. `OVERVALUED` is used when multiple available metrics fail. The exact multiple-failure boundary must be made explicit in the domain implementation and covered by tests before coding begins; it must not be inferred from a UI label.

Unavailable metrics do not automatically fail the analysis. The system classifies from available metrics and displays a prominent incomplete-data warning. The classification must identify that it is provisional.

## 5. Metric Explanations and Warnings

Each metric explanation contains its value, threshold, state, and reason. Example: `P/E 12.4 passes the threshold of 15, supporting an undervalued interpretation.`

Warnings may include negative EPS, missing or negative cash flow, missing debt or ratio data, stale data, extreme values, newly listed stocks with insufficient history, financial-sector interpretation limits, and provider or rate-limit failures. Warnings are additional information and must not be conflated with PASS/FAIL state.

## 6. Data and News

Yahoo Finance NSE symbols are the initial market-data source. Provider-specific formats are isolated behind an adapter. News may use any available provider and must return article title, URL, source, publication date when available, and a short summary. News is informational context, not a sentiment or trade recommendation.

## 7. User Experience

The browser UI is a focused single-page analysis workspace containing ticker search, recent searches, company identity, classification, four metric explanations, prominent warnings, separate historical charts for all available financial metrics, and news links. Current metric failure and historical-chart failure are independent states.

## 8. Quality Attributes

- Live query path is observable and reports provider failures clearly.
- Domain logic is deterministic and testable without network access.
- The initial deployment is local-first.
- Interfaces allow future providers, persistence, and service extraction without changing the valuation domain.
- The application clearly states that output is analytical information, not financial advice.
