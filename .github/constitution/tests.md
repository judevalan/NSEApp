# NSEApp Rewrite Test Strategy

Version: `rewrite-tests-v0.1.0`

## 1. TDD: Domain Tests

Write failing tests before implementation for:

- Ticker normalization and rejection of invalid/non-NSE input
- Strict threshold boundaries: 15, 1, 5, and INR 5,000,000,000 do not pass because rules use `<`
- All-four-pass classification as `UNDERVALUED`
- Mixed available metrics as `FAIRLY_VALUED`
- Multiple available failures as `OVERVALUED`
- Missing metrics producing a provisional classification and prominent warning
- Negative EPS, negative/unavailable cash flow, missing values, stale values, and outliers producing warnings
- Explanation text containing actual value, threshold, state, and reason
- Deterministic confidence/alignment calculation

The domain tests must run without a network, browser, database, or framework.

## 2. ATDD: Provider and API Contracts

Using fake provider responses, verify:

- `.NS` ticker translation and NSE-only validation
- Current metric response mapping into domain values
- One-year historical mapping while preserving provider-native dates/granularity
- Missing Yahoo fields become typed unavailable values rather than crashes
- Current metrics can succeed while history fails
- Current metrics can succeed while news fails
- Provider rate limits and transport failures become useful warnings or explicit API errors
- API response contains classification, four metric assessments, warnings, historical series, and news links

Live Yahoo Finance tests are opt-in, marked slow/external, and never required for ordinary development or CI.

## 3. BDD: Browser Scenarios

### Complete analysis

Given a valid NSE ticker, when the user submits it, then the page shows company identity, classification, four metric explanations, one-year charts, news links, and the analytical-information disclaimer.

### Autocomplete and recent searches

Given the local NSE catalog, when the user types a ticker fragment, then matching suggestions appear. After a successful query, the ticker appears in recent searches and remains after reload through localStorage.

### Partial metrics

Given a provider response missing one metric, when analysis completes, then available metrics and their explanations render, the classification is marked provisional, and a prominent incomplete-data warning appears.

### Independent failures

Given current metrics succeed but historical data fails, then the valuation remains visible while charts show an independent error state. Given news fails, then financial analysis remains visible and the news region explains its unavailable state.

### Boundary behavior

Given a metric exactly equal to its threshold, then it is displayed as FAIL because each authoritative rule is strict.

## 4. Regression and Quality Gates

- Backend unit and integration tests pass.
- Frontend lint, typecheck, build, and browser tests pass.
- No domain test depends on live provider availability.
- API and UI never present a missing metric as zero.
- Charts do not mix incompatible units on a shared axis.
- Accessibility checks cover keyboard ticker search, loading/error announcements, links, and chart alternatives.
- Each implementation change maps to a constitution section and updates tests when behavior changes.
