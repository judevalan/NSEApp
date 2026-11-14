# Capability: api-dependency-injection

## MODIFIED Requirements

### Requirement: NSEAPP_MODE=live wires live repositories with Yahoo Finance integration

When `NSEAPP_MODE=live` is set, `get_stock_query_service` MUST return a `StockQueryService` wired with a `LiveStockRepository` and `LiveMetricsRepository` that fetch real-time data from Yahoo Finance.

#### Scenario: NSEAPP_MODE=live wires live repositories

- WHEN NSEAPP_MODE=live and `get_stock_query_service()` is called
- THEN the returned service uses `LiveStockRepository` for stock metadata
- THEN the returned service uses `LiveMetricsRepository` for financial metrics
- THEN no `NotImplementedError` is raised
