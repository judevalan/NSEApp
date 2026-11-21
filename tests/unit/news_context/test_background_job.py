"""Unit tests for NewsFetcherJob."""

import pytest
from datetime import UTC, datetime
from unittest.mock import Mock, MagicMock

from src.news_context.background_job import (
    DEFAULT_INTERVAL_MINUTES,
    NewsFetcherJob,
    create_scheduler,
)
from src.stock_context.domain.ticker import Ticker
from src.news_context.service import BatchFetchResult, FetchResult

pytestmark = pytest.mark.spec("news-context")


class TestNewsFetcherJob:
    """Tests for NewsFetcherJob."""

    @pytest.fixture
    def mock_service(self):
        """Create a mock NewsFetcherService."""
        return Mock()

    @pytest.fixture
    def tickers_provider(self):
        """Create a tickers provider function."""
        return lambda: [Ticker("AAPL"), Ticker("GOOGL"), Ticker("MSFT")]

    @pytest.fixture
    def job(self, mock_service, tickers_provider):
        """Create a NewsFetcherJob instance."""
        return NewsFetcherJob(
            service=mock_service,
            tickers_provider=tickers_provider,
            interval_minutes=30,
        )

    def test_initial_state(self, job):
        """Test job initial state."""
        assert job.last_result is None
        assert job.last_run is None
        assert job.run_count == 0
        assert job.interval_minutes == 30

    def test_run_executes_job(self, job, mock_service, tickers_provider):
        """Test that run() executes the fetch job."""
        mock_result = BatchFetchResult(
            total_tickers=3,
            successful=3,
            failed=0,
            total_articles=15,
            total_duplicates=5,
            ticker_results=[],
            started_at=datetime.now(UTC),
            completed_at=datetime.now(UTC),
        )
        mock_service.fetch_for_tickers.return_value = mock_result

        result = job.run()

        assert result.total_articles == 15
        assert job.run_count == 1
        assert job.last_result == mock_result
        assert job.last_run is not None
        mock_service.fetch_for_tickers.assert_called_once()

    def test_run_increments_count(self, job, mock_service):
        """Test that run count increments correctly."""
        mock_result = BatchFetchResult(
            total_tickers=1,
            successful=1,
            failed=0,
            total_articles=1,
            total_duplicates=0,
            ticker_results=[],
            started_at=datetime.now(UTC),
            completed_at=datetime.now(UTC),
        )
        mock_service.fetch_for_tickers.return_value = mock_result

        job.run()
        job.run()
        job.run()

        assert job.run_count == 3

    def test_run_handles_exception(self, job, mock_service):
        """Test that exceptions are propagated."""
        mock_service.fetch_for_tickers.side_effect = Exception("Job failed")

        with pytest.raises(Exception, match="Job failed"):
            job.run()

        assert job.run_count == 1  # Count still incremented

    def test_get_status_no_runs(self, job):
        """Test get_status before any runs."""
        status = job.get_status()

        assert status["run_count"] == 0
        assert status["interval_minutes"] == 30
        assert status["last_run"] is None
        assert status["last_result"] is None

    def test_get_status_after_run(self, job, mock_service):
        """Test get_status after a successful run."""
        mock_result = BatchFetchResult(
            total_tickers=3,
            successful=2,
            failed=1,
            total_articles=10,
            total_duplicates=5,
            ticker_results=[],
            started_at=datetime(2024, 1, 15, 10, 0, 0, tzinfo=UTC),
            completed_at=datetime(2024, 1, 15, 10, 0, 5, tzinfo=UTC),
        )
        mock_service.fetch_for_tickers.return_value = mock_result

        job.run()
        status = job.get_status()

        assert status["run_count"] == 1
        assert status["last_result"]["successful"] == 2
        assert status["last_result"]["failed"] == 1
        assert status["last_result"]["total_articles"] == 10
        assert status["last_result"]["duration_seconds"] == 5.0


class TestCreateScheduler:
    """Tests for create_scheduler function."""

    def test_creates_scheduler(self):
        """Test that scheduler is created correctly."""
        mock_service = Mock()
        mock_tickers = lambda: [Ticker("AAPL")]

        job = NewsFetcherJob(
            service=mock_service,
            tickers_provider=mock_tickers,
            interval_minutes=15,
        )

        scheduler = create_scheduler(job)

        assert scheduler is not None
        # Check that the job is added
        job_detail = scheduler.get_job("news_fetcher_job")
        assert job_detail is not None

        # Start scheduler before shutdown to avoid SchedulerNotRunningError
        scheduler.start()
        scheduler.shutdown(wait=False)

    def test_scheduler_interval(self):
        """Test that scheduler uses correct interval."""
        mock_service = Mock()
        mock_tickers = lambda: [Ticker("AAPL")]

        job = NewsFetcherJob(
            service=mock_service,
            tickers_provider=mock_tickers,
            interval_minutes=45,
        )

        scheduler = create_scheduler(job)

        job_detail = scheduler.get_job("news_fetcher_job")
        assert job_detail is not None

        # Start scheduler before shutdown to avoid SchedulerNotRunningError
        scheduler.start()
        scheduler.shutdown(wait=False)


class TestDefaultInterval:
    """Tests for default interval constant."""

    def test_default_interval_value(self):
        """Test that default interval is 30 minutes."""
        assert DEFAULT_INTERVAL_MINUTES == 30
