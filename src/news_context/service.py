"""News Fetcher Service.

Fetches news for tracked stocks and persists to repository.
Handles deduplication and error management.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import List, Optional

from src.stock_context.domain.ticker import Ticker
from src.news_context.domain import NewsArticle
from src.news_context.domain.exceptions import NewsFetchError
from src.news_context.infrastructure.yahoo_finance_news_adapter import YahooFinanceNewsAdapter
from src.news_context.repository import NewsRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class FetchResult:
    """Result of a news fetch operation for a single ticker."""

    ticker: str
    articles_fetched: int
    duplicates_skipped: int
    errors: List[str]
    duration_ms: float

    @property
    def success(self) -> bool:
        return len(self.errors) == 0


@dataclass(frozen=True)
class BatchFetchResult:
    """Result of a batch news fetch operation."""

    total_tickers: int
    successful: int
    failed: int
    total_articles: int
    total_duplicates: int
    ticker_results: List[FetchResult]
    started_at: datetime
    completed_at: datetime

    @property
    def duration_seconds(self) -> float:
        return (self.completed_at - self.started_at).total_seconds()


class NewsFetcherService:
    """Service for fetching and persisting news articles."""

    def __init__(
        self,
        adapter: YahooFinanceNewsAdapter,
        repository: NewsRepository,
    ):
        """Initialize the news fetcher service.

        Args:
            adapter: Yahoo Finance adapter for fetching news
            repository: Repository for persisting articles
        """
        self._adapter = adapter
        self._repository = repository

    def fetch_for_ticker(
        self,
        ticker: Ticker,
        limit: int = 10,
    ) -> FetchResult:
        """Fetch news for a single ticker and persist to repository.

        Args:
            ticker: Stock ticker to fetch news for
            limit: Maximum number of articles to fetch

        Returns:
            FetchResult with fetch statistics
        """
        import time

        start_time = time.perf_counter()
        articles_fetched = 0
        duplicates_skipped = 0
        errors: List[str] = []

        try:
            articles = self._adapter.fetch_news(ticker, limit=limit)
        except NewsFetchError as exc:
            errors.append(str(exc))
            return FetchResult(
                ticker=ticker.value,
                articles_fetched=0,
                duplicates_skipped=0,
                errors=errors,
                duration_ms=(time.perf_counter() - start_time) * 1000,
            )

        for article in articles:
            try:
                if self._repository.exists(article.article_id):
                    duplicates_skipped += 1
                    continue
                self._repository.save(article)
                articles_fetched += 1
            except Exception as exc:
                logger.warning(
                    "Failed to save article %s for %s: %s",
                    article.article_id,
                    ticker.value,
                    exc,
                )
                errors.append(f"Save failed: {exc}")

        duration_ms = (time.perf_counter() - start_time) * 1000
        return FetchResult(
            ticker=ticker.value,
            articles_fetched=articles_fetched,
            duplicates_skipped=duplicates_skipped,
            errors=errors,
            duration_ms=duration_ms,
        )

    def fetch_for_tickers(
        self,
        tickers: List[Ticker],
        limit: int = 10,
    ) -> BatchFetchResult:
        """Fetch news for multiple tickers.

        Args:
            tickers: List of stock tickers to fetch news for
            limit: Maximum articles per ticker

        Returns:
            BatchFetchResult with aggregated statistics
        """
        started_at = datetime.now(UTC)
        ticker_results: List[FetchResult] = []
        total_articles = 0
        total_duplicates = 0
        successful = 0
        failed = 0

        for ticker in tickers:
            result = self.fetch_for_ticker(ticker, limit=limit)
            ticker_results.append(result)
            total_articles += result.articles_fetched
            total_duplicates += result.duplicates_skipped

            if result.success:
                successful += 1
            else:
                failed += 1

            logger.info(
                "Fetched %d articles for %s (skipped %d duplicates, errors: %d)",
                result.articles_fetched,
                result.ticker,
                result.duplicates_skipped,
                len(result.errors),
            )

        completed_at = datetime.now(UTC)
        return BatchFetchResult(
            total_tickers=len(tickers),
            successful=successful,
            failed=failed,
            total_articles=total_articles,
            total_duplicates=total_duplicates,
            ticker_results=ticker_results,
            started_at=started_at,
            completed_at=completed_at,
        )