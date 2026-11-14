# stock-query-service Specification

## Purpose
Defines the orchestration boundary that answers a single query: "what is the current,
live-backed picture for ticker X?". `StockQueryService.query()` runs the stock, valuation,
and news contexts in sequence, tolerates degraded live data (falling back to cached or
price-only results with confidence and warnings), and returns one `StockQueryResult`
carrying stock, metrics, valuation, and data-freshness metadata.
## Requirements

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

---

### Requirement: StockQueryService raises StockNotFoundError for unknown tickers

`StockQueryService.query` MUST raise `StockNotFoundError(ticker)` whenever
`stock_repo.find_by_ticker` returns `None`. The exception message MUST include
the ticker symbol that was queried. `StockNotFoundError` MUST NOT subclass
`HTTPException` or any other transport-layer exception — it SHALL be a plain
domain exception so that it remains transport-agnostic.

#### Scenario: Exception message contains the queried ticker

- WHEN `query("BOGUS")` is called and `stock_repo` returns `None`
- THEN `StockNotFoundError` is raised
- THEN `str(exception)` contains `"BOGUS"`

#### Scenario: StockNotFoundError is not an HTTPException

- WHEN `StockNotFoundError` is inspected at import time
- THEN it does NOT inherit from `fastapi.HTTPException` or `starlette.exceptions.HTTPException`
- THEN it CAN be raised and caught in a pure-Python unit test with no FastAPI runtime

#### Scenario: Valuation service is never called when stock is not found

- WHEN `query("MISSING")` raises `StockNotFoundError`
- THEN the mock/spy on `valuation_service.assess_stock` records zero calls
- THEN no warnings are appended (the result object is never constructed)

---

### Requirement: StockQueryService returns partial result with warnings on service degradation

When `ValuationService.assess_stock` raises `MetricsNotFoundError`, the service MUST NOT
propagate the exception. Instead it MUST set `valuation=None` in the result, append a
descriptive warning to `warnings`, and continue to construct and return `StockQueryResult`.
The `warnings` field of `StockQueryResult` MUST always be a `list[str]` — it MUST NEVER be
`None`, even when no warnings are present.

#### Scenario: Valuation failure yields null valuation with non-empty warnings

- WHEN `valuation_service.assess_stock` raises `MetricsNotFoundError` for ticker `"WIPRO"`
- THEN `result.valuation` is `None`
- THEN `result.warnings` is a `list` with at least one entry
- THEN the warning text mentions metrics or valuation being unavailable

#### Scenario: warnings list is empty list (not None) on full success

- WHEN all three bounded contexts succeed without error (ignoring the always-present news stub warning)
- THEN `result.warnings` is a `list` instance
- THEN `result.warnings is not None` evaluates to `True`

#### Scenario: Multiple degradations accumulate multiple warnings

- WHEN both the valuation service raises `MetricsNotFoundError` AND the news stub is active
- THEN `result.warnings` contains at least two entries (one per degradation)
- THEN the result is still returned successfully

---

### Requirement: StockQueryResult is a plain dataclass independent of FastAPI/Pydantic

`StockQueryResult` MUST be implemented as a standard Python `@dataclass`. It MUST have the
following fields: `stock` (`dict`), `metrics` (`Optional[dict]`),
`valuation` (`Optional[dict]`), `news` (`Optional[list]`), `data_freshness`
(`Optional[dict]`), `warnings` (`list[str]`). The module `stock_query_service.py`
MUST NOT contain any import of `fastapi`, `pydantic`, or any HTTP-layer module as
long as it only ships the pure orchestration logic, ensuring the service layer is
independently testable.

#### Scenario: StockQueryResult can be instantiated in a plain Python test

- WHEN `StockQueryResult` is imported and instantiated with a fake `Stock` and `None` valuation
- THEN no `ImportError` related to FastAPI or Pydantic occurs
- THEN the instance attributes match the values passed to the constructor

#### Scenario: stock_query_service.py contains no FastAPI or Pydantic imports

- WHEN the source file `stock_query_service.py` is statically analysed
- THEN no line matches `import fastapi`, `from fastapi`, `import pydantic`, or `from pydantic`
- THEN the module can be imported in an environment where FastAPI is not installed

#### Scenario: All declared fields are present on the dataclass

- WHEN a `StockQueryResult` instance is created
- THEN `hasattr(result, "stock")` is `True`
- THEN `hasattr(result, "metrics")` is `True`
- THEN `hasattr(result, "valuation")` is `True`
- THEN `hasattr(result, "news")` is `True`
- THEN `hasattr(result, "warnings")` is `True`
- THEN `hasattr(result, "data_freshness")` is `True`

#### Scenario: Optional fields accept None without error

- WHEN `StockQueryResult` is instantiated with `metrics=None`, `valuation=None`, `news=None`, `data_freshness=None`
- THEN no `TypeError` or `ValidationError` is raised
- THEN `result.valuation is None` evaluates to `True`

#### Scenario: Degraded live data resolves to partial metrics with a warning

- WHEN a live query returns data where `missing_fields` is non-empty (e.g. only `priceToFreeCashflow` missing for "SBIN")
- THEN `result.metrics.confidence` is below `1.0`
- THEN `result.metrics.missing_fields` lists the missing field keys
- THEN `result.valuation.score` is `None`
- THEN `result.valuation.reason` is a string explaining the degraded state
- THEN `result.warnings` contains at least one entry referencing the missing fields
- THEN `result.data_freshness.metrics_age_minutes` is populated when live metrics carry a timestamp
