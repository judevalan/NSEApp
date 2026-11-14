# Tasks: Harden the Live Data Pipeline

Carried forward from `implement-real-time-integration` (archived 2026-11-14).
Each task is checked only when the behaviour is specified, implemented, and
covered by a test.

## Specification

- [ ] Add `rest-api-endpoint` delta for the standalone news endpoint
- [ ] Add `rest-api-endpoint` delta for the cache/rate-limit metrics endpoint
- [ ] Add `rest-api-endpoint` delta for the consistent error envelope
- [ ] Add `health-check-endpoint` delta for real dependency probes
- [ ] Add `yahoo-finance-acl` delta for the circuit breaker
- [ ] Add `yahoo-finance-acl` delta for rate-limit observability

## API Surface

- [ ] Implement standalone news endpoint for a ticker
- [ ] Implement consistent exception middleware and error envelope
- [ ] Implement metrics endpoint for cache hit/miss ratio and rate-limit counts

## Reliability

- [ ] Deduplicate concurrent identical live fetch requests
- [ ] Add circuit breaker around Yahoo Finance calls with half-open recovery
- [ ] Replace hard-coded dependency health with real MongoDB/Redis/InfluxDB probes

## Observability

- [ ] Collect request count, latency, and error metrics
- [ ] Provide an observability dashboard for the collected metrics

## Documentation

- [ ] Add an API usage guide to `README.md`
- [ ] Add example curl and Python requests
- [ ] Add a troubleshooting guide
