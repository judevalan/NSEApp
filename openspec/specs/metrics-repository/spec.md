# metrics-repository Specification

## Purpose
Defines the canonical `MetricsRepository` abstract interface (get_latest, get_timeseries,
save) that every metrics adapter — Live, Caching, InfluxDB, and InMemory — implements, so
callers depend on the storage-neutral contract instead of any concrete backend. The
canonical LiveAdapter is evaluated in the LiveMetricsRepository spec against the Yahoo
Finance client.
## Requirements
### Requirement: MetricsRepository defines an abstract interface for metrics data access

The system SHALL provide a `MetricsRepository` abstract base class (ABC) that declares the
full contract for financial metrics persistence without coupling callers to any specific
storage technology. The ABC MUST declare three `@abstractmethod` operations:
`get_latest(ticker: Ticker) -> Optional[FinancialMetrics]`,
`get_timeseries(ticker: Ticker, start: datetime, end: datetime) -> List[FinancialMetrics]`,
and `save(metrics: FinancialMetrics) -> None`. Any class that inherits from
`MetricsRepository` without implementing all three abstract methods MUST raise `TypeError`
on instantiation.

#### Scenario: Incomplete subclass raises TypeError on instantiation
- **WHEN** a class inherits from `MetricsRepository` but omits one or more of the three
  abstract methods
- **THEN** attempting to instantiate the subclass raises a `TypeError`

#### Scenario: Interface declares get_latest
- **WHEN** the `MetricsRepository` ABC is inspected
- **THEN** `get_latest` is listed in `MetricsRepository.__abstractmethods__`

#### Scenario: Interface declares get_timeseries
- **WHEN** the `MetricsRepository` ABC is inspected
- **THEN** `get_timeseries` is listed in `MetricsRepository.__abstractmethods__`

#### Scenario: Interface declares save
- **WHEN** the `MetricsRepository` ABC is inspected
- **THEN** `save` is listed in `MetricsRepository.__abstractmethods__`

---

### Requirement: get_latest returns the most recent FinancialMetrics for a ticker

The system SHALL implement `get_latest(ticker: Ticker) -> Optional[FinancialMetrics]` such
that it returns the `FinancialMetrics` snapshot with the latest `MetricTimestamp` for the
given ticker when one or more snapshots exist, and `None` when no snapshots exist for
that ticker.

#### Scenario: Returns FinancialMetrics when metrics exist for that ticker
- **WHEN** a `FinancialMetrics` snapshot for `Ticker("SBIN")` has been saved and
  `get_latest(Ticker("SBIN"))` is called
- **THEN** the return value is a `FinancialMetrics` instance (not `None`)

#### Scenario: Returns None when no metrics exist for that ticker
- **WHEN** no `FinancialMetrics` snapshot for `Ticker("UNKNOWN")` has been saved and
  `get_latest(Ticker("UNKNOWN"))` is called
- **THEN** the return value is `None`

#### Scenario: Returns the most recent snapshot when multiple exist
- **WHEN** two `FinancialMetrics` snapshots for `Ticker("TCS")` are saved — one with an
  earlier `MetricTimestamp` and one with a later `MetricTimestamp` — and
  `get_latest(Ticker("TCS"))` is called
- **THEN** the returned snapshot's `MetricTimestamp` matches the later timestamp

---

### Requirement: get_timeseries returns all metrics within a time range

The system SHALL implement
`get_timeseries(ticker: Ticker, start: datetime, end: datetime) -> List[FinancialMetrics]`
such that it returns all `FinancialMetrics` snapshots for the given ticker whose
`MetricTimestamp` falls within the inclusive range `[start, end]`, ordered by timestamp
ascending. When no snapshots exist within the range the method SHALL return an empty list.

#### Scenario: Returns snapshots ordered by timestamp ascending
- **WHEN** three `FinancialMetrics` snapshots for `Ticker("INFY")` are saved with
  timestamps t1 < t2 < t3 and `get_timeseries(Ticker("INFY"), t1, t3)` is called
- **THEN** the returned list contains all three snapshots in ascending timestamp order
  (t1, t2, t3)

#### Scenario: Returns empty list when no metrics exist in the range
- **WHEN** no `FinancialMetrics` snapshots exist for `Ticker("HDFCBANK")` within the
  queried range and `get_timeseries(Ticker("HDFCBANK"), start, end)` is called
- **THEN** the return value is an empty list `[]`

#### Scenario: start bound is inclusive
- **WHEN** a `FinancialMetrics` snapshot exists with `MetricTimestamp` exactly equal to
  `start` and `get_timeseries(ticker, start, end)` is called
- **THEN** that snapshot is included in the returned list

#### Scenario: end bound is inclusive
- **WHEN** a `FinancialMetrics` snapshot exists with `MetricTimestamp` exactly equal to
  `end` and `get_timeseries(ticker, start, end)` is called
- **THEN** that snapshot is included in the returned list

#### Scenario: Snapshots outside the range are excluded
- **WHEN** a snapshot exists with a `MetricTimestamp` strictly before `start` and another
  strictly after `end`, and `get_timeseries(ticker, start, end)` is called
- **THEN** neither out-of-range snapshot appears in the returned list

---

### Requirement: save persists a FinancialMetrics snapshot

The system SHALL implement `save(metrics: FinancialMetrics) -> None` such that after the
call the snapshot is durably stored and retrievable via `get_latest()` and
`get_timeseries()`. Saving multiple snapshots for the same ticker MUST NOT overwrite
earlier ones; every saved snapshot SHALL be individually retained so that time-series
queries return the full history.

#### Scenario: After save, get_latest returns that snapshot
- **WHEN** a `FinancialMetrics` snapshot is saved via `save(metrics)` and
  `get_latest(metrics.ticker)` is called
- **THEN** the returned snapshot matches the one that was saved

#### Scenario: Saving multiple snapshots for the same ticker retains all of them
- **WHEN** two `FinancialMetrics` snapshots for the same `Ticker` are saved sequentially
  (with different timestamps) and `get_timeseries(ticker, start, end)` covers both
  timestamps
- **THEN** the returned list contains both snapshots, not just the most recent one

#### Scenario: get_timeseries returns all saved snapshots in ascending order
- **WHEN** three `FinancialMetrics` snapshots are saved for `Ticker("WIPRO")` in arbitrary
  order (t3, t1, t2) and `get_timeseries(Ticker("WIPRO"), t1, t3)` is called
- **THEN** the returned list contains all three snapshots ordered t1, t2, t3

---

### Requirement: InMemoryMetricsRepository is a fully functional fake for unit testing

The system SHALL provide an `InMemoryMetricsRepository` that implements `MetricsRepository`
using an in-memory data structure. Each new instance SHALL start with an empty store. Two
separate instances MUST NOT share state; writing to one SHALL have no effect on the other.
`InMemoryMetricsRepository` MUST be a concrete subclass of `MetricsRepository` with all
three abstract methods fully implemented.

#### Scenario: New instance starts with empty store
- **WHEN** a new `InMemoryMetricsRepository()` is instantiated and
  `get_latest(Ticker("ANY"))` is called
- **THEN** the return value is `None` (nothing has been saved yet)

#### Scenario: Two instances do not share state
- **WHEN** a `FinancialMetrics` snapshot is saved to `repo_a` (an
  `InMemoryMetricsRepository` instance) and `repo_b` is a separate
  `InMemoryMetricsRepository` instance
- **THEN** `repo_b.get_latest(metrics.ticker)` returns `None`

#### Scenario: InMemoryMetricsRepository satisfies the MetricsRepository interface
- **WHEN** `InMemoryMetricsRepository` is inspected
- **THEN** it is a concrete subclass of `MetricsRepository` with all abstract methods
  implemented and no remaining entries in `__abstractmethods__`

