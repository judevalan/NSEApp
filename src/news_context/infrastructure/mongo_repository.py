"""MongoDB-backed NewsRepository implementation.

Reference: openspec/specs/news-context/spec.md:4 (MongoDB Repository)
"""

import logging
from datetime import UTC, datetime, timedelta
from typing import List, Optional
from uuid import UUID

from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo.collection import Collection
from pymongo.database import Database

from src.stock_context.domain.ticker import Ticker
from src.news_context.domain import NewsArticle, Sentiment
from src.news_context.repository import NewsRepository

logger = logging.getLogger(__name__)

# TTL: 30 days in seconds
NEWS_TTL_SECONDS = 30 * 24 * 60 * 60


class MongoNewsRepository(NewsRepository):
    """MongoDB implementation of NewsRepository.
    
    Stores news articles in the `news_articles` collection with:
    - Compound index on (ticker.value, published_at) for efficient ticker+time queries
    - Unique index on url for deduplication
    - TTL index on fetched_at for automatic cleanup after 30 days
    
    Reference: openspec/specs/news-context/spec.md:4 (MongoDB Repository)
    """
    
    def __init__(self, client: MongoClient, database: Database):
        """Initialize MongoDB repository.
        
        Args:
            client: PyMongo MongoClient instance
            database: PyMongo Database instance (e.g., client["nseapp"])
        """
        self._client = client
        self._db = database
        self._collection: Collection = database["news_articles"]
        self._ensure_indexes()
    
    def _ensure_indexes(self) -> None:
        """Create indexes if they don't exist."""
        try:
            # Compound index for ticker + time range queries
            self._collection.create_index(
                [("ticker.value", ASCENDING), ("published_at", DESCENDING)],
                name="ticker_published_at_idx",
            )
            
            # Unique index on URL for deduplication
            self._collection.create_index(
                "url",
                unique=True,
                sparse=True,
                name="url_unique_idx",
            )
            
            # TTL index for automatic cleanup (30 days)
            self._collection.create_index(
                "fetched_at",
                expireAfterSeconds=NEWS_TTL_SECONDS,
                name="fetched_at_ttl_idx",
            )
            
            logger.info("MongoNewsRepository: indexes created/verified")
        except Exception as exc:
            logger.warning("MongoNewsRepository: failed to create indexes: %s", exc)
    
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
        
        cursor = self._collection.find(
            {
                "ticker.value": ticker.value,
                "published_at": {"$gte": cutoff},
            }
        ).sort("published_at", DESCENDING).limit(limit)
        
        articles: List[NewsArticle] = []
        for doc in cursor:
            try:
                article = self._doc_to_article(doc)
                articles.append(article)
            except Exception as exc:
                logger.warning(
                    "MongoNewsRepository: failed to parse article %s: %s",
                    doc.get("_id"),
                    exc,
                )
                continue
        
        return articles
    
    def save(self, article: NewsArticle) -> None:
        """Persist a news article.
        
        Args:
            article: NewsArticle to persist
            
        Note:
            - Idempotent: calling save twice with same URL is safe (upsert)
            - Articles are identified by article_id (UUID)
        """
        doc = self._article_to_doc(article)
        
        # Use upsert to handle duplicates gracefully
        self._collection.update_one(
            {"_id": str(article.article_id)},
            {"$set": doc},
            upsert=True,
        )
    
    def exists(self, article_id: UUID) -> bool:
        """Check if an article already exists.
        
        Args:
            article_id: Article UUID to check
            
        Returns:
            True if article exists, False otherwise
        """
        result = self._collection.find_one(
            {"_id": str(article_id)},
            {"_id": 1},
        )
        return result is not None
    
    def find_by_url(self, url: str) -> Optional[NewsArticle]:
        """Find an article by its URL (for deduplication).
        
        Args:
            url: Article URL to search for
            
        Returns:
            NewsArticle if found, None otherwise
        """
        doc = self._collection.find_one({"url": url})
        if doc is None:
            return None
        
        return self._doc_to_article(doc)
    
    def _article_to_doc(self, article: NewsArticle) -> dict:
        """Convert NewsArticle to MongoDB document format."""
        return {
            "_id": str(article.article_id),
            "ticker": {
                "value": article.ticker.value,
            },
            "headline": article.headline,
            "summary": article.summary,
            "source": article.source,
            "url": article.url,
            "published_at": article.published_at,
            "fetched_at": article.fetched_at,
            "sentiment": article.sentiment.value,
            "sentiment_score": article.sentiment_score,
        }
    
    def _doc_to_article(self, doc: dict) -> NewsArticle:
        """Convert MongoDB document to NewsArticle."""
        from src.stock_context.domain.ticker import Ticker
        
        return NewsArticle(
            ticker=Ticker(doc["ticker"]["value"]),
            headline=doc["headline"],
            summary=doc["summary"],
            source=doc["source"],
            url=doc.get("url"),
            published_at=doc["published_at"],
            sentiment=Sentiment(doc["sentiment"]),
            sentiment_score=doc.get("sentiment_score"),
            article_id=UUID(doc["_id"]),
            fetched_at=doc.get("fetched_at", datetime.now(UTC)),
        )