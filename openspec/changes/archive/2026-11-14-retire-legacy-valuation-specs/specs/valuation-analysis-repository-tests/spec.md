## REMOVED Requirements

### Requirement: FakeMetricsRepository save persists metrics and makes them retrievable

**Reason**: `FakeMetricsRepository` no longer exists. The in-memory test double
is `InMemoryMetricsRepository`, specified by `metrics-repository`.

**Migration**: Use `metrics-repository` requirement
"InMemoryMetricsRepository is a fully functional fake for unit testing".

### Requirement: FakeMetricsRepository find_latest returns the most recent snapshot

**Reason**: Covered by the `InMemoryMetricsRepository` contract in
`metrics-repository`.

**Migration**: Use `metrics-repository`.

### Requirement: FakeMetricsRepository find_timeseries returns chronologically ordered snapshots in range

**Reason**: Covered by the `InMemoryMetricsRepository` contract in
`metrics-repository`.

**Migration**: Use `metrics-repository`.

### Requirement: FakeMetricsRepository find_by_timestamp returns exact match or None

**Reason**: Covered by the `InMemoryMetricsRepository` contract in
`metrics-repository`.

**Migration**: Use `metrics-repository`.

### Requirement: FakeMetricsRepository delete and clear operations work correctly

**Reason**: Covered by the `InMemoryMetricsRepository` contract in
`metrics-repository`.

**Migration**: Use `metrics-repository`.

### Requirement: FakeMetricsRepository instances are isolated

**Reason**: Covered by the `InMemoryMetricsRepository` contract in
`metrics-repository`.

**Migration**: Use `metrics-repository`.
