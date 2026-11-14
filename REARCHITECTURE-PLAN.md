# NSEApp ReArchitecture Plan

**Date**: June 20, 2026  
**Status**: PLANNED  
**Reason**: UI dissatisfaction and broken real-time data extraction

---

## 1. Problem Analysis

### 1.1 Current State

```
┌─────────────────────────────────────────────────────────────┐
│                     Current Architecture                      │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐                                           │
│  │   Swagger   │  ← Only API docs, no user-facing UI       │
│  │     UI      │                                           │
│  └──────┬──────┘                                           │
│         │                                                   │
│  ┌──────▼──────┐                                           │
│  │  FastAPI    │                                           │
│  │   Routes    │                                           │
│  └──────┬──────┘                                           │
│         │                                                   │
│  ┌──────▼──────┐                                           │
│  │ StockQuery  │                                           │
│  │  Service    │                                           │
│  └──────┬──────┘                                           │
│         │                                                   │
│  ┌──────▼──────┐     ┌──────────────┐                      │
│  │   Yahoo     │────▶│ Yahoo Finance│                      │
│  │  Adapter    │     │    API       │                      │
│  └──────┬──────┘     └──────────────┘                      │
│         │                                                   │
│  ⚠️ CRITICAL: Adapter requires fields many NSE stocks       │
│     don't have → silent failures → empty metrics returned   │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 Identified Issues

| Issue | Impact | Root Cause |
|-------|--------|------------|
| **No Frontend UI** | Users can't interact without Swagger | Never implemented |
| **Silent Metrics Failures** | Empty P/E, P/B, etc. for valid stocks | Yahoo Finance missing fields for many NSE tickers |
| **No Error Visibility** | Users don't know data is missing | Exceptions caught, None returned |
| **No Caching** | Slow repeated queries | Each request hits Yahoo Finance |
| **No Data Fallback** | Invalid tickers show no helpful info | Limited validation |

---

## 2. Proposed Architecture

### 2.1 High-Level Design

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Proposed Architecture                                │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      React Frontend (SPA)                           │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │    │
│  │  │  Dashboard  │  │ Stock Search│  │  Valuation  │  │   Watchlist │ │    │
│  │  │   View     │  │    View     │  │    View     │  │    View     │ │    │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                    │                                        │
│                                    │ REST API                                │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      FastAPI Backend                                 │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │    │
│  │  │   Routes   │  │  Services  │  │ Repositories│  │   Adapters  │ │    │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘ │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                    │                                        │
│         ┌──────────────────────────┼──────────────────────────┐            │
│         │                          │                          │            │
│         ▼                          ▼                          ▼            │
│  ┌─────────────┐          ┌─────────────┐          ┌─────────────┐          │
│  │   Redis     │          │   MongoDB   │          │ Yahoo Finance│          │
│  │   Cache     │          │   Storage   │          │    API      │          │
│  └─────────────┘          └─────────────┘          └─────────────┘          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Component Details

#### Frontend (React SPA)
- **Framework**: React 18 with TypeScript
- **State Management**: Zustand (lightweight) or React Query (server state)
- **UI Library**: Tailwind CSS + Headless UI or shadcn/ui
- **Routing**: React Router v6
- **Charts**: Recharts for financial visualizations

#### Backend Enhancements
- **Caching Layer**: Redis with TTL for Yahoo Finance responses
- **Fallback Strategy**: Multiple data sources (Yahoo → Alternative APIs)
- **Error Handling**: Structured error responses with user-friendly messages
- **Rate Limiting**: Protect Yahoo Finance API from abuse

---

## 3. Real-Time Data Fix Strategy

### 3.1 Current Problem

```python
# yahoo_finance_adapter.py - CRITICAL ISSUE
required_fields = {
    "trailingPE": "P/E ratio",
    "priceToBook": "P/B ratio", 
    "trailingEps": "EPS",
}
for field, label in required_fields.items():
    if info.get(field) is None:
        raise MetricsFetchError(...)  # ← FAILS for many NSE stocks!
```

### 3.2 Proposed Solution

```python
# New approach: Graceful degradation with multiple strategies
class MultiSourceMetricsAdapter:
    """
    Fetches metrics from multiple sources with fallback:
    1. Yahoo Finance (primary)
    2. Alternative free APIs (secondary)
    3. Cached historical data (tertiary)
    """
    
    def fetch_metrics(self, ticker: str) -> Optional[FinancialMetrics]:
        # Try Yahoo Finance first
        try:
            return self._fetch_from_yahoo(ticker)
        except MetricsFetchError:
            pass
        
        # Try alternative source
        try:
            return self._fetch_from_alternative(ticker)
        except:
            pass
        
        # Return partial data with confidence score
        return self._build_partial_metrics(ticker)
```

### 3.3 Data Source Priority

| Priority | Source | Coverage | Latency | Reliability |
|----------|--------|----------|---------|-------------|
| 1 | Yahoo Finance | ~70% NSE | Fast | Medium |
| 2 | Alpha Vantage | ~80% global | Medium | High |
| 3 | Twelve Data | ~90% global | Medium | High |
| 4 | Cached Data | 100% | Instant | 100% (stale) |

---

## 4. UI/UX Design

### 4.1 Page Structure

```
┌────────────────────────────────────────────────────────────┐
│  NSEApp                              [Search...] [Watchlist]│
├────────────────────────────────────────────────────────────┤
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │                    Dashboard                          │ │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐          │ │
│  │  │ Undervalued│ │ Fair Value │ │ Overvalued │          │ │
│  │  │   Stocks   │ │   Stocks   │ │   Stocks   │          │ │
│  │  └────────────┘ └────────────┘ └────────────┘          │ │
│  │                                                       │ │
│  │  ┌─────────────────────────────────────────────────┐  │ │
│  │  │              Market Overview Chart             │  │ │
│  │  └─────────────────────────────────────────────────┘  │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │                  Stock Detail                         │ │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐          │ │
│  │  │ P/E Ratio │ │ P/B Ratio  │ │ P/CF Ratio │          │ │
│  │  │   12.5    │ │    0.8     │ │    6.2     │          │ │
│  │  │  ✅ Good   │ │  ✅ Good   │ │  ✅ Good   │          │ │
│  │  └────────────┘ └────────────┘ └────────────┘          │ │
│  │                                                       │ │
│  │  ┌─────────────────────────────────────────────────┐  │ │
│  │  │           Valuation Score: UNDERVALUED          │  │ │
│  │  │           Confidence: 85%                       │  │ │
│  │  └─────────────────────────────────────────────────┘  │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

### 4.2 Key UI Components

| Component | Purpose | Features |
|-----------|---------|----------|
| **StockCard** | Display stock summary | Ticker, name, key metrics, valuation badge |
| **MetricGauge** | Visual metric display | Value, threshold indicator, color coding |
| **ValuationBadge** | Investment signal | UNDERVALUED/FAIRLY_VALUED/OVERVALUED |
| **SearchBar** | Ticker discovery | Autocomplete, popular suggestions |
| **WatchlistPanel** | User watchlist | Add/remove stocks, quick metrics |
| **DataStatusIndicator** | Data freshness | Real-time/Live/Cached/Stale indicators |

---

## 5. Implementation Phases

### Phase 1: Backend Fixes (Critical)
- [ ] Fix Yahoo Finance adapter with graceful degradation
- [ ] Add Redis caching layer
- [ ] Implement multi-source fallback
- [ ] Add structured error responses
- [ ] Add data freshness indicators

### Phase 2: Frontend MVP
- [ ] Set up React project with TypeScript
- [ ] Implement Dashboard page
- [ ] Implement Stock Search
- [ ] Implement Stock Detail view
- [ ] Add basic styling with Tailwind

### Phase 3: Enhanced Features
- [ ] Watchlist functionality
- [ ] Charts and visualizations
- [ ] Real-time updates (WebSocket)
- [ ] User authentication

---

## 6. Technical Decisions

### 6.1 Frontend Stack

| Choice | Decision | Rationale |
|--------|----------|-----------|
| Framework | React 18 | Mature, large ecosystem |
| Language | TypeScript | Type safety, better DX |
| Styling | Tailwind CSS | Rapid development |
| State | React Query | Server state, caching built-in |
| Routing | React Router v6 | Standard choice |
| Charts | Recharts | React-native, lightweight |

### 6.2 Backend Enhancements

| Enhancement | Implementation | Benefit |
|-------------|----------------|---------|
| Caching | Redis + TTL | Reduce API calls, faster responses |
| Fallback | Multi-source adapter | Higher availability |
| Rate Limiting | In-memory or Redis | Protect external APIs |
| Error Handling | Structured responses | Better UX |

---

## 7. Migration Strategy

### 7.1 Backend First
1. Deploy fixed backend with graceful degradation
2. Verify real-time data works for common tickers
3. Add caching layer
4. Test with various NSE stocks

### 7.2 Frontend Second
1. Create new React project
2. Implement core components
3. Connect to existing API
4. Deploy alongside backend

### 7.3 Zero-Downtime
- Keep existing `/docs` endpoint working
- New frontend calls same API endpoints
- Gradual traffic shift to new UI

---

## 8. Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Data availability | >95% of queried stocks have metrics | API response analysis |
| Response time | <500ms for cached, <2s for live | APM monitoring |
| UI load time | <3s initial load | Lighthouse |
| Error rate | <1% failed requests | Error tracking |

---

## 9. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Yahoo Finance rate limits | Data unavailable | Multiple sources, aggressive caching |
| Frontend complexity | Delayed delivery | Start with MVP, iterate |
| API changes | Breaking frontend | Versioned API, backward compatibility |
| NSE data gaps | Incomplete metrics | Clear data quality indicators |