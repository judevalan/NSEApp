"""In-memory fake repository for testing.

Reference: openspec/specs/news-context/spec.md:4 (In-Memory Fake Repository)
"""

from datetime import UTC, datetime, timedelta
from typing import Dict, List, Optional
from uuid import UUID

from src.stock_context.domain.ticker import Ticker
from ..domain.news_article import NewsArticle
from ..repository import NewsRepository


class FakeNewsRepository(NewsRepository):
    """In-memory implementation of NewsRepository for testing.
    
    This implementation stores articles in a dictionary and is suitable
    for unit tests that don't require MongoDB.
    
    Reference: openspec/specs/news-context/spec.md:4 (In-Memory Fake Repository)
    """
    
    def __init__(self) -> None:
        """Initialize empty repository."""
        self._articles: Dict[UUID, NewsArticle] = {}
        self._url_index: Dict[str, NewsArticle] = {}
    
    def find_by_ticker(
        self,
        ticker: Ticker,
        limit: int = 10,
        days: int = 7,
    ) -> List[NewsArticle]:
        """Find news articles for a ticker within a time window.
        
        Args:
            ticker: Stock ticker to search for
            limit: Maximum number of articles to return (default: 10)
            days: Number of days to look back (default: 7)
            
        Returns:
            List of NewsArticle sorted by published_at descending
            
        Raises:
            ValueError: If limit or days are negative
        """
        if limit < 0:
            raise ValueError("limit must be non-negative")
        if days < 0:
            raise ValueError("days must be non-negative")
        
        cutoff = datetime.now(UTC) - timedelta(days=days)
        
        # Filter articles by ticker and time window
        matching = [
            article for article in self._articles.values()
            if article.ticker.value == ticker.value
            and article.published_at >= cutoff
        ]
        
        # Sort by published_at descending (newest first)
        matching.sort(key=lambda a: a.published_at, reverse=True)
        
        # Apply limit
        return matching[:limit]

    def find(self, ticker: Ticker, limit: int = 10, days: int = 7) -> List[NewsArticle]:
        """Compatibility alias for the repository query contract."""
        return self.find_by_ticker(ticker, limit=limit, days=days)

    def get_news(self, ticker: Ticker, limit: int = 10, days: int = 7) -> List[NewsArticle]:
        """Compatibility alias for callers using the older repository name."""
        return self.find_by_ticker(ticker, limit=limit, days=days)
    
    def save(self, article: NewsArticle) -> None:
        """Persist a news article.
        
        Args:
            article: NewsArticle to persist
            
        Note:
            - Idempotent: calling save twice with same article is safe
            - Articles are identified by article_id (UUID)
        """
        self._articles[article.article_id] = article
        
        # Also index by URL if present
        if article.url:
            self._url_index[article.url] = article
    
    def exists(self, article_id: UUID) -> bool:
        """Check if an article already exists.
        
        Args:
            article_id: Article UUID to check
            
        Returns:
            True if article exists, False otherwise
        """
        return article_id in self._articles
    
    def find_by_url(self, url: str) -> Optional[NewsArticle]:
        """Find an article by its URL (for deduplication).
        
        Args:
            url: Article URL to search for
            
        Returns:
            NewsArticle if found, None otherwise
        """
        return self._url_index.get(url)
    
    def clear(self) -> None:
        """Clear all articles from the repository.
        
        Useful for test cleanup.
        """
        self._articles.clear()
        self._url_index.clear()
    
    def count(self) -> int:
        """Return the number of articles in the repository."""
        return len(self._articles)