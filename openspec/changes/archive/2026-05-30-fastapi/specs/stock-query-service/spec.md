# Capability: stock-query-service

**Constitution**: plan.md §3.1, spec.md §7-8

---

## ADDED Requirements

### Requirement: StockQueryService orchestrates all three bounded contexts

`StockQueryService` SHALL expose a single public method `query(ticker_symbol: str) -> StockQueryResult`
that orchestrates the stock, valuation, and news bounded contexts in sequence. It MUST call
`stock_repo.find_by_ticker` first; if the result is `None` it MUST raise `StockNotFoundError`.
It MUST then call `valuation_service.assess_stock`; if `MetricsNotFoundError` is raised it MUST
set `valuation=None` and append a human-readable warning. It MUST call the news stub, which
returns `[]`, and MUST append a Phase 0 warning noting that live news is pending. The returned
`StockQueryResult` dataclass MUST contain: `stock`, `valuation` (Optional),
`news` (list), `warnings` (list[str]), and `data_freshness`.

#### Scenario: Happy-path query returns fully populated result

- WHEN `query("SBIN")` is called and both `stock_repo` and `valuation_service` succeed
- THEN the returned `StockQueryResult.stock` is the `Stock` object from the repository
- THEN `StockQueryResult.valuation` is the `ValuationAssessment` returned by the valuation service
- THEN `StockQueryResult.news` is `[]` (Phase 0 stub)
- THEN `StockQueryResult.warnings` contains exactly one entry referencing "Phase 0" or "news"
- THEN `StockQueryResult.data_freshness` is populated (not `None`)

#### Scenario: Unknown ticker causes immediate StockNotFoundError

- WHEN `query("UNKNOWN")` is called and `stock_repo.find_by_ticker` returns `None`
- THEN `StockNotFoundError` is raised before `valuation_service` is ever called
- THEN the raised exception message includes the string `"UNKNOWN"`

#### Scenario: Valuation failure produces partial result with warning

- WHEN `query("TCS")` is called, the stock is found, but `valuation_service.assess_stock` raises `MetricsNotFoundError`
- THEN `StockQueryResult.valuation` is `None`
- THEN `StockQueryResult.warnings` is non-empty and the first entry describes the missing metrics
- THEN the method returns normally (no exception propagates to the caller)

#### Scenario: News stub always appends a Phase 0 warning

- WHEN any valid `query(ticker_symbol)` call completes successfully
- THEN `StockQueryResult.news` is an empty list
- THEN `StockQueryResult.warnings` contains at least one entry that references "Phase 0" or "news unavailable"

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
following fields: `stock` (`Stock`), `valuation` (`Optional[ValuationAssessment]`),
`news` (`list`), `warnings` (`list[str]`), `metrics_age_minutes` (`Optional[float]`),
`news_age_minutes` (`Optional[float]`). The module `stock_query_service.py` MUST NOT
contain any import of `fastapi`, `pydantic`, or any HTTP-layer module, ensuring the
service layer is independently testable.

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
- THEN `hasattr(result, "valuation")` is `True`
- THEN `hasattr(result, "news")` is `True`
- THEN `hasattr(result, "warnings")` is `True`
- THEN `hasattr(result, "metrics_age_minutes")` is `True`
- THEN `hasattr(result, "news_age_minutes")` is `True`

#### Scenario: Optional fields accept None without error

- WHEN `StockQueryResult` is instantiated with `valuation=None`, `metrics_age_minutes=None`, `news_age_minutes=None`
- THEN no `TypeError` or `ValidationError` is raised
- THEN `result.valuation is None` evaluates to `True`
