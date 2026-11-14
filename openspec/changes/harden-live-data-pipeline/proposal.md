# Harden the Live Data Pipeline

## Summary

Close the operational gaps that remain in the live-data path after the real-time
integration shipped. This change carries forward the unfinished items from the
archived `implement-real-time-integration` change. No application code is
changed by opening this change; it records scoped, verifiable work.

## Why

The platform now serves live Yahoo Finance data in production mode, but several
reliability, observability, and documentation gaps remain:

1. News is only exposed inside the aggregated stock response; there is no
   standalone news endpoint.
2. Concurrent identical live requests are not deduplicated.
3. Cache hit/miss ratios are not exposed, so cache effectiveness is unknown.
4. Yahoo Finance rate limiting is retried but not observed or surfaced.
5. There is no custom exception middleware, so error shapes vary by failure mode.
6. There is no circuit breaker; an upstream outage is paid for on every request.
7. `/health` reports MongoDB, Redis, and InfluxDB as `green` unconditionally.
8. There are no request/latency/error metrics or dashboard.
9. The README has no API usage guide, curl/Python examples, or troubleshooting
   section.

## What Changes

- Add a standalone news endpoint for a ticker.
- Deduplicate concurrent identical live fetch requests.
- Expose cache hit/miss counters through a metrics endpoint.
- Observe and surface upstream rate-limit responses.
- Add exception middleware that returns a consistent error envelope.
- Add a circuit breaker around Yahoo Finance calls.
- Replace hard-coded dependency health with real probes.
- Collect request count/latency/error metrics and provide a dashboard.
- Document API usage, curl/Python examples, and troubleshooting.

## Scope

### In Scope
- Reliability and observability of the existing live-data path
- Additive API endpoints and documentation
- Real dependency probes behind the existing `/health` contract

### Out of Scope
- Authentication/authorization
- Changes to valuation modelling
- New data sources
- Persistence changes beyond what the probes require

## Approach

1. Specify each observable behaviour as a delta on the affected capability
   (`rest-api-endpoint`, `health-check-endpoint`, `metrics-cache`,
   `yahoo-finance-acl`) before implementing it.
2. Implement the endpoints, middleware, and probes behind feature-independent
   configuration; demo mode must remain dependency-free.
3. Add unit/integration coverage for every new requirement.
4. Update the README and add examples/troubleshooting.
5. Validate and archive capability by capability, or as one change if the work
   is delivered together.

## Risks

- **Probe latency**: real health probes can slow `/health`; mitigate with short
  timeouts and non-blocking checks.
- **Circuit breaker false positives**: tune thresholds and use half-open probes.
- **Metrics cardinality**: restrict labels to bounded sets (endpoint, status).
- **Demo mode regressions**: keep fake repositories default in demo mode.

## Success Criteria

- [ ] Standalone news endpoint returns the same articles as the aggregate response
- [ ] Duplicate concurrent live requests result in one upstream call
- [ ] Metrics endpoint reports cache hits, misses, and hit ratio
- [ ] Rate-limit responses are counted and visible
- [ ] Errors share one response envelope across handlers
- [ ] Circuit breaker opens on sustained upstream failure and recovers
- [ ] `/health` reports real MongoDB/Redis/InfluxDB state
- [ ] Request/latency/error metrics are collected and dashboarded
- [ ] README documents API usage, examples, and troubleshooting

## Dependencies

- Follows `implement-real-time-integration` (archived 2026-11-14)
- Target capabilities: `rest-api-endpoint`, `health-check-endpoint`,
  `metrics-cache`, `yahoo-finance-acl`, `news-context`
