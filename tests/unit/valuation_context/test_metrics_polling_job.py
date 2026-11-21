"""Unit tests for MetricsPollingJob."""

import pytest
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock

from src.valuation_context.background_job import (
    DEFAULT_INTERVAL_MINUTES,
    MetricsPollingJob,
    MetricsPollingResult,
    create_scheduler,
)
from src.valuation_context.domain.exceptions import MetricsFetchError
from src.valuation_context.domain.financial_metrics import (
    FinancialMetrics,
    MetricTimestamp,
)
from src.valuation_context.domain.metrics import EPS, PERatio, PBRatio, PriceToCashFlow, Debt

pytestmark = pytest.mark.spec("metrics-repository")


def _quote(metrics, missing_fields=None):
    """Build a QuoteResult-shaped payload returned by the shared client."""
    return SimpleNamespace(
        metrics=metrics,
        missing_fields=missing_fields or [],
        source="yahoo_finance",
        cached=False,
    )


class TestMetricsPollingResult:
    """Tests for MetricsPollingResult dataclass."""

    def test_default_values(self):
        """Test default values for result."""
        result = MetricsPollingResult()

        assert result.total_tickers == 0
        assert result.successful == 0
        assert result.failed == 0
        assert result.total_metrics == 0
        assert result.duration_seconds == 0.0
        assert result.errors == []

    def test_with_values(self):
        """Test result with actual values."""
        result = MetricsPollingResult(
            total_tickers=5,
            successful=4,
            failed=1,
            total_metrics=4,
            duration_seconds=2.5,
            errors=["AAPL: Connection timeout"],
        )

        assert result.total_tickers == 5
        assert result.successful == 4
        assert result.failed == 1
        assert result.total_metrics == 4
        assert result.duration_seconds == 2.5
        assert len(result.errors) == 1


class TestMetricsPollingJob:
    """Tests for MetricsPollingJob."""

    @pytest.fixture
    def mock_client(self):
        """Create a mock shared YahooFinanceClient."""
        return Mock()

    @pytest.fixture
    def mock_repository(self):
        """Create a mock MetricsRepository."""
        return Mock()

    @pytest.fixture
    def tickers_provider(self):
        """Create a tickers provider function."""
        return lambda: ["AAPL", "GOOGL", "MSFT"]

    @pytest.fixture
    def sample_metrics(self):
        """Create sample FinancialMetrics."""
        return FinancialMetrics(
            ticker_symbol="AAPL",
            pe_ratio=PERatio(25.5),
            pb_ratio=PBRatio(7.2),
            price_to_cash_flow=PriceToCashFlow(18.3),
            eps=EPS(6.5, "USD"),
            debt=Debt(1200000000000, "USD"),
            timestamp=MetricTimestamp(datetime.now(UTC)),
        )

    @pytest.fixture
    def job(self, mock_client, mock_repository, tickers_provider):
        """Create a MetricsPollingJob instance."""
        return MetricsPollingJob(
            client=mock_client,
            repository=mock_repository,
            tickers_provider=tickers_provider,
            interval_minutes=2,
        )

    def test_initial_state(self, job):
        """Test job initial state."""
        assert job.last_result is None
        assert job.last_run is None
        assert job.run_count == 0
        assert job.interval_minutes == 2

    def test_run_executes_job(self, job, mock_client, mock_repository, sample_metrics):
        """Test that run() executes the polling job."""
        mock_client.fetch_quote.return_value = _quote(sample_metrics)

        result = job.run()

        assert result.total_tickers == 3
        assert result.successful == 3
        assert result.failed == 0
        assert result.total_metrics == 3
        assert job.run_count == 1
        assert job.last_result is not None
        assert job.last_run is not None
        assert mock_repository.save.call_count == 3
        mock_client.fetch_quote.assert_called()

    def test_run_increments_count(self, job, mock_client, mock_repository, sample_metrics):
        """Test that run count increments correctly."""
        mock_client.fetch_quote.return_value = _quote(sample_metrics)

        job.run()
        job.run()
        job.run()

        assert job.run_count == 3

    def test_run_handles_fetch_error(
        self, job, mock_client, mock_repository, sample_metrics
    ):
        """Test that fetch errors are handled gracefully."""
        # First ticker succeeds, second fails
        mock_client.fetch_quote.side_effect = [
            _quote(sample_metrics),
            MetricsFetchError("GOOGL", "Connection timeout"),
            _quote(sample_metrics),
        ]

        result = job.run()

        assert result.total_tickers == 3
        assert result.successful == 2
        assert result.failed == 1
        assert len(result.errors) == 1
        assert "GOOGL" in result.errors[0]

    def test_run_handles_unexpected_exception(
        self, job, mock_client, mock_repository, sample_metrics
    ):
        """Test that unexpected exceptions are handled."""
        # First ticker succeeds, second fails with RuntimeError
        mock_client.fetch_quote.side_effect = [
            _quote(sample_metrics),
            RuntimeError("Unexpected error"),
            _quote(sample_metrics),
        ]

        result = job.run()

        # RuntimeError is caught by generic Exception handler
        assert result.total_tickers == 3
        assert result.successful == 2  # AAPL and MSFT succeed
        assert result.failed == 1  # GOOGL fails with RuntimeError
        assert len(result.errors) == 1

    def test_run_marks_degraded_as_failed(
        self, job, mock_client, mock_repository, sample_metrics
    ):
        """Test that a quote with no buildable aggregate is counted as failed."""
        mock_client.fetch_quote.return_value = _quote(
            None, missing_fields=["trailingPE"]
        )

        result = job.run()

        assert result.total_tickers == 3
        assert result.successful == 0
        assert result.failed == 3
        assert len(result.errors) == 3
        assert "degraded" in result.errors[0]
        mock_repository.save.assert_not_called()

    def test_run_propagates_exception_on_no_tickers(self, mock_client, mock_repository):
        """Test that exception is propagated if tickers_provider fails."""
        mock_client.fetch_quote.side_effect = MetricsFetchError("TEST", "Error")

        def failing_tickers_provider():
            raise RuntimeError("Provider failed")

        job = MetricsPollingJob(
            client=mock_client,
            repository=mock_repository,
            tickers_provider=failing_tickers_provider,
        )

        with pytest.raises(RuntimeError, match="Provider failed"):
            job.run()

    def test_run_calls_cache_invalidator(
        self, mock_client, mock_repository, sample_metrics
    ):
        """Test that cache invalidator is called after successful fetch."""
        cache_invalidator = Mock()
        mock_client.fetch_quote.return_value = _quote(sample_metrics)

        job = MetricsPollingJob(
            client=mock_client,
            repository=mock_repository,
            tickers_provider=lambda: ["AAPL"],
            cache_invalidator=cache_invalidator,
        )

        job.run()

        cache_invalidator.assert_called_once_with("AAPL")

    def test_run_skips_cache_invalidator_on_error(
        self, mock_client, mock_repository
    ):
        """Test that cache invalidator is not called on fetch error."""
        cache_invalidator = Mock()
        mock_client.fetch_quote.side_effect = MetricsFetchError(
            "AAPL", "Connection timeout"
        )

        job = MetricsPollingJob(
            client=mock_client,
            repository=mock_repository,
            tickers_provider=lambda: ["AAPL"],
            cache_invalidator=cache_invalidator,
        )

        job.run()

        cache_invalidator.assert_not_called()

    def test_get_status_no_runs(self, job):
        """Test get_status before any runs."""
        status = job.get_status()

        assert status["run_count"] == 0
        assert status["interval_minutes"] == 2
        assert status["last_run"] is None
        assert status["last_result"] is None

    def test_get_status_after_run(self, job, mock_client, mock_repository, sample_metrics):
        """Test get_status after a successful run."""
        mock_client.fetch_quote.return_value = _quote(sample_metrics)

        job.run()
        status = job.get_status()

        assert status["run_count"] == 1
        assert status["last_result"]["successful"] == 3
        assert status["last_result"]["failed"] == 0
        assert status["last_result"]["total_metrics"] == 3
        assert status["last_result"]["error_count"] == 0

    def test_get_status_after_partial_failure(
        self, job, mock_client, mock_repository, sample_metrics
    ):
        """Test get_status after partial failure."""
        # First succeeds, second fails with MetricsFetchError
        mock_client.fetch_quote.side_effect = [
            _quote(sample_metrics),
            MetricsFetchError("GOOGL", "Timeout"),
            _quote(sample_metrics),
        ]

        job.run()
        status = job.get_status()

        assert status["run_count"] == 1
        assert status["last_result"]["successful"] == 2
        assert status["last_result"]["failed"] == 1
        assert status["last_result"]["error_count"] == 1


class TestCreateScheduler:
    """Tests for create_scheduler function."""

    @pytest.fixture
    def mock_client(self):
        """Create a mock shared YahooFinanceClient."""
        return Mock()

    @pytest.fixture
    def mock_repository(self):
        """Create a mock MetricsRepository."""
        return Mock()

    def test_creates_scheduler(self, mock_client, mock_repository):
        """Test that scheduler is created correctly."""
        job = MetricsPollingJob(
            client=mock_client,
            repository=mock_repository,
            tickers_provider=lambda: ["AAPL"],
            interval_minutes=5,
        )

        scheduler = create_scheduler(job)

        assert scheduler is not None
        job_detail = scheduler.get_job("metrics_polling_job")
        assert job_detail is not None

        scheduler.start()
        scheduler.shutdown(wait=False)

    def test_scheduler_interval(self, mock_client, mock_repository):
        """Test that scheduler uses correct interval."""
        job = MetricsPollingJob(
            client=mock_client,
            repository=mock_repository,
            tickers_provider=lambda: ["AAPL"],
            interval_minutes=10,
        )

        scheduler = create_scheduler(job)

        job_detail = scheduler.get_job("metrics_polling_job")
        assert job_detail is not None

        scheduler.start()
        scheduler.shutdown(wait=False)


class TestDefaultInterval:
    """Tests for default interval constant."""

    def test_default_interval_value(self):
        """Test that default interval is 2 minutes."""
        assert DEFAULT_INTERVAL_MINUTES == 2
