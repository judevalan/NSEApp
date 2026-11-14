"""News Fetcher Background Job.

Periodically fetches news for all tracked stocks using APScheduler.
"""

import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Callable, List, Optional

from src.news_context.service import BatchFetchResult, NewsFetcherService

if TYPE_CHECKING:
    # Annotation-only. APScheduler is imported inside create_scheduler() so that
    # importing this module does not require it; see the note in
    # src/valuation_context/background_job.py for the full explanation of why
    # get_type_hints() still cannot resolve these at runtime.
    from apscheduler.schedulers.background import BackgroundScheduler

logger = logging.getLogger(__name__)

# Default interval in minutes
DEFAULT_INTERVAL_MINUTES = 30


class NewsFetcherJob:
    """Background job for periodically fetching news."""

    def __init__(
        self,
        service: NewsFetcherService,
        tickers_provider: Callable[[], List[str]],
        interval_minutes: int = DEFAULT_INTERVAL_MINUTES,
    ):
        """Initialize the news fetcher job.

        Args:
            service: NewsFetcherService instance
            tickers_provider: Callable that returns list of Tickers to fetch
            interval_minutes: Interval between job runs (default: 30)
        """
        self._service = service
        self._tickers_provider = tickers_provider
        self._interval_minutes = interval_minutes
        self._last_result: Optional[BatchFetchResult] = None
        self._last_run: Optional[datetime] = None
        self._run_count: int = 0

    @property
    def last_result(self) -> Optional[BatchFetchResult]:
        """Get the result of the last job run."""
        return self._last_result

    @property
    def last_run(self) -> Optional[datetime]:
        """Get the timestamp of the last job run."""
        return self._last_run

    @property
    def run_count(self) -> int:
        """Get the total number of job runs."""
        return self._run_count

    @property
    def interval_minutes(self) -> int:
        """Get the configured interval in minutes."""
        return self._interval_minutes

    def run(self) -> BatchFetchResult:
        """Execute the news fetch job.

        Returns:
            BatchFetchResult with job execution statistics
        """
        self._run_count += 1
        logger.info(
            "Starting news fetch job #%d (interval: %d min)",
            self._run_count,
            self._interval_minutes,
        )

        try:
            tickers = self._tickers_provider()
            logger.info("Fetching news for %d tickers", len(tickers))

            result = self._service.fetch_for_tickers(tickers)
            self._last_result = result
            self._last_run = datetime.now(UTC)

            logger.info(
                "News fetch job #%d completed: %d/%d tickers successful, "
                "%d articles, %d duplicates, took %.2fs",
                self._run_count,
                result.successful,
                result.total_tickers,
                result.total_articles,
                result.total_duplicates,
                result.duration_seconds,
            )

            return result

        except Exception as exc:
            logger.error("News fetch job #%d failed: %s", self._run_count, exc)
            raise

    def get_status(self) -> dict:
        """Get current job status for monitoring.

        Returns:
            Dict with job status information
        """
        # Heterogeneous and one level nested, so the element type is object
        # rather than the int | str | None the literal alone would infer.
        status: dict[str, object] = {
            "run_count": self._run_count,
            "interval_minutes": self._interval_minutes,
            "last_run": self._last_run.isoformat() if self._last_run else None,
        }

        if self._last_result:
            status["last_result"] = {
                "successful": self._last_result.successful,
                "failed": self._last_result.failed,
                "total_articles": self._last_result.total_articles,
                "total_duplicates": self._last_result.total_duplicates,
                "duration_seconds": self._last_result.duration_seconds,
            }
        else:
            status["last_result"] = None

        return status


def create_scheduler(
    job: NewsFetcherJob,
) -> "BackgroundScheduler":
    """Create and configure APScheduler for the news fetcher job.

    Args:
        job: NewsFetcherJob instance to schedule

    Returns:
        Configured BackgroundScheduler instance
    """
    from apscheduler.schedulers.background import BackgroundScheduler

    scheduler = BackgroundScheduler(
        timezone="UTC",
        job_defaults={
            "coalesce": True,  # Combine missed runs into one
            "max_instances": 1,  # Only one instance at a time
            "misfire_grace_time": 60 * 15,  # 15 minutes grace for misfires
        },
    )

    scheduler.add_job(
        job.run,
        "interval",
        minutes=job.interval_minutes,
        id="news_fetcher_job",
        name="News Fetcher",
        replace_existing=True,
    )

    return scheduler