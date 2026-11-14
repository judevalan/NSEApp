## ADDED Requirements

### Requirement: YahooFinanceClient opens a circuit breaker after sustained failures

The client MUST stop calling Yahoo Finance after a configured number of
consecutive failures, fail fast with a degraded response, and probe recovery
after a cool-down period.

#### Scenario: Breaker opens after consecutive failures

- **WHEN** the configured failure threshold is reached consecutively
- **THEN** subsequent calls fail fast without an upstream request
- **AND** the returned error indicates the circuit is open

#### Scenario: Breaker recovers after cool-down

- **WHEN** the cool-down period has elapsed and a probe request succeeds
- **THEN** the breaker closes and normal calls resume

#### Scenario: Breaker is per-process

- **WHEN** one worker's breaker is open
- **THEN** other workers continue to attempt their own upstream calls
