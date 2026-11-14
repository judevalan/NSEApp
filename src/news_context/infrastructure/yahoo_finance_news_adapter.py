"""YahooFinanceNewsAdapter — Anti-Corruption Layer for Yahoo Finance News API

Translates raw yfinance news data into domain NewsArticle objects.
Implements exponential backoff retry (max 3 attempts: 1s -> 2s -> 4s).
Raises NewsFetchError after exhausting retries or on invalid data.

Reference: openspec/specs/news-context/spec.md
"""

import logging
import time
from datetime import UTC, datetime, timedelta
from typing import List
from uuid import uuid4

from ...stock_context.domain.ticker import Ticker
from ..domain import NewsArticle, Sentiment
from ..domain.exceptions import NewsFetchError

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
BACKOFF_SECONDS = [1, 2, 4]


class YahooFinanceNewsAdapter:
    """Fetches news from Yahoo Finance and translates to domain NewsArticle objects."""

    def __init__(self, nse_suffix: str = ".NS", fallback_to_bse: bool = False):
        """Initialize the adapter.
        
        Args:
            nse_suffix: Suffix to append to tickers for NSE (default: ".NS")
        """
        self._nse_suffix = nse_suffix
        self._fallback_to_bse = fallback_to_bse

    def fetch_news(self, ticker: Ticker, limit: int = 10) -> List[NewsArticle]:
        """Fetch latest news for a ticker.

        Args:
            ticker: Stock ticker to fetch news for
            limit: Maximum number of articles to return (default: 10)

        Returns:
            List of NewsArticle domain objects

        Raises:
            NewsFetchError: After 3 failed attempts or on invalid data
        """
        last_error: Exception = Exception("Unknown error")
        for attempt, wait in enumerate(BACKOFF_SECONDS, start=1):
            try:
                return self._fetch_once(ticker, limit)
            except NewsFetchError:
                raise  # Data validation failures — don't retry
            except Exception as exc:
                last_error = exc
                logger.warning(
                    "YahooFinanceNewsAdapter: attempt %d failed for %s: %s",
                    attempt,
                    ticker.value,
                    exc,
                )
                if attempt < MAX_RETRIES:
                    time.sleep(wait)

        raise NewsFetchError(
            ticker.value,
            f"All {MAX_RETRIES} attempts failed. Last error: {last_error}",
        )

    def _fetch_once(self, ticker: Ticker, limit: int) -> List[NewsArticle]:
        """Single fetch attempt — raises on any failure."""
        try:
            import yfinance as yf

            ticker_symbols = [f"{ticker.value}{self._nse_suffix}"]
            if self._fallback_to_bse and self._nse_suffix == ".NS":
                ticker_symbols.append(f"{ticker.value}.BO")
            news_data = []
            for ticker_symbol in ticker_symbols:
                news_data = yf.Ticker(ticker_symbol).news or []
                if news_data:
                    break
        except Exception as exc:
            raise Exception(f"yfinance error: {exc}") from exc

        if not news_data:
            return []  # No news is not an error

        articles: List[NewsArticle] = []
        for item in news_data[:limit]:
            try:
                article = self._parse_news_item(item, ticker)
                articles.append(article)
            except (ValueError, TypeError) as exc:
                logger.warning(
                    "Skipping invalid news item for %s: %s",
                    ticker.value,
                    exc,
                )
                continue

        return articles

    def _parse_news_item(self, item: dict, ticker: Ticker) -> NewsArticle:
        """Parse a single news item from Yahoo Finance into a NewsArticle."""
        # Extract required fields
        headline = item.get("title") or item.get("headline")
        if not headline:
            raise ValueError("Missing headline/title in news item")

        summary = item.get("summary") or item.get("description") or ""
        if len(summary) > 2000:
            summary = summary[:1997] + "..."

        source = item.get("publisher") or "Yahoo Finance"
        url = item.get("link") or item.get("canonicalUrl") or ""
        if isinstance(url, dict):
            url = url.get("url", "")

        # Parse published time
        published_str = item.get("pubDate") or item.get("publishedAt")
        if published_str:
            published_at = _parse_datetime(published_str)
        else:
            published_at = datetime.now(UTC)

        # Extract sentiment (if available from Yahoo Finance)
        sentiment_score = item.get("sentiment", 0.0)
        sentiment = Sentiment.from_score(sentiment_score)

        return NewsArticle(
            article_id=uuid4(),
            ticker=ticker,
            headline=headline,
            summary=summary,
            source=source,
            url=url,
            published_at=published_at,
            fetched_at=datetime.now(UTC),
            sentiment=sentiment,
            sentiment_score=sentiment_score if sentiment_score != 0.0 else None,
        )


def _parse_datetime(value) -> datetime:
    """Parse datetime from various formats."""
    if isinstance(value, datetime):
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    
    if isinstance(value, str):
        # Try ISO format first
        for fmt in (
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S.%fZ",
            "%Y-%m-%dT%H:%M:%S%z",
            "%Y-%m-%d %H:%M:%S",
        ):
            try:
                dt = datetime.strptime(value.replace("+00:00", "Z").rstrip("Z") + "Z", fmt)
                return dt.replace(tzinfo=UTC)
            except ValueError:
                continue
        
        # Fallback: try fromisoformat
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            pass
    
    raise ValueError(f"Cannot parse datetime: {value}")