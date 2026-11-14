"""NewsArticle aggregate root.

Reference: openspec/specs/news-context/spec.md:2 (NewsArticle Aggregate)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Optional
from uuid import UUID, uuid4

from src.stock_context.domain.ticker import Ticker
from .sentiment import Sentiment


class NewsArticleError(Exception):
    """Base exception for NewsArticle errors."""
    pass


class InvalidHeadlineError(NewsArticleError):
    """Raised when headline is invalid."""
    pass


class InvalidSummaryError(NewsArticleError):
    """Raised when summary is invalid."""
    pass


class InvalidPublishedAtError(NewsArticleError):
    """Raised when published_at is in the future."""
    pass


class InvalidSentimentScoreError(NewsArticleError):
    """Raised when sentiment_score is out of range."""
    pass


@dataclass
class NewsArticle:
    """Aggregate root representing a news article about a stock.
    
    Business Rules (from spec.md:2):
    - Every NewsArticle must have a valid Ticker and headline
    - published_at cannot be in the future
    - fetched_at defaults to current UTC time
    - sentiment_score must be between -1.0 and 1.0 (if provided)
    - Articles are immutable once created (append-only log)
    
    Attributes:
        article_id: Unique identifier (UUID)
        ticker: Stock ticker the article relates to
        headline: Article headline (max 500 chars)
        summary: Article summary/description (max 2000 chars)
        source: News source name
        url: Optional link to full article
        published_at: When article was published
        fetched_at: When article was fetched (default: now)
        sentiment: Sentiment classification
        sentiment_score: Optional sentiment score (-1.0 to 1.0)
        
    Reference: openspec/specs/news-context/spec.md:2 (NewsArticle Aggregate)
    """
    
    ticker: Ticker
    headline: str
    summary: str
    source: str
    published_at: datetime
    sentiment: Sentiment
    article_id: UUID = field(default_factory=uuid4)
    url: Optional[str] = None
    fetched_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    sentiment_score: Optional[float] = None
    
    def __post_init__(self) -> None:
        """Validate all fields after initialization.
        
        Raises:
            TypeError: If types are incorrect
            InvalidHeadlineError: If headline is invalid
            InvalidSummaryError: If summary is invalid
            InvalidPublishedAtError: If published_at is in the future
            InvalidSentimentScoreError: If sentiment_score is out of range
        """
        self._validate_headline()
        self._validate_summary()
        self._validate_published_at()
        self._validate_sentiment_score()
    
    def _validate_headline(self) -> None:
        """Validate headline.
        
        Raises:
            TypeError: If headline is not a string
            InvalidHeadlineError: If headline is empty or too long
        """
        if not isinstance(self.headline, str):
            raise TypeError(
                f"headline must be str, not {type(self.headline).__name__}"
            )
        
        stripped = self.headline.strip()
        if not stripped:
            raise InvalidHeadlineError("headline must be non-empty")
        
        if len(stripped) > 500:
            raise InvalidHeadlineError(
                f"headline must be at most 500 characters, got {len(stripped)}"
            )
    
    def _validate_summary(self) -> None:
        """Validate summary.
        
        Raises:
            TypeError: If summary is not a string
            InvalidSummaryError: If summary is empty or too long
        """
        if not isinstance(self.summary, str):
            raise TypeError(
                f"summary must be str, not {type(self.summary).__name__}"
            )
        
        stripped = self.summary.strip()
        if not stripped:
            raise InvalidSummaryError("summary must be non-empty")
        
        if len(stripped) > 2000:
            raise InvalidSummaryError(
                f"summary must be at most 2000 characters, got {len(stripped)}"
            )
    
    def _validate_published_at(self) -> None:
        """Validate published_at is not in the future.
        
        Raises:
            TypeError: If published_at is not a datetime
            InvalidPublishedAtError: If published_at is in the future
        """
        if not isinstance(self.published_at, datetime):
            raise TypeError(
                f"published_at must be datetime, not {type(self.published_at).__name__}"
            )
        
        now = datetime.now(UTC)
        # Make published_at timezone-aware if it isn't
        pub_time = self.published_at
        if pub_time.tzinfo is None:
            pub_time = pub_time.replace(tzinfo=UTC)
        
        if pub_time > now:
            raise InvalidPublishedAtError(
                f"published_at cannot be in the future (got {pub_time.isoformat()})"
            )
    
    def _validate_sentiment_score(self) -> None:
        """Validate sentiment_score is in range [-1.0, 1.0].
        
        Raises:
            TypeError: If sentiment_score is not a number
            InvalidSentimentScoreError: If sentiment_score is out of range
        """
        if self.sentiment_score is None:
            return
        
        if not isinstance(self.sentiment_score, (int, float)):
            raise TypeError(
                f"sentiment_score must be numeric, not {type(self.sentiment_score).__name__}"
            )
        
        if not -1.0 <= self.sentiment_score <= 1.0:
            raise InvalidSentimentScoreError(
                f"sentiment_score must be between -1.0 and 1.0, got {self.sentiment_score}"
            )
    
    @property
    def age_minutes(self) -> int:
        """Calculate the age of this article in minutes.
        
        Returns:
            Number of minutes since the article was published.
        """
        now = datetime.now(UTC)
        pub_time = self.published_at
        if pub_time.tzinfo is None:
            pub_time = pub_time.replace(tzinfo=UTC)
        
        delta = now - pub_time
        return int(delta.total_seconds() / 60)
    
    def __str__(self) -> str:
        """Return string representation."""
        return f"NewsArticle({self.ticker.value}: {self.headline[:50]}...)"
    
    def __repr__(self) -> str:
        """Return detailed string representation."""
        return (
            f"NewsArticle(article_id={self.article_id}, "
            f"ticker={self.ticker.value}, "
            f"headline={self.headline!r}, "
            f"sentiment={self.sentiment.value})"
        )