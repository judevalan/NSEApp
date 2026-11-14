# NSEApp Domain Model Specification

**Spec ID**: `nseapp-domain-model`  
**Version**: `1.0.0`  
**Status**: ACTIVE  
**Last Updated**: May 10, 2026

---

## Overview

NSEApp is a stock market valuation analysis platform for retail investors. This specification defines the core domain model, bounded contexts, and business rules for Phase 0 (MVP).

**Source of Truth**: `spec.md` (Constitutional document)

---

## 1. Domain Overview

### Problem Statement
Retail investors need a unified platform to query stock tickers and access comprehensive financial metrics (P/E Ratio, Price to Book Ratio, Price to Cash Flow, Debt levels, Earnings Per Share) along with real-time news feeds—enabling data-driven investment decisions across NSE and global stock markets.

### Core Metrics for Valuation
- **P/E Ratio < 15** (undervalued), < 20-25 (second-tier consideration)
- **P/B Ratio < 1** (undervalued), < 1.5 (banking stocks)
- **Price-to-Cash Flow < 10x** (attractive), < 5x (highly undervalued)
- **Debt-free or low-leverage** companies preferred

---

## 2. Bounded Contexts

### Stock Information Context
**Responsibility**: Query stocks by ticker; retrieve company metadata

**Aggregate**: Stock
- Ticker (Value Object)
- Exchange (Enum)
- CompanyName (String)
- Sector (String)
- MarketCap (MoneyAmount)
- LastUpdate (Timestamp)

**Repository**: StockRepository
- find_by_ticker(ticker: str, exchange: str)
- find_all() → List[Stock]
- exists(ticker: str, exchange: str) → bool

**Business Rules**:
- Every Stock must have a valid Ticker and Exchange
- StockId is immutable (Ticker + Exchange combination)
- Stocks must have metrics less than 5 minutes old for queries

### Valuation Analysis Context
**Responsibility**: Compute and analyze financial metrics for valuation scoring

**Aggregate**: FinancialMetrics
- PERatio (Value Object)
- PBRatio (Value Object)
- PriceToCashFlow (Value Object)
- DebtMetric (MoneyAmount)
- EPS (MoneyAmount)
- MetricTimestamp (Timestamp)

**Valuation Score**:
- Strong Buy: All metrics align positively (P/E < 15, P/B < 1, P/CF < 5)
- Buy: Mostly positive metrics
- Hold: Mixed signals
- Sell: Metrics deteriorate or exceed thresholds

### News Context
**Responsibility**: Fetch and curate relevant news articles for stocks

**Aggregate**: NewsArticle
- Title (String)
- Content (String)
- Source (String)
- PublishedAt (Timestamp)
- Sentiment (Enum: positive, negative, neutral)

---

## 3. Data Consistency Strategy

- **Strong Consistency**: Within each aggregate (same-timestamp snapshots)
- **Eventual Consistency**: Across bounded contexts (metrics lag news by 1-5 minutes)
- **Time-Series Storage**: Financial metrics stored in dedicated time-series DB (InfluxDB/TimescaleDB)

---

## 4. Quality Gates

- [ ] All value objects are immutable with validation
- [ ] Unit tests cover all business rules
- [ ] Integration tests verify context APIs
- [ ] BDD scenarios pass for all stories
- [ ] Code follows DDD principles (no domain logic in repositories)
- [ ] Database schema supports Phase 1 microservices extraction

---

## Related Documents

- **Constitution**: [spec.md](../../spec.md)
- **Architecture**: [plan.md](../../plan.md)
- **Work Items**: [tasks.md](../../tasks.md)
- **Test Strategy**: [tests.md](../../tests.md)
