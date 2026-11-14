# Redis Caching Layer for Metrics Repository

## Purpose
Implement a Redis cache-aside layer for the MetricsRepository to improve performance by caching frequently accessed financial metrics data.

## ADDED Requirements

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