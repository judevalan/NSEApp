"""InfluxDB MetricsRepository implementation

Stores and retrieves historical financial metrics from InfluxDB time-series database.

Schema:
  Measurement : stock_metrics
  Tags        : ticker, eps_currency, debt_currency
  Fields      : pe_ratio, pb_ratio, price_to_cash_flow, eps_value, debt_amount
  Timestamp   : Unix epoch (nanosecond precision)

Reference: plan.md:ADR-4 (Time-Series Database)
"""

import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional

from influxdb_client import InfluxDBClient
from influxdb_client.client.flux_table import FluxTable

from ..domain.financial_metrics import FinancialMetrics, MetricTimestamp
from ..domain.metrics import EPS, Debt, PBRatio, PERatio, PriceToCashFlow
from ..repository import MetricsRepository

logger = logging.getLogger(__name__)

# Default configuration
DEFAULT_URL = "http://localhost:8086"
DEFAULT_BUCKET = "nseapp"
DEFAULT_ORG = "nseapp"


class InfluxDBMetricsRepository(MetricsRepository):
    """Concrete MetricsRepository backed by InfluxDB.

    Implements cache-aside pattern: reads query InfluxDB directly,
    writes persist to InfluxDB for durability.
    """

    def __init__(
        self,
        url: str = DEFAULT_URL,
        token: str = "",
        org: str = DEFAULT_ORG,
        bucket: str = DEFAULT_BUCKET,
    ) -> None:
        """Initialize InfluxDB connection.

        Args:
            url: InfluxDB server URL
            token: Authentication token (empty for local dev)
            org: Organization name
            bucket: Bucket name for metrics storage
        """
        self._url = url
        self._token = token
        self._org = org
        self._bucket = bucket
        self._client: Optional[InfluxDBClient] = None
        self._connect()

    def _connect(self) -> None:
        """Establish connection to InfluxDB."""
        try:
            self._client = InfluxDBClient(
                url=self._url,
                token=self._token,
                org=self._org,
                timeout=10_000,  # 10 second timeout
            )
            # Verify connection by getting buckets
            self._client.buckets_api().find_bucket(bucket_name=self._bucket)
            logger.info("Connected to InfluxDB at %s, bucket: %s", self._url, self._bucket)
        except Exception as exc:
            logger.warning(
                "Failed to connect to InfluxDB at %s: %s — operating in degraded mode",
                self._url,
                exc,
            )
            self._client = None

    @property
    def _write_api(self):
        """Get write API, connecting if necessary."""
        if self._client is None:
            self._connect()
        if self._client is None:
            raise ConnectionError("InfluxDB client not available")
        return self._client.write_api()

    @property
    def _query_api(self):
        """Get query API, connecting if necessary."""
        if self._client is None:
            self._connect()
        if self._client is None:
            raise ConnectionError("InfluxDB client not available")
        return self._client.query_api()

    def save(self, metrics: FinancialMetrics) -> None:
        """Persist FinancialMetrics to InfluxDB.

        Args:
            metrics: FinancialMetrics snapshot to save

        Raises:
            ConnectionError: If InfluxDB is unavailable
        """
        try:
            from influxdb_client import Point

            point = (
                Point("stock_metrics")
                .tag("ticker", metrics.ticker_symbol)
                .tag("eps_currency", metrics.eps.currency)
                .tag("debt_currency", metrics.debt.currency)
                .field("pe_ratio", float(metrics.pe_ratio.value))
                .field("pb_ratio", float(metrics.pb_ratio.value))
                .field("eps_value", float(metrics.eps.value))
                .field("debt_amount", float(metrics.debt.amount))
                .time(metrics.timestamp.value)
            )
            if metrics.price_to_cash_flow is not None:
                point = point.field(
                    "price_to_cash_flow", float(metrics.price_to_cash_flow.value)
                )

            write_api = self._write_api
            write_api.write(bucket=self._bucket, org=self._org, record=point)
            logger.debug("Saved metrics for %s to InfluxDB", metrics.ticker_symbol)
        except Exception as exc:
            logger.warning("Failed to save metrics to InfluxDB: %s", exc)
            raise ConnectionError(f"Failed to save metrics: {exc}") from exc

    def get_latest(self, ticker_symbol: str) -> Optional[FinancialMetrics]:
        """Query InfluxDB for the most recent metrics for a ticker.

        Args:
            ticker_symbol: Stock ticker symbol (e.g., "SBIN", "TCS")

        Returns:
            FinancialMetrics if found, None otherwise

        Raises:
            ConnectionError: If InfluxDB query fails
        """
        ticker = ticker_symbol.strip().upper()
        query = f'''
        from(bucket: "{self._bucket}")
          |> range(start: -100y)
          |> filter(fn: (r) => r["_measurement"] == "stock_metrics")
          |> filter(fn: (r) => r["ticker"] == "{ticker}")
          |> sort(columns: ["_time"], desc: true)
          |> limit(n: 1)
        '''

        try:
            result: List[FluxTable] = self._query_api.query(query, org=self._org)
            return self._parse_result(result, ticker_symbol)
        except Exception as exc:
            logger.warning("Failed to query InfluxDB for latest metrics: %s", exc)
            return None

    def get_timeseries(
        self, ticker_symbol: str, start: datetime, end: datetime
    ) -> List[FinancialMetrics]:
        """Query InfluxDB for metrics within a time range.

        Args:
            ticker_symbol: Stock ticker symbol
            start: Start of time range (inclusive)
            end: End of time range (inclusive)

        Returns:
            List of FinancialMetrics ordered by timestamp ascending

        Raises:
            ConnectionError: If InfluxDB query fails
        """
        ticker = ticker_symbol.strip().upper()

        # Ensure timestamps have timezone info
        start_ts = self._ensure_timezone(start)
        end_ts = self._ensure_timezone(end)

        query = f'''
        from(bucket: "{self._bucket}")
          |> range(start: {start_ts.isoformat()}, stop: {end_ts.isoformat()})
          |> filter(fn: (r) => r["_measurement"] == "stock_metrics")
          |> filter(fn: (r) => r["ticker"] == "{ticker}")
          |> sort(columns: ["_time"], asc: true)
        '''

        try:
            result: List[FluxTable] = self._query_api.query(query, org=self._org)
            return self._parse_result_list(result, ticker_symbol)
        except Exception as exc:
            logger.warning("Failed to query InfluxDB for timeseries: %s", exc)
            return []

    def _parse_result(
        self, result: List[FluxTable], ticker_symbol: str
    ) -> Optional[FinancialMetrics]:
        """Parse InfluxDB query result to FinancialMetrics.

        Args:
            result: InfluxDB query result
            ticker_symbol: Ticker symbol for context

        Returns:
            FinancialMetrics if found, None otherwise
        """
        if not result or not result[0].records:
            return None

        record = result[0].records[0]
        return self._record_to_metrics(record, ticker_symbol)

    def _parse_result_list(
        self, result: List[FluxTable], ticker_symbol: str
    ) -> List[FinancialMetrics]:
        """Parse InfluxDB query result to list of FinancialMetrics.

        Args:
            result: InfluxDB query result
            ticker_symbol: Ticker symbol for context

        Returns:
            List of FinancialMetrics ordered by timestamp
        """
        if not result:
            return []

        metrics_list = []
        for table in result:
            for record in table.records:
                try:
                    m = self._record_to_metrics(record, ticker_symbol)
                    if m is not None:
                        metrics_list.append(m)
                except Exception as exc:
                    logger.warning("Failed to parse record: %s", exc)
                    continue

        return metrics_list

    def _record_to_metrics(
        self, record, ticker_symbol: str
    ) -> Optional[FinancialMetrics]:
        """Convert InfluxDB record to FinancialMetrics.

        Args:
            record: InfluxDB record
            ticker_symbol: Ticker symbol

        Returns:
            FinancialMetrics instance
        """
        try:
            pe_ratio = Decimal(str(record.values.get("pe_ratio", 0)))
            pb_ratio = Decimal(str(record.values.get("pb_ratio", 0)))
            pcf_val = record.values.get("price_to_cash_flow")
            price_to_cash_flow = Decimal(str(pcf_val)) if pcf_val is not None else None
            eps_value = Decimal(str(record.values.get("eps_value", 0)))
            debt_amount = Decimal(str(record.values.get("debt_amount", 0)))
            eps_currency = record.values.get("eps_currency", "INR")
            debt_currency = record.values.get("debt_currency", "INR")

            # Get timestamp
            timestamp = record.get_time()
            if timestamp is None:
                timestamp = datetime.now(timezone.utc)

            return FinancialMetrics(
                ticker_symbol=ticker_symbol,
                pe_ratio=PERatio(pe_ratio),
                pb_ratio=PBRatio(pb_ratio),
                price_to_cash_flow=(
                    PriceToCashFlow(price_to_cash_flow) if price_to_cash_flow is not None else None
                ),
                eps=EPS(eps_value, eps_currency),
                debt=Debt(debt_amount, debt_currency),
                timestamp=MetricTimestamp(timestamp),
            )
        except Exception as exc:
            logger.warning("Failed to convert record to FinancialMetrics: %s", exc)
            return None

    @staticmethod
    def _ensure_timezone(dt: datetime) -> datetime:
        """Ensure datetime has timezone info (UTC if naive)."""
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt

    def close(self) -> None:
        """Close InfluxDB connection."""
        if self._client:
            self._client.close()
            self._client = None
            logger.info("Closed InfluxDB connection")

    def __enter__(self) -> "InfluxDBMetricsRepository":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()
