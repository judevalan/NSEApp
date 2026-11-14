"""Repository pattern abstraction for NewsArticle aggregate.

Reference: openspec/specs/news-context/spec.md:3 (NewsRepository Interface)
"""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from src.stock_context.domain.ticker import Ticker
from .domain.news_article import NewsArticle


class NewsRepository(ABC):
    """Repository abstraction for NewsArticle aggregate persistence.
    
    Defines the interface for accessing and persisting NewsArticle entities.
    Enables dependency inversion: domain logic depends on repository interface,
    not on concrete storage implementation (MongoDB, in-memory, etc.).
    
    Business Rules (from spec.md:3):
    - find_by_ticker returns articles within the specified time window
    - Results are sorted by published_at descending (newest first)
    - limit constrains the maximum number of results
    - Repository implementations handle deduplication by article URL
    
    Reference: openspec/specs/news-context/spec.md:3 (NewsRepository Interface)
    """
    
    @abstractmethod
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
            ValueError: If ticker is invalid or limit/days are negative
            
        Example:
            >>> repo = NewsRepository()
            >>> articles = repo.find_by_ticker(Ticker("SBIN"), limit=5, days=7)
            >>> len(articles)
        """
        pass
    
    @abstractmethod
    def save(self, article: NewsArticle) -> None:
        """Persist a news article.
        
        Args:
            article: NewsArticle to persist
            
        Raises:
            ValueError: If article is invalid
            
        Note:
            - Idempotent: calling save twice with same article is safe
            - Articles are identified by article_id (UUID)
        """
        pass
    
    @abstractmethod
    def exists(self, article_id: UUID) -> bool:
        """Check if an article already exists.
        
        Args:
            article_id: Article UUID to check
            
        Returns:
            True if article exists, False otherwise
        """
        pass
    
    @abstractmethod
    def find_by_url(self, url: str) -> Optional[NewsArticle]:
        """Find an article by its URL (for deduplication).
        
        Args:
            url: Article URL to search for
            
        Returns:
            NewsArticle if found, None otherwise
        """
        pass