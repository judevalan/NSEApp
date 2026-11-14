# metrics-cache Specification

## Purpose
Defines the cache-aside layer for financial metrics: `CachingMetricsRepository` wraps any
`MetricsRepository` and short-circuits `get_latest(ticker)` through Redis with a
time-based expiration, returning the cached `FinancialMetrics` on a hit and refreshing on
a miss without coupling callers to Redis.
## Requirements
### Requirement: CachingMetricsRepository wraps any MetricsRepository with a Redis cache-aside layer

The system SHALL provide a `CachingMetricsRepository` class that is a concrete subclass of
`MetricsRepository` and implements the cache-aside pattern over Redis. On construction it
MUST accept a `delegate: MetricsRepository` and a `redis_client` instance. When
`get_latest(ticker)` is called it SHALL check Redis first; on a cache hit it MUST return the
cached `FinancialMetrics` without invoking the delegate at all. On a cache miss it MUST call
the delegate, store the result in Redis with a 300-second TTL, and return the result to the
caller.

#### Scenario: Cache hit — delegate is not called
- **WHEN** a `FinancialMetrics` for `Ticker("SBIN")` is already present in Redis
  and `get_latest(Ticker("SBIN"))` is called
- **THEN** the returned object is the cached `FinancialMetrics` and the delegate repository's
  `get_latest` method is never invoked

#### Scenario: Cache miss — delegate is called and result is cached
- **WHEN** no entry for `Ticker("TCS")` exists in Redis
  and `get_latest(Ticker("TCS"))` is called
- **THEN** the delegate repository's `get_latest` is invoked exactly once, the result is
  written to Redis with a 300-second TTL, and the delegate's result is returned to the caller

#### Scenario: CachingMetricsRepository is a concrete subclass of MetricsRepository
- **WHEN** `CachingMetricsRepository` is inspected
- **THEN** `issubclass(CachingMetricsRepository, MetricsRepository)` is `True` and the class
  has no unimplemented abstract methods

#### Scenario: Constructor accepts a delegate and a Redis client
- **WHEN** `CachingMetricsRepository(delegate=repo, redis_client=client)` is called with a
  valid `MetricsRepository` and a Redis client instance
- **THEN** the object is created without error and both dependencies are stored internally

---

### Requirement: Cache key format is deterministic and scoped per ticker

The cache key used for every `get_latest` call MUST follow the format
`stock_metrics:{ticker_symbol}:latest` (e.g. `stock_metrics:SBIN:latest`). The key SHALL be
derived solely from the ticker symbol string so that two independent calls with the same
ticker produce the identical key and therefore hit the same Redis entry.

#### Scenario: Cache key for SBIN matches the expected format
- **WHEN** `get_latest(Ticker("SBIN"))` triggers a cache read or write
- **THEN** the Redis key used is exactly `"stock_metrics:SBIN:latest"`

#### Scenario: Cache key for a different ticker uses that ticker's symbol
- **WHEN** `get_latest(Ticker("INFY"))` triggers a cache read or write
- **THEN** the Redis key used is exactly `"stock_metrics:INFY:latest"`

#### Scenario: Two calls with the same ticker share the same cache key
- **WHEN** `get_latest(Ticker("TCS"))` is called twice in succession with an empty cache
  on the first call and a warm cache on the second
- **THEN** the second call reads from the same key that the first call wrote to, returning
  the cached value without calling the delegate again

---

### Requirement: CachingMetricsRepository degrades gracefully when Redis is unavailable

If Redis raises a connection error at any point the `CachingMetricsRepository` MUST NOT
propagate that error to its callers. On a failed Redis read during `get_latest`, it SHALL
silently fall back to the delegate. On a failed Redis write after a successful delegate call,
it SHALL silently skip the cache write and still return the delegate's result. All Redis
errors MUST be logged as warnings rather than suppressed silently.

#### Scenario: Redis read failure causes silent fallback to delegate
- **WHEN** Redis raises a `ConnectionError` when `get_latest` attempts to read the cache
- **THEN** the delegate's `get_latest` is called and its result is returned to the caller;
  no exception is propagated

#### Scenario: Redis write failure is silently skipped
- **WHEN** the delegate returns a valid `FinancialMetrics` but Redis raises a `ConnectionError`
  when the result is written back to the cache
- **THEN** the delegate's result is still returned to the caller and no exception is raised

#### Scenario: Redis errors are logged as warnings, not silently swallowed
- **WHEN** Redis raises a `ConnectionError` during either a cache read or a cache write
- **THEN** a warning-level log entry is emitted that includes information about the Redis
  failure; the error is not silently discarded without any record

#### Scenario: Repeated Redis failures do not break successive get_latest calls
- **WHEN** Redis is unavailable for two consecutive `get_latest` calls for the same ticker
- **THEN** both calls return valid results from the delegate without raising any exception

---

### Requirement: Cache TTL is 300 seconds

Entries written to Redis by `CachingMetricsRepository` SHALL expire after exactly 300 seconds.
After the TTL elapses a subsequent call to `get_latest` MUST experience a cache miss and
re-fetch fresh metrics from the delegate.

#### Scenario: Cache entry is written with a TTL of exactly 300 seconds
- **WHEN** a cache miss occurs and the delegate result is written to Redis
- **THEN** Redis is called with `ex=300` (or equivalent TTL argument of 300 seconds)

#### Scenario: Expired cache entry triggers a cache miss
- **WHEN** a `FinancialMetrics` was cached 300 seconds ago and `get_latest` is called again
- **THEN** the Redis key has expired, the delegate is invoked, and the fresh result is
  stored in Redis again with a new 300-second TTL

#### Scenario: Cache entry within TTL is not re-fetched from delegate
- **WHEN** a `FinancialMetrics` was cached 10 seconds ago (within the 300-second TTL)
  and `get_latest` is called
- **THEN** the cached entry is returned and the delegate is not called

---

### Requirement: CachingMetricsRepository delegates write and timeseries operations directly

`save()` and `get_timeseries()` operations SHALL bypass the Redis layer entirely and be
forwarded directly to the wrapped delegate repository. The cache-aside pattern applies only
to `get_latest()`.

#### Scenario: save() is forwarded directly to the delegate without touching Redis
- **WHEN** `save(metrics)` is called on a `CachingMetricsRepository`
- **THEN** the delegate repository's `save` is invoked with the same `metrics` object and
  no Redis read or write is performed

#### Scenario: get_timeseries() is forwarded directly to the delegate without touching Redis
- **WHEN** `get_timeseries(ticker, start, end)` is called on a `CachingMetricsRepository`
- **THEN** the delegate repository's `get_timeseries` is invoked with the same arguments and
  no Redis read or write is performed

#### Scenario: save() does not invalidate the get_latest() cache entry
- **WHEN** a `FinancialMetrics` for `Ticker("SBIN")` is cached and `save(new_metrics)` is
  subsequently called
- **THEN** the existing Redis cache entry for `stock_metrics:SBIN:latest` is left untouched;
  no cache invalidation is performed by `save()`

### Requirement: CachingMetricsRepository SHALL implement cache-aside pattern
The `CachingMetricsRepository` SHALL implement a cache-aside pattern where:
- On cache hit: return cached data without calling delegate
- On cache miss: call delegate, cache result, return data

**Rationale**: Cache-aside is the standard pattern for read-heavy workloads with occasional writes.

#### Scenario: Cache hit returns data without delegate call
- Given a cache key exists in Redis with valid data
- When `find_latest(ticker)` is called
- Then the cached data is returned
- And the delegate repository is NOT called

#### Scenario: Cache miss triggers delegate call and caching
- Given a cache key does NOT exist in Redis
- When `find_latest(ticker)` is called
- Then the delegate repository IS called
- And the result IS cached in Redis with TTL
- And the result IS returned to caller

### Requirement: Cache key SHALL follow format `stock_metrics:{ticker}:latest`
The cache key format SHALL be `stock_metrics:{ticker}:latest` where ticker is uppercase.

**Rationale**: Consistent naming convention enables cache management and debugging.

#### Scenario: Cache key generation
- Given a ticker "SBIN"
- When the cache key is generated
- Then it equals "stock_metrics:SBIN:latest"

### Requirement: Cache TTL SHALL be 300 seconds (5 minutes)
Cached data SHALL expire after 300 seconds to ensure freshness.

**Rationale**: Financial metrics should be reasonably fresh but not require constant refresh.

#### Scenario: TTL is set on cache write
- Given a cache miss occurs
- When data is written to cache
- Then the TTL is set to 300 seconds

### Requirement: Redis failures SHALL be handled gracefully
Redis connection failures, timeouts, and read/write errors SHALL be caught and logged, with fallback to delegate repository.

**Rationale**: Application should remain functional even when Redis is unavailable.

#### Scenario: Redis read failure falls back to delegate
- Given Redis is unavailable
- When `find_latest(ticker)` is called
- Then the delegate repository is called
- And a warning is logged
- And the result is returned to caller

#### Scenario: Redis write failure is silently skipped
- Given a cache miss occurs
- And Redis write fails
- When `find_latest(ticker)` returns
- Then the delegate result is returned (even if not cached)
- And a warning is logged

### Requirement: find_by_timestamp SHALL bypass cache
The `find_by_timestamp()` method SHALL NOT use caching and always delegate to the underlying repository.

**Rationale**: Historical queries are typically unique and caching provides no benefit.

#### Scenario: Historical query bypasses cache
- Given any cached data exists
- When `find_by_timestamp(ticker, timestamp)` is called
- Then the delegate repository is called directly
- And no cache lookup or write occurs

### Requirement: save() SHALL delegate without caching
The `save()` method SHALL delegate to the underlying repository without updating the cache.

**Rationale**: Cache-aside pattern invalidates on write, but this implementation focuses on read optimization.

#### Scenario: Save delegates to underlying repository
- Given a `FinancialMetrics` object
- When `save(metrics)` is called
- Then the delegate repository's `save()` is called
- And the cache is NOT updated

