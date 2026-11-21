"""Unit tests for YahooFinanceNewsAdapter."""

import pytest
from datetime import UTC, datetime
from unittest.mock import MagicMock, patch
from uuid import uuid4

from src.news_context.domain import NewsArticle, Sentiment
from src.news_context.domain.exceptions import NewsFetchError
from src.news_context.infrastructure.yahoo_finance_news_adapter import (
    YahooFinanceNewsAdapter,
    _parse_datetime,
)
from src.stock_context.domain.ticker import Ticker

pytestmark = pytest.mark.spec("news-context")


class TestYahooFinanceNewsAdapter:
    """Tests for YahooFinanceNewsAdapter."""

    @pytest.fixture
    def adapter(self):
        """Create adapter instance for testing."""
        return YahooFinanceNewsAdapter()

    @pytest.fixture
    def ticker(self):
        """Create a test ticker."""
        return Ticker("SBIN")

    def test_fetch_news_returns_empty_list_when_no_news(self, adapter, ticker):
        """When Yahoo Finance returns no news, adapter returns empty list."""
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = []
            result = adapter.fetch_news(ticker)
            assert result == []

    def test_fetch_news_parses_single_article(self, adapter, ticker):
        """When Yahoo Finance returns one article, adapter parses it correctly."""
        mock_news_item = {
            "title": "SBI Reports Record Profit",
            "summary": "State Bank of India reported strong quarterly results.",
            "publisher": "Economic Times",
            "link": "https://example.com/news/123",
            "pubDate": "2026-05-30T10:30:00Z",
            "sentiment": 0.75,
        }
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = [mock_news_item]
            result = adapter.fetch_news(ticker)
            assert len(result) == 1
            article = result[0]
            assert article.headline == "SBI Reports Record Profit"
            assert article.summary == "State Bank of India reported strong quarterly results."
            assert article.source == "Economic Times"
            assert article.url == "https://example.com/news/123"
            assert article.sentiment == Sentiment.POSITIVE
            assert article.ticker == ticker

    def test_fetch_news_uses_headline_when_title_missing(self, adapter, ticker):
        """When title is missing, adapter falls back to headline field."""
        mock_news_item = {
            "headline": "Fallback Headline",
            "summary": "Some summary",
            "publisher": "Test Source",
            "sentiment": 0.0,
        }
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = [mock_news_item]
            result = adapter.fetch_news(ticker)
            assert len(result) == 1
            assert result[0].headline == "Fallback Headline"

    def test_fetch_news_truncates_long_summary(self, adapter, ticker):
        """When summary exceeds 2000 chars, adapter truncates it."""
        long_summary = "A" * 3000
        mock_news_item = {
            "title": "Test Headline",
            "summary": long_summary,
            "publisher": "Test Source",
            "sentiment": 0.0,
        }
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = [mock_news_item]
            result = adapter.fetch_news(ticker)
            assert len(result) == 1
            assert len(result[0].summary) == 2000
            assert result[0].summary.endswith("...")

    def test_fetch_news_respects_limit(self, adapter, ticker):
        """Adapter returns at most `limit` articles."""
        mock_news_items = [
            {
                "title": f"News Item {i}",
                "summary": f"Summary {i}",
                "publisher": "Test",
                "sentiment": 0.0,
            }
            for i in range(15)
        ]
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = mock_news_items
            result = adapter.fetch_news(ticker, limit=5)
            assert len(result) == 5

    def test_fetch_news_uses_nse_suffix(self, adapter, ticker):
        """Adapter appends .NS suffix to ticker for NSE."""
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = []
            adapter.fetch_news(ticker)
            mock_ticker.assert_called_once_with("SBIN.NS")

    def test_fetch_news_custom_suffix(self):
        """Adapter uses custom suffix when provided."""
        adapter = YahooFinanceNewsAdapter(nse_suffix=".BO")
        ticker = Ticker("RELI")
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = []
            adapter.fetch_news(ticker)
            mock_ticker.assert_called_once_with("RELI.BO")

    def test_fetch_news_raises_error_on_yfinance_failure(self, adapter, ticker):
        """When yfinance raises exception, adapter raises NewsFetchError."""
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.side_effect = Exception("Network error")
            with pytest.raises(NewsFetchError) as exc_info:
                adapter.fetch_news(ticker)
            assert "SBIN" in str(exc_info.value)
            assert "Network error" in str(exc_info.value)

    def test_fetch_news_retries_on_transient_failure(self, adapter, ticker):
        """Adapter retries up to 3 times on transient failures."""
        call_count = 0

        def failing_then_succeeding(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception("Transient error")
            return MagicMock(news=[])

        with patch("yfinance.Ticker", side_effect=failing_then_succeeding):
            result = adapter.fetch_news(ticker)
            assert result == []
            assert call_count == 3

    def test_fetch_news_skips_invalid_items(self, adapter, ticker):
        """Adapter skips news items that cannot be parsed."""
        valid_item = {
            "title": "Valid Headline",
            "summary": "Valid summary",
            "publisher": "Test",
            "sentiment": 0.0,
        }
        invalid_item = {
            # Missing title/headline
            "summary": "Invalid",
        }
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = [invalid_item, valid_item]
            result = adapter.fetch_news(ticker)
            assert len(result) == 1
            assert result[0].headline == "Valid Headline"

    def test_fetch_news_parses_canonical_url(self, adapter, ticker):
        """Adapter handles URL as dict (canonicalUrl format)."""
        mock_news_item = {
            "title": "Test Headline",
            "summary": "Test summary",
            "publisher": "Test",
            "canonicalUrl": {"url": "https://example.com/article"},
            "sentiment": 0.0,
        }
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = [mock_news_item]
            result = adapter.fetch_news(ticker)
            assert result[0].url == "https://example.com/article"

    def test_fetch_news_defaults_missing_sentiment(self, adapter, ticker):
        """When sentiment is missing, adapter defaults to NEUTRAL."""
        mock_news_item = {
            "title": "Test Headline",
            "summary": "Test summary",
            "publisher": "Test",
            # No sentiment field
        }
        with patch("yfinance.Ticker") as mock_ticker:
            mock_ticker.return_value.news = [mock_news_item]
            result = adapter.fetch_news(ticker)
            assert result[0].sentiment == Sentiment.NEUTRAL


class TestParseDatetime:
    """Tests for _parse_datetime helper function."""

    def test_parse_iso_format_with_z_suffix(self):
        """Parses ISO datetime with Z suffix."""
        result = _parse_datetime("2026-05-30T10:30:00Z")
        assert result.year == 2026
        assert result.month == 5
        assert result.day == 30
        assert result.tzinfo == UTC

    def test_parse_iso_format_with_microseconds(self):
        """Parses ISO datetime with microseconds."""
        result = _parse_datetime("2026-05-30T10:30:00.123456Z")
        assert result.year == 2026
        assert result.microsecond == 123456

    def test_parse_datetime_object(self):
        """Passes through datetime objects with timezone."""
        dt = datetime(2026, 5, 30, 10, 30, tzinfo=UTC)
        result = _parse_datetime(dt)
        assert result == dt

    def test_parse_datetime_object_without_tz(self):
        """Adds UTC timezone to naive datetime objects."""
        dt = datetime(2026, 5, 30, 10, 30)
        result = _parse_datetime(dt)
        assert result.tzinfo == UTC

    def test_parse_fromisoformat(self):
        """Parses datetime using fromisoformat."""
        result = _parse_datetime("2026-05-30T10:30:00+00:00")
        assert result.year == 2026
        assert result.tzinfo == UTC

    def test_parse_invalid_raises_error(self):
        """Raises ValueError for unparseable input."""
        with pytest.raises(ValueError, match="Cannot parse datetime"):
            _parse_datetime("not a date")
