# News Context Specification

**Spec ID**: `news-context`  
**Version**: `1.0.0`  
**Status**: IMPLEMENTED  
**Last Updated**: November 14, 2026  

---

## Purpose

The News Context provides a unified news feed that enables investors to stay informed about company-specific news alongside financial metrics. It fetches, stores, and retrieves news articles related to stocks with sentiment indicators and source attribution.

## Requirements

### Requirement: NewsRepository interface provides find_by_ticker method

The `NewsRepository` interface MUST provide a `find_by_ticker` method that accepts a ticker symbol and returns a list of news articles. The method MUST support filtering by number of articles and time range.

#### Scenario: Find news articles by ticker

- **WHEN** `find_by_ticker("SBIN", limit=5, days=7)` is called
- **THEN** a list of up to 5 news articles from the last 7 days is returned
- **THEN** each article relates to the SBIN ticker

### Requirement: NewsArticle aggregate contains required fields

The `NewsArticle` aggregate MUST contain the following fields: article_id (UUID), ticker (Ticker), headline (String), summary (String), source (String), and published_at (datetime).

#### Scenario: NewsArticle has all required fields

- **WHEN** a NewsArticle is created
- **THEN** it has article_id, ticker, headline, summary, source, and published_at fields
- **THEN** all fields are populated with valid data

---

## Overview

The News Context is responsible for fetching, storing, and retrieving news articles related to stocks. It provides a unified news feed that enables investors to stay informed about company-specific news alongside financial metrics.

**Epic**: Epic-3: News Context + Unified API  
**Story**: Story 3.1: News Domain Model + Repository  

---

## 1. Domain Overview

### Problem Statement
Investors need to see relevant news articles for stocks they're analyzing, with sentiment indicators and source attribution. News should be queryable by ticker with time-based filtering.

### Bounded Context
**Responsibility**: Fetch and curate relevant news articles for stocks

**Key Operations**:
- Fetch news from external sources (Yahoo Finance)
- Store news articles with metadata
- Query news by ticker with time and limit filters
- Calculate sentiment scores for articles

---

## 2. Aggregate: NewsArticle

### Identity
- **ArticleId** (UUID): Unique identifier for the article
- **Ticker** (Value Object): Stock ticker the article relates to
- **Source** (String): News source (e.g., "Yahoo Finance", "Economic Times")

### Attributes

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `article_id` | UUID | Yes | Unique identifier |
| `ticker` | Ticker | Yes | Related stock ticker |
| `headline` | String | Yes | Article headline (max 500 chars) |
| `summary` | String | Yes | Article summary/description (max 2000 chars) |
| `source` | String | Yes | News source name |
| `url` | String | No | Link to full article |
| `published_at` | datetime | Yes | When article was published |
| `fetched_at` | datetime | Yes | When article was fetched (default: now) |
| `sentiment` | Sentiment | Yes | Sentiment classification (positive/negative/neutral) |
| `sentiment_score` | float | No | Sentiment score (-1.0 to 1.0) |

### Value Objects

#### Sentiment (Enum)
```python
class Sentiment(Enum):
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"
```

### Business Rules
1. Every NewsArticle must have a valid Ticker and headline
2. `published_at` cannot be in the future
3. `fetched_at` defaults to current UTC time
4. `sentiment_score` must be between -1.0 and 1.0 (if provided)
5. Articles are immutable once created (append-only log)

### Example
```python
from src.news_context.domain import NewsArticle, Ticker, Sentiment
from datetime import UTC, datetime

article = NewsArticle(
    ticker=Ticker("SBIN"),
    headline="SBI Reports Record Quarterly Profit",
    summary="State Bank of India reported a 25% increase in Q4 profits...",
    source="Yahoo Finance",
    url="https://finance.yahoo.com/news/sbi-record-profit",
    published_at=datetime(2026, 5, 30, 10, 30, tzinfo=UTC),
    sentiment=Sentiment.POSITIVE,
    sentiment_score=0.75,
)
```

---

## 3. Repository Interface: NewsRepository

### Interface Definition
```python
from abc import ABC, abstractmethod
from typing import List, Optional
from datetime import datetime, timedelta

class NewsRepository(ABC):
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
        """
        pass
    
    @abstractmethod
    def save(self, article: NewsArticle) -> None:
        """Persist a news article.
        
        Args:
            article: NewsArticle to persist
            
        Raises:
            ValueError: If article is invalid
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
```

### Business Rules
1. `find_by_ticker` returns articles within the specified time window
2. Results are sorted by `published_at` descending (newest first)
3. `limit` constrains the maximum number of results
4. Repository implementations handle deduplication by article URL

---

## 4. Infrastructure

### MongoDB Collection: `news_articles`

**Database**: `nseapp`  
**Collection**: `news_articles`

**Indexes**:
```javascript
// Compound index for ticker + time range queries
{ "ticker.value": 1, "published_at": -1 }

// Unique index to prevent duplicate articles
{ "url": 1 } // unique: true

// TTL index for automatic cleanup (30 days)
{ "fetched_at": 1 } // expireAfterSeconds: 2592000
```

**Document Schema**:
```json
{
  "_id": "ObjectId",
  "article_id": "UUID string",
  "ticker": {
    "value": "SBIN",
    "exchange": "NSE"
  },
  "headline": "Article headline",
  "summary": "Article summary...",
  "source": "Yahoo Finance",
  "url": "https://...",
  "published_at": "ISODate",
  "fetched_at": "ISODate",
  "sentiment": "positive",
  "sentiment_score": 0.75
}
```

### In-Memory Fake Repository
For unit testing without MongoDB dependency.

---

## 5. Quality Gates

- [x] NewsArticle aggregate with all business rules validated
- [x] NewsRepository interface with find_by_ticker, save, exists methods
- [x] MongoDB implementation with proper indexes
- [x] In-memory fake repository for tests
- [x] Unit tests for NewsArticle validation (`tests/unit/news_context/domain/`)
- [x] Unit tests for NewsRepository interface (`tests/unit/news_context/infrastructure/`)
- [x] Unit tests for the fetching service and background job

---

## 6. Dependencies

- **Stock Context**: Uses `Ticker` value object from Stock Context
- **Valuation Context**: Independent (no dependencies)

---

## 7. Implementation Status

### Completed (v1.0.0)
- ✅ NewsArticle aggregate (`src/news_context/domain/news_article.py`)
- ✅ Sentiment enum (`src/news_context/domain/sentiment.py`)
- ✅ NewsRepository interface (`src/news_context/repository.py`)
- ✅ FakeNewsRepository for testing (`src/news_context/infrastructure/fake_repository.py`)
- ✅ MongoNewsRepository for production (`src/news_context/infrastructure/mongo_repository.py`)
- ✅ Yahoo Finance news adapter and repository
- ✅ NewsService and background fetch job
- ✅ DI wiring in dependencies.py and the unified stock query

### Pending
- ⏳ Standalone news endpoint (tracked in `harden-live-data-pipeline`)
- ⏳ Automated BDD pilot for the scenarios in `bdd-scenarios.md`

### Lineage
The original change record was not archived in 2026. A reconstructed record
exists at `openspec/changes/archive/2026-06-01-implement-news-context/` and is
explicitly marked as reconstructed. The behavioural contract above is
authoritative.

### BDD Scenarios
See [bdd-scenarios.md](./bdd-scenarios.md) for complete Gherkin scenarios covering:
- NewsArticle CRUD operations
- Sentiment classification
- Yahoo Finance adapter integration
- Stock query integration
- Edge cases and error handling

---

## 8. OpenSpec Metadata

```yaml
spec_id: news-context
version: 1.0.0
status: IMPLEMENTED
epic: epic-3-news-context
story: story-3-1-news-domain-model
changes:
  - id: implement-news-context
    status: completed
    created: 2026-05-31
    completed: 2026-06-01
```