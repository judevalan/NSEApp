"""Unit tests for NewsArticle aggregate."""

import pytest
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from src.news_context.domain import NewsArticle, Sentiment
from src.news_context.domain.news_article import (
    InvalidHeadlineError,
    InvalidSummaryError,
    InvalidPublishedAtError,
    InvalidSentimentScoreError,
)
from src.stock_context.domain.ticker import Ticker

pytestmark = pytest.mark.spec("news-context")


class TestNewsArticleCreation:
    """Tests for NewsArticle creation and validation."""
    
    def test_create_valid_article(self):
        """Test creating a valid news article."""
        article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="SBI Reports Record Quarterly Profit",
            summary="State Bank of India reported a 25% increase in Q4 profits...",
            source="Yahoo Finance",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.POSITIVE,
        )
        
        assert article.ticker.value == "SBIN"
        assert article.headline == "SBI Reports Record Quarterly Profit"
        assert article.sentiment == Sentiment.POSITIVE
        assert article.article_id is not None
        assert article.fetched_at is not None
    
    def test_create_article_with_all_fields(self):
        """Test creating an article with all optional fields."""
        article_id = uuid4()
        published = datetime.now(UTC) - timedelta(hours=2)
        fetched = datetime.now(UTC)
        
        article = NewsArticle(
            article_id=article_id,
            ticker=Ticker("RELI"),  # Ticker max is 5 chars
            headline="Reliance announces new energy initiative",
            summary="Reliance Industries has announced a major investment in renewable energy...",
            source="Economic Times",
            url="https://economictimes.com/reliance-energy",
            published_at=published,
            fetched_at=fetched,
            sentiment=Sentiment.POSITIVE,
            sentiment_score=0.85,
        )
        
        assert article.article_id == article_id
        assert article.url == "https://economictimes.com/reliance-energy"
        assert article.sentiment_score == 0.85
    
    def test_create_article_with_sentiment_score(self):
        """Test creating an article with sentiment score."""
        article = NewsArticle(
            ticker=Ticker("TCS"),
            headline="TCS wins major contract",
            summary="Tata Consultancy Services has won a $500M contract...",
            source="Business Standard",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.POSITIVE,
            sentiment_score=0.75,
        )
        
        assert article.sentiment_score == 0.75
    
    def test_article_id_is_auto_generated(self):
        """Test that article_id is auto-generated if not provided."""
        article1 = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Test headline",
            summary="Test summary",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.NEUTRAL,
        )
        article2 = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Test headline 2",
            summary="Test summary 2",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.NEUTRAL,
        )
        
        assert article1.article_id != article2.article_id


class TestNewsArticleValidation:
    """Tests for NewsArticle validation rules."""
    
    def test_invalid_headline_empty(self):
        """Test that empty headline raises error."""
        with pytest.raises(InvalidHeadlineError, match="headline must be non-empty"):
            NewsArticle(
                ticker=Ticker("SBIN"),
                headline="",
                summary="Test summary",
                source="Test Source",
                published_at=datetime.now(UTC),
                sentiment=Sentiment.NEUTRAL,
            )
    
    def test_invalid_headline_whitespace_only(self):
        """Test that whitespace-only headline raises error."""
        with pytest.raises(InvalidHeadlineError, match="headline must be non-empty"):
            NewsArticle(
                ticker=Ticker("SBIN"),
                headline="   ",
                summary="Test summary",
                source="Test Source",
                published_at=datetime.now(UTC),
                sentiment=Sentiment.NEUTRAL,
            )
    
    def test_invalid_headline_too_long(self):
        """Test that headline over 500 chars raises error."""
        long_headline = "x" * 501
        with pytest.raises(InvalidHeadlineError, match="headline must be at most 500"):
            NewsArticle(
                ticker=Ticker("SBIN"),
                headline=long_headline,
                summary="Test summary",
                source="Test Source",
                published_at=datetime.now(UTC),
                sentiment=Sentiment.NEUTRAL,
            )
    
    def test_valid_headline_max_length(self):
        """Test that headline at exactly 500 chars is valid."""
        headline_500 = "x" * 500
        article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline=headline_500,
            summary="Test summary",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.NEUTRAL,
        )
        assert len(article.headline) == 500
    
    def test_invalid_summary_empty(self):
        """Test that empty summary raises error."""
        with pytest.raises(InvalidSummaryError, match="summary must be non-empty"):
            NewsArticle(
                ticker=Ticker("SBIN"),
                headline="Valid headline",
                summary="",
                source="Test Source",
                published_at=datetime.now(UTC),
                sentiment=Sentiment.NEUTRAL,
            )
    
    def test_invalid_summary_too_long(self):
        """Test that summary over 2000 chars raises error."""
        long_summary = "x" * 2001
        with pytest.raises(InvalidSummaryError, match="summary must be at most 2000"):
            NewsArticle(
                ticker=Ticker("SBIN"),
                headline="Valid headline",
                summary=long_summary,
                source="Test Source",
                published_at=datetime.now(UTC),
                sentiment=Sentiment.NEUTRAL,
            )
    
    def test_invalid_published_at_in_future(self):
        """Test that future published_at raises error."""
        future_time = datetime.now(UTC) + timedelta(days=1)
        with pytest.raises(InvalidPublishedAtError, match="published_at cannot be in the future"):
            NewsArticle(
                ticker=Ticker("SBIN"),
                headline="Valid headline",
                summary="Valid summary",
                source="Test Source",
                published_at=future_time,
                sentiment=Sentiment.NEUTRAL,
            )
    
    def test_valid_published_at_in_past(self):
        """Test that past published_at is valid."""
        past_time = datetime.now(UTC) - timedelta(days=30)
        article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Valid headline",
            summary="Valid summary",
            source="Test Source",
            published_at=past_time,
            sentiment=Sentiment.NEUTRAL,
        )
        assert article.published_at == past_time
    
    def test_invalid_sentiment_score_too_high(self):
        """Test that sentiment_score > 1.0 raises error."""
        with pytest.raises(InvalidSentimentScoreError, match="sentiment_score must be between"):
            NewsArticle(
                ticker=Ticker("SBIN"),
                headline="Valid headline",
                summary="Valid summary",
                source="Test Source",
                published_at=datetime.now(UTC),
                sentiment=Sentiment.POSITIVE,
                sentiment_score=1.5,
            )
    
    def test_invalid_sentiment_score_too_low(self):
        """Test that sentiment_score < -1.0 raises error."""
        with pytest.raises(InvalidSentimentScoreError, match="sentiment_score must be between"):
            NewsArticle(
                ticker=Ticker("SBIN"),
                headline="Valid headline",
                summary="Valid summary",
                source="Test Source",
                published_at=datetime.now(UTC),
                sentiment=Sentiment.NEGATIVE,
                sentiment_score=-1.5,
            )
    
    def test_valid_sentiment_score_boundaries(self):
        """Test that sentiment_score at boundaries is valid."""
        # Test -1.0
        article1 = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Valid headline",
            summary="Valid summary",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.NEGATIVE,
            sentiment_score=-1.0,
        )
        assert article1.sentiment_score == -1.0
        
        # Test 1.0
        article2 = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Valid headline",
            summary="Valid summary",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.POSITIVE,
            sentiment_score=1.0,
        )
        assert article2.sentiment_score == 1.0


class TestNewsArticleProperties:
    """Tests for NewsArticle computed properties."""
    
    def test_age_minutes_recent_article(self):
        """Test age_minutes for a recent article."""
        recent_time = datetime.now(UTC) - timedelta(minutes=30)
        article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Test headline",
            summary="Test summary",
            source="Test Source",
            published_at=recent_time,
            sentiment=Sentiment.NEUTRAL,
        )
        
        # Age should be approximately 30 minutes (within 1 minute tolerance)
        assert 29 <= article.age_minutes <= 31
    
    def test_age_minutes_old_article(self):
        """Test age_minutes for an old article."""
        old_time = datetime.now(UTC) - timedelta(days=5)
        article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Test headline",
            summary="Test summary",
            source="Test Source",
            published_at=old_time,
            sentiment=Sentiment.NEUTRAL,
        )
        
        # Age should be approximately 5 days = 7200 minutes (within tolerance)
        assert 7100 <= article.age_minutes <= 7300


class TestNewsArticleStringRepresentation:
    """Tests for NewsArticle string representations."""
    
    def test_str_representation(self):
        """Test __str__ method."""
        article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="SBI Reports Record Quarterly Profit",
            summary="Test summary",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.POSITIVE,
        )
        
        str_repr = str(article)
        assert "SBIN" in str_repr
        assert "SBI Reports Record Quarterly Profit" in str_repr
    
    def test_repr_representation(self):
        """Test __repr__ method."""
        article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Test headline",
            summary="Test summary",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.POSITIVE,
        )
        
        repr_str = repr(article)
        assert "NewsArticle" in repr_str
        assert "SBIN" in repr_str
        assert "positive" in repr_str


class TestSentiment:
    """Tests for Sentiment enum."""
    
    def test_sentiment_values(self):
        """Test Sentiment enum values."""
        assert Sentiment.POSITIVE.value == "positive"
        assert Sentiment.NEGATIVE.value == "negative"
        assert Sentiment.NEUTRAL.value == "neutral"
    
    def test_sentiment_from_score_positive(self):
        """Test sentiment_from_score for positive values."""
        assert Sentiment.from_score(0.5) == Sentiment.POSITIVE
        assert Sentiment.from_score(1.0) == Sentiment.POSITIVE
    
    def test_sentiment_from_score_negative(self):
        """Test sentiment_from_score for negative values."""
        assert Sentiment.from_score(-0.5) == Sentiment.NEGATIVE
        assert Sentiment.from_score(-1.0) == Sentiment.NEGATIVE
    
    def test_sentiment_from_score_neutral(self):
        """Test sentiment_from_score for neutral values."""
        assert Sentiment.from_score(0.0) == Sentiment.NEUTRAL
        assert Sentiment.from_score(0.1) == Sentiment.NEUTRAL
        assert Sentiment.from_score(-0.1) == Sentiment.NEUTRAL
    
    def test_sentiment_boundary_values(self):
        """Test sentiment_from_score boundary values."""
        # At exactly 0.2, should be NEUTRAL (not > 0.2)
        assert Sentiment.from_score(0.2) == Sentiment.NEUTRAL
        # At exactly -0.2, should be NEUTRAL (not < -0.2)
        assert Sentiment.from_score(-0.2) == Sentiment.NEUTRAL
        # Just above 0.2 is POSITIVE
        assert Sentiment.from_score(0.21) == Sentiment.POSITIVE
        # Just below -0.2 is NEGATIVE
        assert Sentiment.from_score(-0.21) == Sentiment.NEGATIVE
