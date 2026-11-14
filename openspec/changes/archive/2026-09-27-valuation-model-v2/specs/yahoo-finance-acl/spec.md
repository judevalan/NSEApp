## MODIFIED Requirements

### Requirement: YahooFinanceClient fetches live data via a managed Yahoo session

The system SHALL provide a `YahooFinanceClient` (the anti-corruption layer) that accepts
a ticker symbol and returns domain value objects plus a real-time market price. The client
MUST manage a Yahoo Finance session: it SHALL obtain a cookie, fetch a crumb from
`/v1/test/getcrumb`, and reuse that authenticated session for subsequent `quoteSummary`
requests. The client MUST NOT import or use the third-party `yfinance` library.

The client SHALL extract `assetProfile.industry` in addition to `assetProfile.sector`, and
SHALL promote every field required by the valuation model out of the raw extraction and onto
the typed `FinancialMetrics` aggregate: `marketCap`, `sector`, `industry`, `regularMarketPrice`,
`sharesOutstanding`, `freeCashflow`, `bookValue`, `dividendYield`, `beta`, `returnOnEquity`,
`profitMargins`, `revenueGrowth`, and `earningsGrowth`. These MUST NOT be delivered only in
an untyped passthrough dict, because the valuation model reads them as typed attributes.

The `quoteSummary` module list MUST include `earningsTrend` (or an equivalent module) so that
forward earnings per share is available for the peer-implied fair value; when it is absent,
forward earnings MUST be reported as unavailable rather than substituted with trailing
earnings. The client MUST NOT fabricate values for absent fields: an absent input MUST be
reported as unavailable with a reason, and MUST NOT be replaced with zero or a placeholder.

#### Scenario: quoteSummary returns full metrics through an authenticated session

- **WHEN** `YahooFinanceClient.fetch_quote("SBIN.NS")` is called after the session obtains a
  cookie and crumb
- **THEN** the returned result carries typed value objects for P/E, P/B, P/CF, EPS, and
  debt
- **THEN** no `yfinance` module is imported during the fetch

#### Scenario: Sector and industry are both extracted

- **WHEN** `assetProfile` supplies `sector` and `industry` for a ticker
- **THEN** the returned result carries both `sector` and `industry`
- **THEN** both are propagated onto the `FinancialMetrics` aggregate as typed attributes

#### Scenario: Size and cash-flow fields reach the aggregate

- **WHEN** a quote supplies `marketCap`, `freeCashflow`, `sharesOutstanding`, and
  `bookValue`
- **THEN** the `FinancialMetrics` aggregate carries each as a typed attribute
- **THEN** the fields are not present only in an untyped passthrough dict

#### Scenario: Chart endpoint supplies real-time price

- **WHEN** the client fetches a ticker for which `quoteSummary` is rejected
- **THEN** the client falls back to `v8/finance/chart` for the current market price and
  derives available metrics from the chart meta
- **THEN** the result carries a confidence score below `1.0` when metrics are missing
- **THEN** sector-dependent fields are reported as unavailable rather than defaulted

#### Scenario: Partial data is surfaced with a confidence score

- **WHEN** Yahoo returns data missing P/CF but with P/E, P/B, EPS, and debt present
- **THEN** the result is returned with a confidence score reflecting the missing field
- **THEN** the missing field is exposed in the result's `missing_fields` list

#### Scenario: Absent field is not coerced to a placeholder

- **WHEN** Yahoo returns no `totalDebt` for a ticker
- **THEN** debt is reported as unavailable with a reason on the aggregate
- **THEN** no `Debt(0)` placeholder is substituted
- **THEN** the aggregate remains distinguishable from a genuinely debt-free issuer

#### Scenario: Absent forward earnings is not back-filled with trailing earnings

- **WHEN** the `earningsTrend` module yields no forward earnings estimate
- **THEN** forward earnings is reported as unavailable
- **THEN** the peer-implied fair value is reported as unavailable rather than computed from
  trailing earnings

#### Scenario: A snapshot with P/E and P/B absent is still built

- **WHEN** Yahoo returns a quote with no `trailingPE` and no `priceToBook` but with valid
  EPS, debt, and price
- **THEN** the `FinancialMetrics` aggregate is constructed with P/E and P/B recorded as
  unavailable
- **THEN** the aggregate is not discarded
