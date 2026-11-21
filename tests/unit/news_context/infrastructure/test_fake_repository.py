"""Unit tests for FakeNewsRepository."""

import pytest
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from src.news_context.infrastructure import FakeNewsRepository
from src.news_context.domain import NewsArticle, Sentiment
from src.stock_context.domain.ticker import Ticker

pytestmark = pytest.mark.spec("news-context")


class TestFakeNewsRepository:
    """Tests for FakeNewsRepository."""
    
    @pytest.fixture
    def repo(self):
        """Create a fresh repository for each test."""
        return FakeNewsRepository()
    
    @pytest.fixture
    def sample_article(self):
        """Create a sample article."""
        return NewsArticle(
            ticker=Ticker("SBIN"),
            headline="SBI Reports Record Quarterly Profit",
            summary="State Bank of India reported a 25% increase in Q4 profits...",
            source="Yahoo Finance",
            published_at=datetime.now(UTC) - timedelta(hours=2),
            sentiment=Sentiment.POSITIVE,
            sentiment_score=0.75,
        )
    
    def test_save_and_find_by_ticker(self, repo, sample_article):
        """Test saving an article and finding it by ticker."""
        repo.save(sample_article)
        
        articles = repo.find_by_ticker(Ticker("SBIN"))
        
        assert len(articles) == 1
        assert articles[0].headline == sample_article.headline
    
    def test_find_by_ticker_no_results(self, repo):
        """Test finding ticker with no articles."""
        articles = repo.find_by_ticker(Ticker("NTFN"))  # Valid 4-char ticker
        
        assert len(articles) == 0
    
    def test_find_by_ticker_with_limit(self, repo):
        """Test finding articles with limit."""
        # Create 15 articles
        for i in range(15):
            article = NewsArticle(
                ticker=Ticker("SBIN"),
                headline=f"Article {i}",
                summary=f"Summary {i}",
                source="Test Source",
                published_at=datetime.now(UTC) - timedelta(hours=i),
                sentiment=Sentiment.NEUTRAL,
            )
            repo.save(article)
        
        articles = repo.find_by_ticker(Ticker("SBIN"), limit=5)
        
        assert len(articles) == 5
    
    def test_find_by_ticker_with_days_filter(self, repo):
        """Test finding articles within time window."""
        # Create articles at different times
        old_article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Old Article",
            summary="Old summary",
            source="Test Source",
            published_at=datetime.now(UTC) - timedelta(days=10),
            sentiment=Sentiment.NEUTRAL,
        )
        recent_article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Recent Article",
            summary="Recent summary",
            source="Test Source",
            published_at=datetime.now(UTC) - timedelta(days=2),
            sentiment=Sentiment.NEUTRAL,
        )
        
        repo.save(old_article)
        repo.save(recent_article)
        
        # Should only find the recent article (within 7 days)
        articles = repo.find_by_ticker(Ticker("SBIN"), days=7)
        
        assert len(articles) == 1
        assert articles[0].headline == "Recent Article"
    
    def test_find_by_ticker_sorted_by_published_at_desc(self, repo):
        """Test that results are sorted by published_at descending."""
        # Create articles at different times
        for i in range(5):
            article = NewsArticle(
                ticker=Ticker("SBIN"),
                headline=f"Article {i}",
                summary=f"Summary {i}",
                source="Test Source",
                published_at=datetime.now(UTC) - timedelta(hours=i),
                sentiment=Sentiment.NEUTRAL,
            )
            repo.save(article)
        
        articles = repo.find_by_ticker(Ticker("SBIN"))
        
        # Verify descending order
        for i in range(len(articles) - 1):
            assert articles[i].published_at >= articles[i + 1].published_at
    
    def test_exists_true(self, repo, sample_article):
        """Test exists returns True for existing article."""
        repo.save(sample_article)
        
        assert repo.exists(sample_article.article_id) is True
    
    def test_exists_false(self, repo):
        """Test exists returns False for non-existing article."""
        assert repo.exists(uuid4()) is False
    
    def test_find_by_url(self, repo, sample_article):
        """Test finding article by URL."""
        url = "https://finance.yahoo.com/news/sbi-profit"
        sample_article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="Test headline",
            summary="Test summary",
            source="Test Source",
            url=url,
            published_at=datetime.now(UTC),
            sentiment=Sentiment.NEUTRAL,
        )
        repo.save(sample_article)
        
        found = repo.find_by_url(url)
        
        assert found is not None
        assert found.headline == "Test headline"
    
    def test_find_by_url_not_found(self, repo):
        """Test finding non-existent URL returns None."""
        found = repo.find_by_url("https://notfound.com")
        
        assert found is None
    
    def test_save_idempotent(self, repo, sample_article):
        """Test that saving same article twice is idempotent."""
        repo.save(sample_article)
        repo.save(sample_article)
        
        assert repo.count() == 1
    
    def test_clear(self, repo, sample_article):
        """Test clearing the repository."""
        repo.save(sample_article)
        assert repo.count() == 1
        
        repo.clear()
        
        assert repo.count() == 0
    
    def test_find_by_ticker_multiple_tickers(self, repo):
        """Test finding articles for different tickers."""
        sbin_article = NewsArticle(
            ticker=Ticker("SBIN"),
            headline="SBI News",
            summary="SBI summary",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.NEUTRAL,
        )
        rel_article = NewsArticle(
            ticker=Ticker("RELI"),  # Ticker max is 5 chars
            headline="Reliance News",
            summary="Reliance summary",
            source="Test Source",
            published_at=datetime.now(UTC),
            sentiment=Sentiment.NEUTRAL,
        )
        
        repo.save(sbin_article)
        repo.save(rel_article)
        
        sbin_articles = repo.find_by_ticker(Ticker("SBIN"))
        rel_articles = repo.find_by_ticker(Ticker("RELI"))
        
        assert len(sbin_articles) == 1
        assert sbin_articles[0].headline == "SBI News"
        
        assert len(rel_articles) == 1
        assert rel_articles[0].headline == "Reliance News"
    
    def test_find_by_ticker_invalid_limit(self, repo):
        """Test that negative limit raises ValueError."""
        with pytest.raises(ValueError, match="limit must be non-negative"):
            repo.find_by_ticker(Ticker("SBIN"), limit=-1)
    
    def test_find_by_ticker_invalid_days(self, repo):
        """Test that negative days raises ValueError."""
        with pytest.raises(ValueError, match="days must be non-negative"):
            repo.find_by_ticker(Ticker("SBIN"), days=-1)
