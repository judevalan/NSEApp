"""Metrics Polling Background Job.

Periodically fetches financial metrics from the shared Yahoo Finance client
and stores them.
"""

import logging
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Callable, List, Optional

from src.clients.yahoo_finance import YahooFinanceClient
from src.valuation_context.domain.exceptions import MetricsFetchError
from src.valuation_context.domain.financial_metrics import FinancialMetrics

if TYPE_CHECKING:
    # Annotation-only dependencies. APScheduler is imported inside
    # create_scheduler() so that importing this module does not require it, and
    # the repository is a port rather than something a job should depend on at
    # runtime.
    #
    # These names are bound for static analysis only, which is what removes the
    # undefined-name failure. Note that typing.get_type_hints() still raises
    # NameError on these at runtime, because TYPE_CHECKING is False there and the
    # name is genuinely absent. That is the accepted trade for not forcing
    # APScheduler to be a hard import; anything introspecting these annotations
    # must pass its own localns.
    from apscheduler.schedulers.background import BackgroundScheduler

    from src.valuation_context.repository import MetricsRepository

logger = logging.getLogger(__name__)

# Default interval in minutes
DEFAULT_INTERVAL_MINUTES = 2


@dataclass
class MetricsPollingResult:
    """Result of a metrics polling job run."""

    total_tickers: int = 0
    successful: int = 0
    failed: int = 0
    total_metrics: int = 0
    duration_seconds: float = 0.0
    errors: List[str] = field(default_factory=list)


class MetricsPollingJob:
    """Background job for periodically polling financial metrics."""

    def __init__(
        self,
        client: YahooFinanceClient,
        repository: "MetricsRepository",
        tickers_provider: Callable[[], List[str]],
        interval_minutes: int = DEFAULT_INTERVAL_MINUTES,
        cache_invalidator: Optional[Callable[[str], None]] = None,
    ):
        """Initialize the metrics polling job.

        Args:
            client: shared YahooFinanceClient to fetch quotes
            repository: MetricsRepository to persist metrics
            tickers_provider: Callable that returns list of ticker strings to fetch
            interval_minutes: Interval between job runs (default: 2)
            cache_invalidator: Optional callable to invalidate cache for a ticker
        """
        self._client = client
        self._repository = repository
        self._tickers_provider = tickers_provider
        self._interval_minutes = interval_minutes
        self._cache_invalidator = cache_invalidator
        self._last_result: Optional[MetricsPollingResult] = None
        self._last_run: Optional[datetime] = None
        self._run_count: int = 0

    @property
    def last_result(self) -> Optional[MetricsPollingResult]:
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

    def run(self) -> MetricsPollingResult:
        """Execute the metrics polling job.

        Returns:
            MetricsPollingResult with job execution statistics
        """
        import time

        self._run_count += 1
        logger.info(
            "Starting metrics polling job #%d (interval: %d min)",
            self._run_count,
            self._interval_minutes,
        )

        start_time = time.time()
        result = MetricsPollingResult()

        try:
            tickers = self._tickers_provider()
            result.total_tickers = len(tickers)
            logger.info("Polling metrics for %d tickers", len(tickers))

            for ticker in tickers:
                try:
                    fetched = self._client.fetch_quote(ticker)
                    # QuoteResult carries a fully-built FinancialMetrics aggregate
                    # only when all valuation fields are available; otherwise it is
                    # None and missing_fields explains the degradation.
                    metrics = fetched.metrics
                    if metrics is None:
                        logger.warning(
                            "Degraded/no metrics for %s (missing=%s)",
                            ticker,
                            getattr(fetched, "missing_fields", []),
                        )
                        result.failed += 1
                        result.errors.append(f"{ticker}: no metrics (degraded)")
                        continue
                    self._repository.save(metrics)
                    result.successful += 1
                    result.total_metrics += 1

                    # Invalidate cache if invalidator is provided
                    if self._cache_invalidator:
                        self._cache_invalidator(ticker)

                    logger.debug("Successfully polled metrics for %s", ticker)

                except MetricsFetchError as exc:
                    result.failed += 1
                    result.errors.append(f"{ticker}: {exc}")
                    logger.warning(
                        "Failed to fetch metrics for %s: %s",
                        ticker,
                        exc,
                    )
                except Exception as exc:
                    result.failed += 1
                    result.errors.append(f"{ticker}: {exc}")
                    logger.error(
                        "Unexpected error fetching metrics for %s: %s",
                        ticker,
                        exc,
                    )

            result.duration_seconds = time.time() - start_time
            self._last_result = result
            self._last_run = datetime.now(UTC)

            logger.info(
                "Metrics polling job #%d completed: %d/%d tickers successful, "
                "%d metrics, took %.2fs",
                self._run_count,
                result.successful,
                result.total_tickers,
                result.total_metrics,
                result.duration_seconds,
            )

            return result

        except Exception as exc:
            logger.error("Metrics polling job #%d failed: %s", self._run_count, exc)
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
                "total_metrics": self._last_result.total_metrics,
                "duration_seconds": self._last_result.duration_seconds,
                "error_count": len(self._last_result.errors),
            }
        else:
            status["last_result"] = None

        return status


def create_scheduler(
    job: MetricsPollingJob,
) -> "BackgroundScheduler":
    """Create and configure APScheduler for the metrics polling job.

    Args:
        job: MetricsPollingJob instance to schedule

    Returns:
        Configured BackgroundScheduler instance
    """
    from apscheduler.schedulers.background import BackgroundScheduler

    scheduler = BackgroundScheduler(
        timezone="UTC",
        job_defaults={
            "coalesce": True,  # Combine missed runs into one
            "max_instances": 1,  # Only one instance at a time
            "misfire_grace_time": 60,  # 1 minute grace for misfires
        },
    )

    scheduler.add_job(
        job.run,
        "interval",
        minutes=job.interval_minutes,
        id="metrics_polling_job",
        name="Metrics Polling",
        replace_existing=True,
    )

    return scheduler