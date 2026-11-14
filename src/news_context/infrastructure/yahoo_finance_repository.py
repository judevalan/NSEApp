"""On-demand Yahoo Finance news repository for local/live API queries."""

from src.stock_context.domain.ticker import Ticker
from src.news_context.domain.news_article import NewsArticle
from src.news_context.infrastructure.yahoo_finance_news_adapter import YahooFinanceNewsAdapter
from src.news_context.repository import NewsRepository


class YahooFinanceNewsRepository(NewsRepository):
    """Fetch and cache recent Yahoo articles without requiring MongoDB."""

    def __init__(self, adapter: YahooFinanceNewsAdapter | None = None) -> None:
        self._adapter = adapter or YahooFinanceNewsAdapter(fallback_to_bse=True)
        self._cache: dict[str, list[NewsArticle]] = {}

    def find_by_ticker(self, ticker: Ticker, limit: int = 10, days: int = 7) -> list[NewsArticle]:
        if limit < 0 or days < 0:
            raise ValueError("limit and days must be non-negative")
        key = ticker.value.upper()
        if key not in self._cache:
            try:
                self._cache[key] = self._adapter.fetch_news(ticker, limit=limit)
            except Exception:
                self._cache[key] = []
        return self._cache[key][:limit]

    def find(self, ticker: Ticker, limit: int = 10, days: int = 7) -> list[NewsArticle]:
        return self.find_by_ticker(ticker, limit=limit, days=days)

    def get_news(self, ticker: Ticker, limit: int = 10, days: int = 7) -> list[NewsArticle]:
        return self.find_by_ticker(ticker, limit=limit, days=days)

    def save(self, article: NewsArticle) -> None:
        self._cache.setdefault(article.ticker.value.upper(), []).append(article)

    def exists(self, article_id) -> bool:
        return any(article.article_id == article_id for articles in self._cache.values() for article in articles)

    def find_by_url(self, url: str) -> NewsArticle | None:
        return next((article for articles in self._cache.values() for article in articles if article.url == url), None)