# InfluxDB Time-Series Database Setup

## Purpose
Implement InfluxDB as the time-series database for storing and querying historical financial metrics.

## Requirements

### Requirement: InfluxDB client configuration
The system SHALL provide an `InfluxDBClient` configuration with connection parameters for host, port, token, and organization.

#### Scenario: Client connects with valid configuration
- **WHEN** `InfluxDBMetricsRepository` is instantiated with valid connection parameters
- **THEN** a connection to InfluxDB is established successfully

#### Scenario: Client handles connection errors gracefully
- **WHEN** InfluxDB is unavailable during instantiation
- **THEN** a warning is logged and the repository operates in degraded mode

---

### Requirement: save persists FinancialMetrics to InfluxDB
The system SHALL implement `save(metrics: FinancialMetrics) -> None` such that the metrics snapshot is written to the `stock_metrics` measurement with appropriate tags and fields.

#### Scenario: Save writes to stock_metrics measurement
- **WHEN** `save()` is called with a `FinancialMetrics` instance for ticker "SBIN"
- **THEN** a data point is written to InfluxDB measurement `stock_metrics`
- **AND** the point includes tag `ticker="SBIN"`
- **AND** the point includes fields `pe_ratio`, `pb_ratio`, `price_to_cash_flow`, `eps_value`, `debt_amount`
- **AND** the point timestamp matches `metrics.timestamp.value`

#### Scenario: Save uses nanosecond precision timestamp
- **WHEN** `save()` is called with a `FinancialMetrics` instance
- **THEN** the InfluxDB point timestamp uses nanosecond precision

---

### Requirement: get_latest returns most recent metrics
The system SHALL implement `get_latest(ticker_symbol: str) -> Optional[FinancialMetrics]` such that it queries InfluxDB for the most recent data point for the given ticker.

#### Scenario: Returns FinancialMetrics when data exists
- **WHEN** at least one `FinancialMetrics` snapshot for ticker "TCS" exists in InfluxDB
- **AND** `get_latest("TCS")` is called
- **THEN** a `FinancialMetrics` instance is returned with correct values

#### Scenario: Returns None when no data exists
- **WHEN** no data exists for ticker "UNKNOWN"
- **AND** `get_latest("UNKNOWN")` is called
- **THEN** `None` is returned

#### Scenario: Returns most recent when multiple data points exist
- **WHEN** multiple `FinancialMetrics` snapshots exist for ticker "INFY" with different timestamps
- **AND** `get_latest("INFY")` is called
- **THEN** the snapshot with the latest timestamp is returned

---

### Requirement: get_timeseries returns metrics within time range
The system SHALL implement `get_timeseries(ticker_symbol: str, start: datetime, end: datetime) -> List[FinancialMetrics]` such that it returns all metrics within the inclusive time range.

#### Scenario: Returns metrics within range ordered by timestamp
- **WHEN** `FinancialMetrics` snapshots exist for ticker "HDFCBANK" at timestamps t1, t2, t3 where t1 < t2 < t3
- **AND** `get_timeseries("HDFCBANK", t1, t3)` is called
- **THEN** all three snapshots are returned in ascending timestamp order

#### Scenario: Returns empty list when no data in range
- **WHEN** no `FinancialMetrics` snapshots exist for ticker "RELANCE" within the queried range
- **AND** `get_timeseries("RELANCE", start, end)` is called
- **THEN** an empty list is returned

#### Scenario: Range bounds are inclusive
- **WHEN** a `FinancialMetrics` snapshot exists with timestamp exactly equal to `start`
- **AND** another exists with timestamp exactly equal to `end`
- **AND** `get_timeseries(ticker, start, end)` is called
- **THEN** both boundary snapshots are included in the result

---

### Requirement: Graceful degradation on InfluxDB errors
The system SHALL handle InfluxDB connection/query errors gracefully by logging warnings and returning appropriate fallback values.

#### Scenario: get_latest returns None on query error
- **WHEN** InfluxDB query fails during `get_latest()`
- **THEN** `None` is returned
- **AND** a warning is logged

#### Scenario: get_timeseries returns empty list on query error
- **WHEN** InfluxDB query fails during `get_timeseries()`
- **THEN** an empty list is returned
- **AND** a warning is logged

#### Scenario: save logs warning on write error
- **WHEN** InfluxDB write fails during `save()`
- **THEN** a warning is logged
- **AND** no exception is raised to the caller

---

## InfluxDB Schema

### Measurement: stock_metrics
| Field | Type | Description |
|-------|------|-------------|
| ticker | tag | Stock ticker symbol (e.g., "SBIN", "TCS") |
| pe_ratio | field | Price-to-Earnings ratio (float) |
| pb_ratio | field | Price-to-Book ratio (float) |
| price_to_cash_flow | field | Price-to-Cash Flow ratio (float) |
| eps_value | field | Earnings Per Share value (float) |
| eps_currency | tag | Currency code (e.g., "INR") |
| debt_amount | field | Total debt amount (float) |
| debt_currency | tag | Currency code (e.g., "INR") |
| timestamp | timestamp | Nanosecond precision timestamp |

## Configuration

### Environment Variables
- `INFLUXDB_URL`: InfluxDB server URL (default: http://localhost:8086)
- `INFLUXDB_TOKEN`: Authentication token
- `INFLUXDB_ORG`: Organization name
- `INFLUXDB_BUCKET`: Bucket name (default: nseapp)

## Dependencies
- `influxdb-client>=1.18.0`

## Reference
- plan.md:ADR-4 (Time-Series Database)
- plan.md:Story-2.2 (Set Up Time-Series Database)