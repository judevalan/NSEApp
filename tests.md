# NSEApp Testing Strategy (tests.md)
## TDD, ATDD, BDD Approach & Test Scenarios

**Constitution Version**: `tests-v0.1.0`  
**Last Updated**: May 3, 2026  
**Scope**: Phase 0 (MVP) – Test strategy, pyramid, BDD scenarios

---

## 1. Testing Philosophy

NSEApp follows **Specification-Driven Testing** where:
- **Unit Tests (TDD)** verify domain logic matches business rules in `spec.md`
- **Integration Tests (ATDD)** verify bounded contexts interact per `plan.md` architecture
- **BDD Scenarios** express acceptance criteria from `tasks.md` in domain language
- All tests serve as **living documentation** of system behavior

**Test Pyramid (Recommended Distribution)**:
```
        E2E (10%)
      ╱─────────╲
    ╱   ATDD    ╲  (20%)
  ╱─────────────╲
╱    TDD Unit    ╲ (70%)
────────────────────
```

---

## 2. Unit Testing (TDD) Strategy

### 2.1 Value Object Tests

**Goal**: Validate immutability, validation logic, and business semantics.

#### Test File: `tests/unit/contexts/valuation_analysis/test_pe_ratio.py`

```python
import pytest
from app.contexts.valuation_analysis.value_objects import PERatio

class TestPERatioValueObject:
    """PERatio is immutable, domain-specific numeric type."""
    
    def test_creates_valid_pe_ratio(self):
        """Valid P/E ratio is created and accessible."""
        pe = PERatio(12.5)
        assert pe.value == 12.5
    
    def test_rejects_negative_pe_ratio(self):
        """P/E ratio must be positive (earnings-based metric)."""
        with pytest.raises(ValueError, match="P/E ratio must be positive"):
            PERatio(-5.0)
    
    def test_rejects_zero_pe_ratio(self):
        """P/E ratio of zero is invalid (no earnings)."""
        with pytest.raises(ValueError, match="P/E ratio must be positive"):
            PERatio(0.0)
    
    def test_rejects_extreme_outliers(self):
        """Rejects unrealistic P/E ratios (> 500)."""
        with pytest.raises(ValueError, match="P/E ratio outlier"):
            PERatio(5000.0)
    
    def test_immutability(self):
        """P/E ratio cannot be modified after creation."""
        pe = PERatio(15.0)
        with pytest.raises(AttributeError):
            pe.value = 20.0
    
    def test_equality_by_value(self):
        """Two P/E ratios with same value are equal."""
        pe1 = PERatio(15.0)
        pe2 = PERatio(15.0)
        assert pe1 == pe2
    
    def test_string_representation(self):
        """String representation includes value and unit."""
        pe = PERatio(15.0)
        assert str(pe) == "PERatio: 15.0"
    
    def test_is_undervalued_threshold(self):
        """Helper method: P/E < 15 is undervalued."""
        undervalued = PERatio(12.0)
        fairly_valued = PERatio(18.0)
        assert undervalued.is_undervalued(threshold=15.0) == True
        assert fairly_valued.is_undervalued(threshold=15.0) == False

# Similar tests for PBRatio, PriceToCashFlow, MoneyAmount
```

#### Test File: `tests/unit/contexts/stock_info/test_ticker.py`

```python
import pytest
from app.contexts.stock_info.value_objects import Ticker

class TestTickerValueObject:
    """Ticker is immutable, validated stock symbol."""
    
    def test_creates_valid_ticker(self):
        ticker = Ticker("SBIN")
        assert ticker.symbol == "SBIN"
    
    def test_rejects_lowercase_ticker(self):
        """Tickers must be uppercase."""
        with pytest.raises(ValueError, match="uppercase"):
            Ticker("sbin")
    
    def test_rejects_special_characters(self):
        """Tickers must be alphanumeric only."""
        with pytest.raises(ValueError, match="alphanumeric"):
            Ticker("SBI-N")
    
    def test_rejects_ticker_too_long(self):
        """Tickers max 5 characters."""
        with pytest.raises(ValueError, match="length"):
            Ticker("SBIBANK")
    
    def test_equality(self):
        t1 = Ticker("SBIN")
        t2 = Ticker("SBIN")
        assert t1 == t2

# Similar tests for Exchange enum
```

---

### 2.2 Aggregate Tests

#### Test File: `tests/unit/contexts/stock_info/test_stock_aggregate.py`

```python
import pytest
from app.contexts.stock_info.aggregates import Stock, StockId
from app.contexts.stock_info.value_objects import Ticker, Exchange

class TestStockAggregate:
    """Stock aggregate enforces domain invariants."""
    
    def test_creates_stock_with_valid_data(self):
        ticker = Ticker("SBIN")
        stock = Stock(
            ticker=ticker,
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap_inr=4500000000000
        )
        assert stock.ticker == ticker
        assert stock.exchange == Exchange.NSE
        assert stock.company_name == "State Bank of India"
    
    def test_stock_id_combines_ticker_exchange(self):
        """StockId is unique per (ticker, exchange) pair."""
        ticker = Ticker("SBIN")
        stock_id = StockId(ticker=ticker, exchange=Exchange.NSE)
        assert stock_id.value == "SBIN:NSE"
    
    def test_stock_id_immutability(self):
        """StockId cannot change once created."""
        stock_id = StockId(ticker=Ticker("SBIN"), exchange=Exchange.NSE)
        with pytest.raises(AttributeError):
            stock_id.ticker = Ticker("TCS")
    
    def test_market_cap_non_negative(self):
        """Market cap must be non-negative."""
        with pytest.raises(ValueError, match="market cap"):
            Stock(
                ticker=Ticker("SBIN"),
                exchange=Exchange.NSE,
                company_name="SBI",
                sector="Finance",
                market_cap_inr=-1000  # Invalid
            )
```

---

### 2.3 Domain Logic Tests

#### Test File: `tests/unit/contexts/valuation_analysis/test_valuation_strategy.py`

```python
import pytest
from datetime import datetime
from app.contexts.valuation_analysis.strategies import NormalValuationStrategy
from app.contexts.valuation_analysis.value_objects import (
    PERatio, PBRatio, PriceToCashFlow, MoneyAmount, FinancialMetrics
)
from app.contexts.valuation_analysis.aggregates import ValuationAssessment, ValuationScore

class TestNormalValuationStrategy:
    """Strategy computes valuation based on metric thresholds."""
    
    def test_undervalued_all_metrics_align(self):
        """Stock is UNDERVALUED when P/E < 15 AND P/B < 1 AND P/CF < 10 AND debt low."""
        metrics = FinancialMetrics(
            pe_ratio=PERatio(12.0),
            pb_ratio=PBRatio(0.8),
            price_cf=PriceToCashFlow(6.0),
            eps=MoneyAmount(50.0),
            debt=MoneyAmount(100_000_000),  # Low debt
            timestamp=datetime.now()
        )
        
        strategy = NormalValuationStrategy()
        assessment = strategy.assess(metrics)
        
        assert assessment.score == ValuationScore.UNDERVALUED
        assert assessment.confidence >= 90
        assert "P/E 12" in assessment.reason
    
    def test_fairly_valued_mixed_metrics(self):
        """Stock is FAIRLY_VALUED when metrics are mixed (some green, some yellow)."""
        metrics = FinancialMetrics(
            pe_ratio=PERatio(15.0),     # At threshold
            pb_ratio=PBRatio(1.2),       # Above threshold
            price_cf=PriceToCashFlow(8.0),  # Good
            eps=MoneyAmount(40.0),
            debt=MoneyAmount(5_000_000_000),  # Moderate
            timestamp=datetime.now()
        )
        
        strategy = NormalValuationStrategy()
        assessment = strategy.assess(metrics)
        
        assert assessment.score == ValuationScore.FAIRLY_VALUED
        assert 50 <= assessment.confidence < 90
    
    def test_overvalued_metrics_fail(self):
        """Stock is OVERVALUED when multiple metrics exceed thresholds."""
        metrics = FinancialMetrics(
            pe_ratio=PERatio(25.0),      # High
            pb_ratio=PBRatio(2.5),        # High
            price_cf=PriceToCashFlow(15.0),  # High
            eps=MoneyAmount(30.0),
            debt=MoneyAmount(20_000_000_000),  # High debt
            timestamp=datetime.now()
        )
        
        strategy = NormalValuationStrategy()
        assessment = strategy.assess(metrics)
        
        assert assessment.score == ValuationScore.OVERVALUED
        assert assessment.confidence >= 80
    
    def test_scoring_reason_is_human_readable(self):
        """Scoring reason explains which metrics drove assessment."""
        metrics = FinancialMetrics(
            pe_ratio=PERatio(12.0),
            pb_ratio=PBRatio(0.8),
            price_cf=PriceToCashFlow(6.0),
            eps=MoneyAmount(50.0),
            debt=MoneyAmount(100_000_000),
            timestamp=datetime.now()
        )
        
        strategy = NormalValuationStrategy()
        assessment = strategy.assess(metrics)
        
        # Reason should include metric values and thresholds
        assert "P/E 12" in assessment.reason
        assert "P/B 0.8" in assessment.reason
        assert "P/CF 6" in assessment.reason
```

---

## 3. Integration Testing (ATDD) Strategy

### 3.1 Repository Integration Tests

#### Test File: `tests/integration/contexts/stock_info/test_stock_repository.py`

```python
import pytest
from pymongo import MongoClient
from app.contexts.stock_info.repositories import MongoStockRepository
from app.contexts.stock_info.aggregates import Stock
from app.contexts.stock_info.value_objects import Ticker, Exchange

@pytest.fixture
def mongodb():
    """Test MongoDB instance (Docker)."""
    client = MongoClient("mongodb://localhost:27017")
    db = client.nseapp_test
    yield db
    # Cleanup
    client.drop_database("nseapp_test")

class TestMongoStockRepository:
    """Stock repository works with MongoDB."""
    
    def test_save_and_retrieve_stock(self, mongodb):
        repo = MongoStockRepository(mongodb)
        
        stock = Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap_inr=4500000000000
        )
        
        repo.save(stock)
        retrieved = repo.find_by_ticker(Ticker("SBIN"))
        
        assert retrieved is not None
        assert retrieved.ticker == stock.ticker
        assert retrieved.company_name == stock.company_name
    
    def test_find_nonexistent_stock_returns_none(self, mongodb):
        repo = MongoStockRepository(mongodb)
        result = repo.find_by_ticker(Ticker("XXXX"))
        assert result is None
    
    def test_find_all_returns_all_stocks(self, mongodb):
        repo = MongoStockRepository(mongodb)
        
        stocks = [
            Stock(Ticker("SBIN"), Exchange.NSE, "SBI", "Finance", 1000000000000),
            Stock(Ticker("TCS"), Exchange.NSE, "TCS", "Technology", 2000000000000),
            Stock(Ticker("INFY"), Exchange.NSE, "Infosys", "Technology", 1500000000000),
        ]
        
        for stock in stocks:
            repo.save(stock)
        
        all_stocks = repo.find_all()
        assert len(all_stocks) == 3
```

---

### 3.2 Metrics Repository + Yahoo Finance Adapter Tests

#### Test File: `tests/integration/contexts/valuation_analysis/test_metrics_repository.py`

```python
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch
from app.contexts.valuation_analysis.repositories import MetricsRepository
from app.contexts.valuation_analysis.adapters import YahooFinanceAdapter
from app.contexts.valuation_analysis.value_objects import (
    PERatio, PBRatio, PriceToCashFlow, MoneyAmount, FinancialMetrics
)
from app.contexts.stock_info.value_objects import Ticker

@pytest.fixture
def metrics_repo():
    """Metrics repository with mocked external dependencies."""
    adapter = Mock(spec=YahooFinanceAdapter)
    repo = MetricsRepository(adapter=adapter)
    return repo, adapter

def test_fetch_latest_metrics(metrics_repo):
    """Repository fetches latest metrics from adapter."""
    repo, adapter = metrics_repo
    
    mock_metrics = FinancialMetrics(
        pe_ratio=PERatio(12.0),
        pb_ratio=PBRatio(0.8),
        price_cf=PriceToCashFlow(6.0),
        eps=MoneyAmount(50.0),
        debt=MoneyAmount(100_000_000),
        timestamp=datetime.now()
    )
    
    adapter.fetch_metrics.return_value = mock_metrics
    
    result = repo.get_latest(Ticker("SBIN"))
    
    assert result == mock_metrics
    adapter.fetch_metrics.assert_called_once_with(Ticker("SBIN"))

def test_adapter_retries_on_transient_failure():
    """Adapter retries on transient API failures."""
    adapter = YahooFinanceAdapter(api_key="test")
    
    with patch.object(adapter, '_fetch_from_api') as mock_fetch:
        # First call fails, second succeeds
        mock_fetch.side_effect = [
            ConnectionError("Temporary failure"),
            {"pe": 12.0, "pb": 0.8, ...}
        ]
        
        # Should succeed with retry
        result = adapter.fetch_metrics(Ticker("SBIN"))
        assert result is not None
        assert mock_fetch.call_count == 2
```

---

### 3.3 Application Service Integration Tests

#### Test File: `tests/integration/test_stock_query_service.py`

```python
import pytest
from unittest.mock import Mock
from datetime import datetime
from app.app_services import StockQueryService
from app.contexts.stock_info.aggregates import Stock
from app.contexts.stock_info.value_objects import Ticker, Exchange
from app.contexts.valuation_analysis.value_objects import FinancialMetrics, PERatio, PBRatio
from app.contexts.valuation_analysis.aggregates import ValuationAssessment, ValuationScore

@pytest.fixture
def stock_query_service():
    """Service with mocked bounded contexts."""
    stock_repo = Mock()
    metrics_repo = Mock()
    news_repo = Mock()
    valuation_service = Mock()
    
    service = StockQueryService(
        stock_repo=stock_repo,
        metrics_repo=metrics_repo,
        news_repo=news_repo,
        valuation_service=valuation_service
    )
    return service, {
        'stock_repo': stock_repo,
        'metrics_repo': metrics_repo,
        'news_repo': news_repo,
        'valuation_service': valuation_service
    }

def test_get_stock_returns_complete_response(stock_query_service):
    """StockQueryService returns unified response with all contexts."""
    service, mocks = stock_query_service
    
    # Set up mock returns
    stock = Stock(Ticker("SBIN"), Exchange.NSE, "SBI", "Finance", 4500000000000)
    metrics = FinancialMetrics(
        pe_ratio=PERatio(12.0),
        pb_ratio=PBRatio(0.8),
        price_cf=PriceToCashFlow(6.0),
        eps=MoneyAmount(50.0),
        debt=MoneyAmount(100_000_000),
        timestamp=datetime.now()
    )
    valuation = ValuationAssessment(
        score=ValuationScore.UNDERVALUED,
        reason="P/E 12 (< 15) + P/B 0.8 (< 1) + P/CF 6 (< 10) = UNDERVALUED",
        confidence=95
    )
    news = [
        {"headline": "SBI Q4 Earnings Beat", "source": "ET", "published_at": datetime.now()},
        {"headline": "SBI Dividend Announcement", "source": "BS", "published_at": datetime.now()}
    ]
    
    mocks['stock_repo'].find_by_ticker.return_value = stock
    mocks['metrics_repo'].get_latest.return_value = metrics
    mocks['valuation_service'].assess.return_value = valuation
    mocks['news_repo'].find_by_ticker.return_value = news
    
    # Call service
    response = service.get_stock(Ticker("SBIN"))
    
    # Verify response
    assert response['stock']['ticker'] == "SBIN"
    assert response['metrics']['pe_ratio'] == 12.0
    assert response['valuation']['score'] == "UNDERVALUED"
    assert len(response['news']) == 2
    assert 'data_freshness' in response
```

---

## 4. BDD Scenarios (Acceptance Tests)

BDD scenarios express acceptance criteria using domain language (Given-When-Then).

### 4.1 Feature: Stock Query & Valuation

#### File: `tests/bdd/features/stock_query_valuation.feature`

```gherkin
Feature: Retail investor queries stock and gets valuation recommendation
  As a retail investor
  I want to query a stock ticker and see valuation assessment
  So that I can decide whether the stock is undervalued or overvalued

  Background:
    Given the stock database is seeded with NSE stocks
    And SBIN stock has current metrics:
      | metric      | value  | threshold |
      | P/E ratio   | 12.0   | < 15      |
      | P/B ratio   | 0.8    | < 1       |
      | P/CF ratio  | 6.0    | < 10      |
      | Debt        | low    | < 5B      |
      | EPS         | ₹50    | n/a       |
    And recent news exists for SBIN:
      | headline                    | source        | age_hours |
      | SBI Q4 Earnings Beat        | Economic Times | 2         |
      | SBI Dividend Announcement   | Business Std  | 6         |

  Scenario: Query undervalued stock - all metrics align
    Given a retail investor interested in SBIN
    When they query GET /api/stocks/SBIN
    Then the response includes:
      | field                   | value           |
      | stock.ticker            | SBIN            |
      | stock.company_name      | State Bank      |
      | valuation.score         | UNDERVALUED     |
      | valuation.confidence    | >= 90           |
      | metrics.pe_ratio        | 12.0            |
      | metrics.timestamp       | < 5 min old     |
    And response includes reasoning:
      "P/E 12 (< 15) + P/B 0.8 (< 1) + P/CF 6 (< 10) = UNDERVALUED"
    And recent news is included in response
    And HTTP status is 200

  Scenario: Query non-existent stock - error handling
    Given a retail investor
    When they query GET /api/stocks/FAKE
    Then HTTP response status is 404
    And error message is "Stock ticker FAKE not found"

  Scenario: Graceful degradation if metrics are stale
    Given metrics for TCS are 30 minutes old
    And Yahoo Finance API is temporarily down
    When they query GET /api/stocks/TCS
    Then response returns cached metrics
    And includes warning:
      "data_age: 'stale', metrics_age_minutes: 30"
    And HTTP status is 200 (not 503)

  Scenario: Query banking stock with lenient P/B threshold
    Given TCS is classified as banking stock
    And TCS metrics:
      | metric      | value  |
      | P/B ratio   | 1.3    |
    When they query GET /api/stocks/TCS
    Then valuation score is UNDERVALUED
    (Because banking stocks allow P/B < 1.5, not < 1.0)

  Scenario: Query overvalued stock
    Given RELIANCE stock has metrics:
      | metric      | value  |
      | P/E ratio   | 40.0   |
      | P/B ratio   | 3.5    |
      | P/CF ratio  | 20.0   |
      | Debt        | high   |
    When they query GET /api/stocks/RELIANCE
    Then valuation.score is OVERVALUED
    And valuation.confidence >= 80
    And reasoning includes all failing metrics
```

### 4.2 Feature: Metrics Freshness & Polling

#### File: `tests/bdd/features/metrics_polling.feature`

```gherkin
Feature: Real-time metrics polling keeps data fresh
  As a system owner
  I want metrics to be updated regularly from Yahoo Finance
  So that investors always see near-real-time valuation data

  Scenario: Metrics polling job updates InfluxDB every 2 minutes
    Given the polling job is scheduled every 2 minutes
    When 2 minutes pass
    Then the polling job fetches metrics from Yahoo Finance
    And writes new metrics to InfluxDB for all tracked stocks
    And invalidates Redis cache for updated tickers
    And logs: "Updated metrics for 2000 stocks"

  Scenario: Polling job gracefully handles API failures
    Given Yahoo Finance API returns error for 10% of stocks
    When the polling job runs
    Then it retries failed requests with exponential backoff
    And continues processing remaining stocks
    And logs failures with ticker names
    And alerts are triggered for persistent failures (> 5 min)

  Scenario: Metrics are served from cache when fresh
    Given SBIN metrics were updated 1 minute ago
    And cached in Redis with TTL = 300 seconds
    When two investors query GET /api/stocks/SBIN within 5 minutes
    Then both queries hit Redis cache
    And latency for both is < 50ms
    And InfluxDB is not queried
```

---

## 5. Performance & Load Testing

### 5.1 Latency Targets (Non-Functional Requirements)

**Acceptance Criteria**:
```
GET /api/stocks/{ticker} Latency:
- P50: < 100ms
- P95: < 500ms
- P99: < 1000ms

Assumptions:
- Metrics cached in Redis (cache hit)
- News fetched from MongoDB
- All systems healthy (no fallback)
```

### 5.2 Load Testing (Locust)

#### File: `tests/load/locustfile.py`

```python
from locust import HttpUser, task, between

class InvestorUser(HttpUser):
    """Simulates retail investor browsing stocks."""
    wait_time = between(1, 3)
    
    @task(3)
    def query_random_stock(self):
        """Most common action: query stock by ticker."""
        tickers = ["SBIN", "TCS", "INFY", "RELIANCE", "HDFC"]
        ticker = random.choice(tickers)
        self.client.get(f"/api/stocks/{ticker}")
    
    @task(1)
    def query_invalid_stock(self):
        """Occasionally query invalid ticker."""
        self.client.get("/api/stocks/XXXX")  # 404 expected
    
    @task(1)
    def health_check(self):
        """Occasional health check."""
        self.client.get("/health")

# Run with: locust -f locustfile.py --host=http://localhost:8000
```

---

## 6. Test Data & Fixtures

### 6.1 Test Stock Data

#### File: `tests/fixtures/stocks.py`

```python
import pytest

FIXTURE_STOCKS = [
    {
        "ticker": "SBIN",
        "exchange": "NSE",
        "company_name": "State Bank of India",
        "sector": "Finance",
        "market_cap_inr": 4_500_000_000_000
    },
    {
        "ticker": "TCS",
        "exchange": "NSE",
        "company_name": "Tata Consultancy Services",
        "sector": "Technology",
        "market_cap_inr": 15_000_000_000_000
    },
    # ... more stocks
]

FIXTURE_METRICS = {
    "SBIN": {
        "pe_ratio": 12.0,
        "pb_ratio": 0.8,
        "price_cf": 6.0,
        "eps": 50.0,
        "debt": 100_000_000
    },
    "TCS": {
        "pe_ratio": 25.0,
        "pb_ratio": 6.0,
        "price_cf": 18.0,
        "eps": 80.0,
        "debt": 200_000_000
    },
    # ... more metrics
}

@pytest.fixture
def stock_fixtures():
    return FIXTURE_STOCKS

@pytest.fixture
def metrics_fixtures():
    return FIXTURE_METRICS
```

---

## 7. Continuous Integration (CI) Test Pipeline

### 7.1 GitHub Actions Workflow

#### File: `.github/workflows/test.yml`

```yaml
name: Test

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    services:
      mongodb:
        image: mongo:5
        options: >-
          --health-cmd mongosh
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
      
      influxdb:
        image: influxdb:2
        env:
          INFLUXDB_DB: nseapp_test
      
      redis:
        image: redis:7
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: '3.10'
      
      - name: Install dependencies
        run: pip install -r requirements-dev.txt
      
      - name: Lint with Black
        run: black --check app/ tests/
      
      - name: Type check with mypy
        run: mypy app/ --strict
      
      - name: Run unit tests
        run: pytest tests/unit/ -v --cov=app
      
      - name: Run integration tests
        run: pytest tests/integration/ -v
      
      - name: Run BDD scenarios (Behave)
        run: behave tests/bdd/features/
      
      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v2
```

---

## 8. Test Coverage Goals

| Category | Target | Rationale |
|----------|--------|-----------|
| **Domain Logic** | > 90% | Core business rules must be tested |
| **Repositories** | > 85% | Data access is critical |
| **API Routes** | > 80% | HTTP layer less critical (mocked deps) |
| **Overall** | > 85% | MVP standard; Phase 1+ aim for > 90% |

**Coverage Tools**: `pytest-cov`, `coverage.py`

---

## 9. Regression Testing

### 9.1 Regression Test Suite

**Maintained by**: QA engineer or automation

**Scenarios**:
- Historical stock queries (SBIN, TCS, etc.) still return correct valuations
- Metrics unchanged if no update from Yahoo Finance
- News deduplication still works
- Cache invalidation on metrics update
- API response schema hasn't changed (backwards compatibility)

**Run**: Before each production release

---

## 10. Evolution: Phase 1+ Testing

### Phase 1 Tests
- **Event-driven BDD**: "Given StockMetricsUpdated event, When Valuation context consumes, Then cache invalidated"
- **Distributed ATDD**: Multi-service integration tests
- **User journey BDD**: "Given watchlist with 5 stocks, When metrics update, Then alerts sent"

### Phase 2 Tests
- **CQRS consistency**: "Read model rebuilt from events, When query executed, Then result matches write model"
- **Event sourcing**: "Given event log replayed, When aggregate reconstructed, Then state matches snapshot"
- **Temporal queries**: "When querying metrics from 3 months ago, Then values are historically accurate"

---

## 11. References & Versioning

- **Test Pyramid**: Unit (70%), Integration (20%), E2E (10%)
- **BDD Framework**: Behave (Python) or pytest-bdd
- **Mocking**: unittest.mock, pytest-mock
- **Fixtures**: pytest fixtures, test data factories
- **Coverage**: pytest-cov

**Constitution Version History**:
- `tests-v0.1.0` (May 3, 2026): Initial MVP testing strategy and BDD scenarios
