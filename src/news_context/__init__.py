"""News Context module.

This module provides news fetching and retrieval capabilities for stocks.
"""

from .background_job import NewsFetcherJob, create_scheduler
from .domain import NewsArticle, Sentiment
from .repository import NewsRepository
from .service import BatchFetchResult, FetchResult, NewsFetcherService
from .infrastructure import FakeNewsRepository

__all__ = [
    "NewsArticle",
    "Sentiment",
    "NewsRepository",
    "FakeNewsRepository",
    "NewsFetcherService",
    "NewsFetcherJob",
    "create_scheduler",
    "FetchResult",
    "BatchFetchResult",
]