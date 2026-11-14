## MODIFIED Requirements

### Requirement: StockQueryService orchestrates all three bounded contexts

`StockQueryService` SHALL expose a single public method
`query(ticker_symbol: str) -> StockQueryResult` that orchestrates the stock, valuation, and
news bounded contexts in sequence. It MUST call `stock_repo.find_by_ticker` first; if the
result is `None` it MUST raise `StockNotFoundError`. It MUST then assemble a
`ValuationRequest` and call the valuation service. Assembling the request is the service's
responsibility, and it MUST include: the `FinancialMetrics` snapshot, a `StockProfile`
carrying the stock's sector, industry and market capitalisation, the `PeerGroup` resolved via
the peer group resolver, and the `MarketEnvironment` resolved via the market environment
provider. If the `MetricsNotFoundError` is raised it MUST set `valuation=None` and append a
human-readable warning.

The peer group and market environment resolution MUST be injected collaborators rather than
direct construction inside the method, so that the service remains testable and so that
`app.dependency_overrides` can substitute fakes. Peer resolution failure MUST NOT fail the
request: when the peer group cannot be resolved the service MUST pass an empty peer group,
and the resulting assessment MUST still be produced from the non-relative signals. The
service MUST NOT itself perform any HTTP call; all fetching remains behind the injected
repositories and providers.

When live valuation data is degraded but present, the service MUST resolve quality metadata
(`confidence`, `missing_fields`, `source`), attach price-only metrics when a full aggregate
could not be built, set the valuation `score` to `None` with a human-readable `reason`, and
append a data-quality warning referencing the missing fields. It MUST call the news context
and append a Phase 0 warning when live news is pending or unavailable.

The returned `StockQueryResult` dataclass MUST contain: `stock`, `metrics` (Optional dict),
`valuation` (Optional dict), `news` (list), `warnings` (list[str]), and `data_freshness`
(Optional dict carrying `metrics_age_minutes` and `cached`). The `valuation` dict MUST carry
the enriched assessment: `score`, `reason`, `confidence`, `intrinsic_value`,
`intrinsic_low`, `intrinsic_high`, `upside_pct`, `composite_score`, `contributions`,
`method_weights`, `peer_percentiles`, `data_coverage`, and `dcf_assumptions`. The `stock`
dict MUST additionally carry `industry` when the sector is known.

#### Scenario: Happy-path query returns fully populated result

- WHEN `query("SBIN")` is called and both `stock_repo` and `valuation_service` succeed
- THEN the returned `StockQueryResult.stock` is the `Stock` object from the repository
- THEN `StockQueryResult.valuation` is the `ValuationAssessment` returned by the valuation
  service
- THEN `StockQueryResult.news` is `[]` (Phase 0 stub)
- THEN `StockQueryResult.warnings` contains exactly one entry referencing "Phase 0" or "news"
- THEN `StockQueryResult.data_freshness` is populated (not `None`)

#### Scenario: The service assembles a complete ValuationRequest

- WHEN `query("TCS")` is called successfully
- THEN the request passed to the valuation service carries `metrics`, `stock_profile`,
  `peer_group`, and `market_environment`
- THEN the `stock_profile` carries the ticker's sector, industry, and market capitalisation
- THEN no HTTP call is made by the service itself

#### Scenario: Peer resolution failure degrades rather than fails the request

- WHEN the injected peer group resolver returns an empty peer group for `"TCS"`
- THEN the request is still assembled and the assessment is still produced
- THEN the relative signals are reported as unavailable
- THEN no exception propagates to the caller

#### Scenario: Missing market environment degrades rather than fails the request

- WHEN the injected market environment provider returns `None`
- THEN the request carries a `market_environment` of `None`
- THEN the assessment is still produced
- THEN the valuation dict reports that no discount rate was available

#### Scenario: Enriched valuation fields are mapped onto the response

- WHEN `query("SBIN")` returns an assessment carrying an intrinsic value
- THEN the `valuation` dict includes `intrinsic_value`, `intrinsic_low`, `intrinsic_high`,
  `upside_pct`, `composite_score`, `contributions`, `method_weights`, `peer_percentiles`,
  `data_coverage`, and `dcf_assumptions`
- THEN absent numeric fields are `None` rather than `0`

#### Scenario: Unknown ticker causes immediate StockNotFoundError

- WHEN `query("UNKNOWN")` is called and `stock_repo.find_by_ticker` returns `None`
- THEN `StockNotFoundError` is raised before `valuation_service` is ever called
- THEN the raised exception message includes the string `"UNKNOWN"`

#### Scenario: Valuation failure produces partial result with warning

- WHEN `query("TCS")` is called, the stock is found, but `valuation_service.assess_stock`
  raises `MetricsNotFoundError`
- THEN `StockQueryResult.valuation` is `None`
- THEN `StockQueryResult.warnings` is non-empty and the first entry describes the missing
  metrics
- THEN the method returns normally (no exception propagates to the caller)

#### Scenario: News stub always appends a Phase 0 warning

- WHEN any valid `query(ticker_symbol)` call completes successfully
- THEN `StockQueryResult.news` is an empty list
- THEN `StockQueryResult.warnings` contains at least one entry that references "Phase 0" or
  "news unavailable"
