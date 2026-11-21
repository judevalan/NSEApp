"""Unit tests for NewsFetcherService."""

import pytest
from datetime import UTC, datetime
from unittest.mock import Mock, MagicMock

from uuid import uuid4

from src.news_context.domain import NewsArticle, Sentiment
from src.news_context.domain.exceptions import NewsFetchError
from src.stock_context.domain.ticker import Ticker
from src.news_context.service import (
    BatchFetchResult,
    FetchResult,
    NewsFetcherService,
)

pytestmark = pytest.mark.spec("news-context")


class TestNewsFetcherService:
    """Tests for NewsFetcherService."""

    @pytest.fixture
    def mock_adapter(self):
        """Create a mock YahooFinanceNewsAdapter."""
        return Mock()

    @pytest.fixture
    def mock_repository(self):
        """Create a mock NewsRepository."""
        return Mock()

    @pytest.fixture
    def service(self, mock_adapter, mock_repository):
        """Create a NewsFetcherService with mocks."""
        return NewsFetcherService(mock_adapter, mock_repository)

    @pytest.fixture
    def sample_article(self):
        """Create a sample news article."""
        return NewsArticle(
            article_id=uuid4(),
            ticker=Ticker("AAPL"),
            headline="Apple announces new product",
            summary="Apple announced a new iPhone today.",
            url="https://example.com/news/123",
            source="TechNews",
            published_at=datetime(2024, 1, 15, 10, 0, 0, tzinfo=UTC),
            sentiment=Sentiment.POSITIVE,
            sentiment_score=0.75,
        )

    def test_fetch_for_ticker_success(
        self,
        service,
        mock_adapter,
        mock_repository,
        sample_article,
    ):
        """Test successful fetch for a single ticker."""
        mock_adapter.fetch_news.return_value = [sample_article]
        mock_repository.exists.return_value = False

        ticker = Ticker("AAPL")
        result = service.fetch_for_ticker(ticker, limit=10)

        assert result.ticker == "AAPL"
        assert result.articles_fetched == 1
        assert result.duplicates_skipped == 0
        assert result.success is True
        assert len(result.errors) == 0
        mock_repository.save.assert_called_once_with(sample_article)

    def test_fetch_for_ticker_skips_duplicates(
        self,
        service,
        mock_adapter,
        mock_repository,
        sample_article,
    ):
        """Test that duplicates are skipped."""
        mock_adapter.fetch_news.return_value = [sample_article]
        mock_repository.exists.return_value = True

        ticker = Ticker("AAPL")
        result = service.fetch_for_ticker(ticker, limit=10)

        assert result.articles_fetched == 0
        assert result.duplicates_skipped == 1
        assert result.success is True
        mock_repository.save.assert_not_called()

    def test_fetch_for_ticker_handles_fetch_error(
        self,
        service,
        mock_adapter,
    ):
        """Test handling of fetch errors."""
        mock_adapter.fetch_news.side_effect = NewsFetchError("AAPL", "Network error")

        ticker = Ticker("AAPL")
        result = service.fetch_for_ticker(ticker, limit=10)

        assert result.articles_fetched == 0
        assert result.duplicates_skipped == 0
        assert result.success is False
        assert "Network error" in result.errors[0]

    def test_fetch_for_ticker_continues_on_save_error(
        self,
        service,
        mock_adapter,
        mock_repository,
        sample_article,
    ):
        """Test that save errors don't stop processing."""
        mock_adapter.fetch_news.return_value = [sample_article]
        mock_repository.exists.return_value = False
        mock_repository.save.side_effect = Exception("DB error")

        ticker = Ticker("AAPL")
        result = service.fetch_for_ticker(ticker, limit=10)

        assert result.articles_fetched == 0
        assert result.success is False
        assert "Save failed" in result.errors[0]

    def test_fetch_for_tickers_batch(
        self,
        service,
        mock_adapter,
        mock_repository,
        sample_article,
    ):
        """Test batch fetching for multiple tickers."""
        article_aapl = NewsArticle(
            article_id=uuid4(),
            ticker=Ticker("AAPL"),
            headline="Apple news",
            summary="Apple announced something.",
            url="https://example.com/aapl",
            source="TechNews",
            published_at=datetime(2024, 1, 15, 10, 0, 0, tzinfo=UTC),
            sentiment=Sentiment.POSITIVE,
            sentiment_score=0.75,
        )
        article_googl = NewsArticle(
            article_id=uuid4(),
            ticker=Ticker("GOOGL"),
            headline="Google news",
            summary="Google announced something.",
            url="https://example.com/googl",
            source="TechNews",
            published_at=datetime(2024, 1, 15, 11, 0, 0, tzinfo=UTC),
            sentiment=Sentiment.NEGATIVE,
            sentiment_score=-0.25,
        )

        def fetch_side_effect(ticker, limit=10):
            if ticker.value == "AAPL":
                return [article_aapl]
            return [article_googl]

        mock_adapter.fetch_news.side_effect = fetch_side_effect
        mock_repository.exists.return_value = False

        tickers = [Ticker("AAPL"), Ticker("GOOGL")]
        result = service.fetch_for_tickers(tickers, limit=10)

        assert result.total_tickers == 2
        assert result.successful == 2
        assert result.failed == 0
        assert result.total_articles == 2
        assert result.total_duplicates == 0

    def test_fetch_for_tickers_partial_failure(
        self,
        service,
        mock_adapter,
        mock_repository,
        sample_article,
    ):
        """Test batch fetch with some failures."""
        article_aapl = NewsArticle(
            article_id="news-aapl",
            ticker=Ticker("AAPL"),
            headline="Apple news",
            summary="Apple announced something.",
            url="https://example.com/aapl",
            source="TechNews",
            published_at=datetime(2024, 1, 15, 10, 0, 0, tzinfo=UTC),
            sentiment=Sentiment.POSITIVE,
            sentiment_score=0.75,
        )

        def fetch_side_effect(ticker, limit=10):
            if ticker.value == "AAPL":
                return [article_aapl]
            raise NewsFetchError("GOOGL", "Failed to fetch")

        mock_adapter.fetch_news.side_effect = fetch_side_effect
        mock_repository.exists.return_value = False

        tickers = [Ticker("AAPL"), Ticker("GOOGL")]
        result = service.fetch_for_tickers(tickers, limit=10)

        assert result.total_tickers == 2
        assert result.successful == 1
        assert result.failed == 1
        assert result.total_articles == 1


class TestFetchResult:
    """Tests for FetchResult dataclass."""

    def test_success_property_true(self):
        """Test success property when no errors."""
        result = FetchResult(
            ticker="AAPL",
            articles_fetched=5,
            duplicates_skipped=2,
            errors=[],
            duration_ms=100.0,
        )
        assert result.success is True

    def test_success_property_false(self):
        """Test success property when errors present."""
        result = FetchResult(
            ticker="AAPL",
            articles_fetched=0,
            duplicates_skipped=0,
            errors=["Network error"],
            duration_ms=100.0,
        )
        assert result.success is False


class TestBatchFetchResult:
    """Tests for BatchFetchResult dataclass."""

    def test_duration_seconds(self):
        """Test duration calculation."""
        started = datetime(2024, 1, 15, 10, 0, 0, tzinfo=UTC)
        completed = datetime(2024, 1, 15, 10, 0, 5, tzinfo=UTC)

        result = BatchFetchResult(
            total_tickers=3,
            successful=2,
            failed=1,
            total_articles=10,
            total_duplicates=5,
            ticker_results=[],
            started_at=started,
            completed_at=completed,
        )

        assert result.duration_seconds == 5.0
