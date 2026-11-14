# Spec: yahoo-finance-acl

**Capability**: `yahoo-finance-acl`
**Change**: `implement-valuation-context`
**Linked Spec**: `nseapp-architecture.md` §1 (Anti-Corruption Layer pattern)
**Constitution**: `plan.md` §2.2 (Anti-Corruption Layer) | `spec.md` §9 (Yahoo Finance as external dependency)

---

## ADDED Requirements

---

### Requirement: YahooFinanceAdapter translates raw Yahoo Finance data into domain value objects

The system SHALL provide a `YahooFinanceAdapter` class whose sole public method is
`fetch_metrics(ticker: Ticker) -> FinancialMetrics`. The adapter MUST fetch live data
from Yahoo Finance via the `yfinance` library and return a fully populated `FinancialMetrics`
aggregate in which every field is a typed domain value object (`PERatio`, `PBRatio`,
`PriceToCashFlow`, `MoneyAmount`, `MetricTimestamp`) — never a raw `float` or `None`.
The `MetricTimestamp` in the returned aggregate MUST reflect the wall-clock time at which
the fetch completed.

#### Scenario: Successful fetch returns a fully populated FinancialMetrics aggregate
- **WHEN** `fetch_metrics(Ticker("SBIN"))` is called and Yahoo Finance returns a complete
  response containing `pe_ratio`, `pb_ratio`, `price_to_cash_flow`, `eps`, and `debt` values
- **THEN** the returned object is a `FinancialMetrics` instance whose `pe_ratio` field is a
  `PERatio`, `pb_ratio` is a `PBRatio`, `price_to_cash_flow` is a `PriceToCashFlow`, `eps`
  and `debt` are `MoneyAmount` instances, and `metric_timestamp` is a `MetricTimestamp`

#### Scenario: MetricTimestamp reflects the time of the fetch
- **WHEN** `fetch_metrics(Ticker("TCS"))` is called and succeeds
- **THEN** `result.metric_timestamp.value` is a `datetime` that falls within one second of
  the wall-clock time recorded immediately before and after the call

#### Scenario: Returned value objects carry the correct numeric values from Yahoo Finance
- **WHEN** Yahoo Finance reports a P/E of `12.5`, a P/B of `0.9`, and a P/CF of `7.2` for
  `Ticker("INFY")`
- **THEN** `result.pe_ratio.value == 12.5`, `result.pb_ratio.value == 0.9`, and
  `result.price_to_cash_flow.value == 7.2`

#### Scenario: Raw yfinance types do not appear in the returned aggregate
- **WHEN** `fetch_metrics` returns a `FinancialMetrics` instance
- **THEN** every field on the aggregate is a domain value object; no field holds a raw Python
  `float`, `int`, or `None`

---

### Requirement: YahooFinanceAdapter retries on transient failures with exponential backoff

The adapter MUST automatically retry failed `yfinance` calls up to a maximum of three total
attempts before giving up. The delay between attempts SHALL follow an exponential backoff
schedule: the first retry waits 1 second after the first failure, and the second retry waits
2 seconds after the second failure. After the third failed attempt the adapter MUST stop
retrying and raise `MetricsFetchError`. The total maximum number of attempts (initial call
plus retries) SHALL be exactly 3.

#### Scenario: First attempt fails, second attempt succeeds — one retry at 1-second delay
- **WHEN** the first call to `yfinance` raises a transient exception and the second call
  succeeds
- **THEN** `fetch_metrics` returns a valid `FinancialMetrics`, and the elapsed time between
  the first failure and the second attempt is at least 1 second

#### Scenario: First two attempts fail, third attempt succeeds — two retries
- **WHEN** the first two calls to `yfinance` raise transient exceptions and the third call
  succeeds
- **THEN** `fetch_metrics` returns a valid `FinancialMetrics` after the second retry, with a
  cumulative delay of at least 3 seconds (1s + 2s)

#### Scenario: All three attempts fail — MetricsFetchError is raised
- **WHEN** all three calls to `yfinance` raise transient exceptions
- **THEN** `fetch_metrics` raises `MetricsFetchError` and does not attempt a fourth call

#### Scenario: No retry occurs on an immediately successful call
- **WHEN** the first call to `yfinance` succeeds without error
- **THEN** `fetch_metrics` returns a valid `FinancialMetrics` with exactly one call to
  `yfinance`, and no sleep delay is introduced

---

### Requirement: YahooFinanceAdapter raises MetricsFetchError on unrecoverable failure

After exhausting all retry attempts the adapter MUST raise `MetricsFetchError`, which SHALL
be a subclass of `ValuationContextError`. The exception message MUST include both the ticker
symbol and a human-readable reason for the failure. The adapter MUST NOT allow the raw
`yfinance` exception to propagate beyond the ACL boundary — it SHALL be caught internally
and translated into `MetricsFetchError`.

#### Scenario: MetricsFetchError is raised after all retries are exhausted
- **WHEN** all three `yfinance` attempts raise exceptions
- **THEN** the exception that propagates to the caller is a `MetricsFetchError`, not any
  `yfinance`-internal exception type

#### Scenario: MetricsFetchError message includes the ticker symbol
- **WHEN** `fetch_metrics(Ticker("SBIN"))` fails after exhausting all retries
- **THEN** the `MetricsFetchError` message contains the string `"SBIN"`

#### Scenario: MetricsFetchError message includes the failure reason
- **WHEN** the underlying `yfinance` call fails with a connection timeout
- **THEN** the `MetricsFetchError` message contains a human-readable description of the
  failure (e.g. `"connection timeout"` or `"fetch failed"`) — not a raw exception repr

#### Scenario: MetricsFetchError is a subclass of ValuationContextError
- **WHEN** a `MetricsFetchError` instance is inspected
- **THEN** `isinstance(error, ValuationContextError)` is `True`

#### Scenario: Raw yfinance exception does not cross the ACL boundary
- **WHEN** `yfinance` raises an internal exception (e.g. `requests.exceptions.ConnectionError`)
- **THEN** that exception class does not appear in the call stack visible to the caller;
  only `MetricsFetchError` is raised

---

### Requirement: YahooFinanceAdapter validates fetched data before constructing domain objects

Before constructing any domain value object the adapter MUST validate the raw data returned
by Yahoo Finance. If any required metric field is `None`, missing from the response, or
carries an outlier value that would violate domain invariants (e.g. P/E ≥ 500), the adapter
MUST raise `MetricsFetchError` without returning a partially constructed `FinancialMetrics`.
All five metric fields (`pe_ratio`, `pb_ratio`, `price_to_cash_flow`, `eps`, `debt`) are
required; the adapter SHALL NOT return a partial aggregate.

#### Scenario: None value for a required metric raises MetricsFetchError
- **WHEN** Yahoo Finance returns `None` for `pe_ratio` while all other fields are valid
- **THEN** `fetch_metrics` raises `MetricsFetchError` before constructing a `FinancialMetrics`

#### Scenario: Missing field in the Yahoo Finance response raises MetricsFetchError
- **WHEN** the raw response from Yahoo Finance omits the `pb_ratio` key entirely
- **THEN** `fetch_metrics` raises `MetricsFetchError` with a message indicating the missing
  field

#### Scenario: Outlier P/E value (>= 500) raises MetricsFetchError
- **WHEN** Yahoo Finance returns a `pe_ratio` of `999.0` (>= 500)
- **THEN** `fetch_metrics` raises `MetricsFetchError` indicating the value is out of the
  acceptable domain range

#### Scenario: Partial data (some fields valid, some None) raises MetricsFetchError
- **WHEN** Yahoo Finance returns valid values for `pe_ratio`, `pb_ratio`, and `eps` but
  returns `None` for `price_to_cash_flow` and `debt`
- **THEN** `fetch_metrics` raises `MetricsFetchError`; no `FinancialMetrics` object is
  returned even though three of five fields are present
