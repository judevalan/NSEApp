# Spec: valuation-analysis-repository-tests

**Capability**: `valuation-analysis-repository-tests`
**Change**: `valuation-analysis-context`
**Constitution**: `plan.md` §2.2 (Repository Pattern), `nseapp-test-strategy.md` (Fake repository tests)

---

## ADDED Requirements

---

### Requirement: FakeMetricsRepository save persists metrics and makes them retrievable

The system SHALL provide a `test_fake_metrics_repository.py` that verifies
`FakeMetricsRepository.save(ticker, exchange, metrics)` persists a `FinancialMetrics`
snapshot keyed by `(StockId, timestamp)` and makes it retrievable via `find_latest`.
Saving the same `(ticker, exchange, timestamp)` key twice SHALL overwrite the first entry.

#### Scenario: Saved metrics are retrievable via find_latest
- **WHEN** `repo.save(ticker, exchange, metrics)` is called and then
  `repo.find_latest(ticker, exchange)` is called
- **THEN** the returned `FinancialMetrics` is the one that was saved

#### Scenario: Saving same key twice overwrites
- **WHEN** two `FinancialMetrics` snapshots with the same `(ticker, exchange, timestamp)` are saved
- **THEN** `find_latest` returns only the second snapshot

---

### Requirement: FakeMetricsRepository find_latest returns the most recent snapshot

The system SHALL verify that `find_latest` returns the `FinancialMetrics` with the latest
`MetricTimestamp` when multiple snapshots exist for the same `(ticker, exchange)` pair.
When no metrics exist for a ticker it SHALL return `None`.

#### Scenario: find_latest returns None for unknown ticker
- **WHEN** `repo.find_latest(Ticker("UNKNOWN"), Exchange.NSE)` is called on an empty repo
- **THEN** the return value is `None`

#### Scenario: find_latest returns the most recent of multiple snapshots
- **WHEN** two snapshots are saved for the same ticker, one older and one newer
- **THEN** `find_latest` returns the snapshot with the newer timestamp

#### Scenario: find_latest is scoped by exchange
- **WHEN** metrics are saved for `(SBIN, NSE)` and `(SBIN, BSE)` separately
- **THEN** `find_latest(SBIN, NSE)` returns only the NSE metrics and
  `find_latest(SBIN, BSE)` returns only the BSE metrics

---

### Requirement: FakeMetricsRepository find_timeseries returns chronologically ordered snapshots in range

The system SHALL verify that `find_timeseries(ticker, exchange, start_date, end_date)`
returns a list of `FinancialMetrics` ordered by timestamp ascending, including only
snapshots whose timestamp falls within `[start_date, end_date]` (inclusive). When no
snapshots exist in the range it SHALL return an empty list.

#### Scenario: find_timeseries returns empty list for empty repo
- **WHEN** `find_timeseries` is called on an empty repo
- **THEN** the return value is `[]`

#### Scenario: find_timeseries results are ordered by timestamp ascending
- **WHEN** three snapshots at t1 < t2 < t3 are saved and `find_timeseries(start=t1, end=t3)` is called
- **THEN** the returned list is ordered `[t1_metrics, t2_metrics, t3_metrics]`

#### Scenario: find_timeseries honours inclusive start and end bounds
- **WHEN** snapshots at t1, t2, t3 are saved and `find_timeseries(start=t2, end=t2)` is called
- **THEN** only the t2 snapshot is returned

#### Scenario: find_timeseries inverted date range raises ValueError
- **WHEN** `find_timeseries(start=t3, end=t1)` is called where `t3 > t1`
- **THEN** a `ValueError` is raised

---

### Requirement: FakeMetricsRepository find_by_timestamp returns exact match or None

The system SHALL verify that `find_by_timestamp(ticker, exchange, timestamp)` returns the
`FinancialMetrics` saved at exactly that timestamp, or `None` if no exact match exists.

#### Scenario: Exact timestamp match returns metrics
- **WHEN** a snapshot is saved with timestamp `t` and `find_by_timestamp(ticker, exchange, t)` is called
- **THEN** the saved metrics are returned

#### Scenario: No exact match returns None
- **WHEN** `find_by_timestamp` is called with a timestamp that was never saved
- **THEN** `None` is returned

---

### Requirement: FakeMetricsRepository delete and clear operations work correctly

The system SHALL verify that `delete(ticker, exchange, timestamp)` removes exactly one
snapshot and returns `True` when found or `False` when not found, and that `clear()`
removes all snapshots leaving the repository empty.

#### Scenario: delete removes the specified snapshot and returns True
- **WHEN** a snapshot is saved and then `delete(ticker, exchange, timestamp)` is called
- **THEN** the method returns `True` and the snapshot is no longer retrievable

#### Scenario: delete on nonexistent key returns False
- **WHEN** `delete` is called for a `(ticker, exchange, timestamp)` that was never saved
- **THEN** the method returns `False`

#### Scenario: clear empties the repository
- **WHEN** multiple snapshots are saved and `clear()` is called
- **THEN** `find_all_for_ticker` (or `find_timeseries` with a wide range) returns `[]`

---

### Requirement: FakeMetricsRepository instances are isolated

The system SHALL verify that two separate `FakeMetricsRepository` instances do not share
state, ensuring test isolation.

#### Scenario: Two instances do not share metrics
- **WHEN** a snapshot is saved to `repo_a` and `repo_b` is a different instance
- **THEN** `repo_b.find_latest(ticker, exchange)` returns `None`
