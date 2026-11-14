# BDD Scenarios for Epic-3: News Context

**Feature**: News Context - Stock-Related News Retrieval

**Background**:
Given the NSEApp system is running
And the News Context is configured with a news repository

---

## Story 3.1: News Domain Model + Repository

### Scenario: Find news articles by ticker symbol

**Given** the following news articles exist in the repository:
  | article_id | ticker | headline | source | published_at |
  |------------|--------|----------|--------|---------------|
  | a1b2c3d4... | SBIN | "SBI Reports Record Quarterly Profit" | Yahoo Finance | today |
  | e5f6g7h8... | SBIN | "SBI Announces New Digital Initiative" | Economic Times | 2 days ago |
  | i9j0k1l2... | TCS | "TCS Q4 Earnings Beat Expectations" | MoneyControl | today |

**When** I query for news articles for ticker "SBIN" with limit 10 and days 7

**Then** I should receive 2 news articles
And the articles should be sorted by published_at descending (newest first)
And each article should have a valid article_id, headline, source, and published_at

---

### Scenario: Limit news articles returned

**Given** 15 news articles exist for ticker "RELIANCE" from the last 30 days

**When** I query for news articles for ticker "RELIANCE" with limit 5 and days 30

**Then** I should receive exactly 5 news articles
And the articles should be the 5 most recent ones

---

### Scenario: Filter news by time window

**Given** the following news articles exist:
  | ticker | headline | published_at |
  |--------|----------|---------------|
  | INFY | "Old Article" | 10 days ago |
  | INFY | "Recent Article" | 2 days ago |

**When** I query for news articles for ticker "INFY" with limit 10 and days 7

**Then** I should receive only 1 article
And the article should be "Recent Article"

---

### Scenario: Empty result for ticker with no news

**Given** no news articles exist for ticker "UNKNOWN"

**When** I query for news articles for ticker "UNKNOWN" with limit 10 and days 7

**Then** I should receive an empty list
And no error should be raised

---

### Scenario: Save a new news article

**Given** no article with URL "https://example.com/sbin-expansion" exists

**When** I save a new article:
  ```
  {
    "ticker": "SBIN",
    "headline": "SBI Announces Major Expansion Plan",
    "summary": "State Bank of India will open 500 new branches...",
    "source": "Economic Times",
    "url": "https://example.com/sbin-expansion",
    "published_at": "2026-06-20T10:00:00Z",
    "sentiment": "positive",
    "sentiment_score": 0.75
  }
  ```

**Then** the article should be persisted successfully
And the article should be retrievable by ticker "SBIN"
And the article should be retrievable by URL "https://example.com/sbin-expansion"

---

### Scenario: Deduplicate articles by URL

**Given** an article with URL "https://example.com/duplicate" already exists

**When** I attempt to save a new article with the same URL:
  ```
  {
    "ticker": "SBIN",
    "headline": "Updated Headline",
    "url": "https://example.com/duplicate",
    ...
  }
  ```

**Then** the save should succeed without error
And the existing article should be updated with the new headline
And only one article with that URL should exist in the repository

---

### Scenario: Check if article exists by ID

**Given** an article with ID "a1b2c3d4-e5f6-7890-abcd-ef1234567890" exists

**When** I check if article "a1b2c3d4-e5f6-7890-abcd-ef1234567890" exists

**Then** the result should be true

**When** I check if article "nonexistent-id-123" exists

**Then** the result should be false

---

## Story 3.2: News Sentiment Classification

### Scenario: Classify positive sentiment article

**Given** a news article with positive language about a company

**When** the sentiment analysis is performed

**Then** the article sentiment should be classified as "positive"
And the sentiment_score should be between 0.0 and 1.0

---

### Scenario: Classify negative sentiment article

**Given** a news article with negative language (losses, layoffs, fraud)

**When** the sentiment analysis is performed

**Then** the article sentiment should be classified as "negative"
And the sentiment_score should be between -1.0 and 0.0

---

### Scenario: Classify neutral sentiment article

**Given** a news article with factual reporting (earnings reports, announcements)

**When** the sentiment analysis is performed

**Then** the article sentiment should be classified as "neutral"
And the sentiment_score should be close to 0.0

---

## Story 3.3: News API Integration

### Scenario: Fetch news from Yahoo Finance adapter

**Given** Yahoo Finance has recent news for ticker "TCS"

**When** the YahooFinanceNewsAdapter fetches news for "TCS"

**Then** the adapter should return a list of NewsArticle objects
And each article should have valid ticker, headline, source, and published_at
And the adapter should handle rate limiting gracefully (429 errors)

---

### Scenario: Handle Yahoo Finance API errors gracefully

**Given** Yahoo Finance API is returning 429 Too Many Requests

**When** the YahooFinanceNewsAdapter attempts to fetch news

**Then** the adapter should retry with exponential backoff
And after max retries, it should return an empty list (not raise exception)
And the system should continue operating normally

---

### Scenario: Handle Yahoo Finance API unavailability

**Given** Yahoo Finance API is completely unavailable (timeout, DNS failure)

**When** the YahooFinanceNewsAdapter attempts to fetch news

**Then** the adapter should return an empty list
And the error should be logged for monitoring
And the system should continue operating normally

---

## Story 3.4: News Context Integration with Stock Query

### Scenario: Include news in stock query response

**Given** the following news exists for ticker "SBIN":
  | headline | source | sentiment |
  |----------|--------|-----------|
  | "SBI Profit Up 25%" | Yahoo Finance | positive |

**When** I query GET /api/stocks/SBIN?include=news

**Then** the response should include a "news" array
And the news array should contain the SBIN article
And each news item should have: headline, source, published_at, sentiment

---

### Scenario: Stock query works when no news available

**Given** no news exists for ticker "RARE_STOCK"

**When** I query GET /api/stocks/RARE_STOCK?include=news

**Then** the response should include an empty "news" array
And the stock and metrics data should still be returned
And no error should be raised

---

### Scenario: News freshness indicator

**Given** news articles exist for ticker "INFY"

**When** I query GET /api/stocks/INFY?include=news

**Then** each news article should include a published_at timestamp
And the articles should be sorted by published_at descending

---

## Story 3.5: News Context Background Fetching (Phase 2)

### Scenario: Background job fetches news periodically

**Given** the news background job is running
And it is configured to fetch news every 60 minutes

**When** 60 minutes have elapsed

**Then** the job should fetch latest news for all tracked tickers
And new articles should be saved to the repository
And duplicate articles (same URL) should be updated, not duplicated

---

### Scenario: News TTL cleanup

**Given** articles exist in the repository with fetched_at older than 30 days

**When** the MongoDB TTL index runs

**Then** the old articles should be automatically deleted
And recent articles should remain in the repository

---

## Edge Cases

### Scenario: Handle malformed article data

**Given** an external source returns an article with missing required fields

**When** the NewsRepository attempts to save the article

**Then** a validation error should be raised
And the article should not be persisted
And the error should be logged for investigation

---

### Scenario: Handle future publication dates

**Given** an external source returns an article with published_at in the future

**When** the NewsRepository attempts to save the article

**Then** a validation error should be raised
And the article should not be persisted
And the error should indicate the published_at is invalid

---

### Scenario: Handle very long headlines

**Given** an external source returns an article with a 1000-character headline

**When** the NewsRepository attempts to save the article

**Then** a validation error should be raised
And the article should not be persisted
And the error should indicate the headline exceeds 500 characters

---

### Scenario: Concurrent article saves

**Given** two background jobs attempt to save the same article simultaneously

**When** both jobs call save() at the same time

**Then** only one article should be persisted
And no duplicate articles should exist
And no error should be raised (handled gracefully)