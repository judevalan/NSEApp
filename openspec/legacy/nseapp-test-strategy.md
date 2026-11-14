# NSEApp Testing Strategy

**Spec ID**: `nseapp-test-strategy`  
**Version**: `1.0.0`  
**Status**: ACTIVE  
**Last Updated**: May 10, 2026

---

## Overview

NSEApp follows **Specification-Driven Testing** where unit tests, integration tests, and BDD scenarios all serve as living documentation of system behavior.

**Source of Truth**: `tests.md` (Constitutional document)

---

## 1. Testing Philosophy

Three complementary testing approaches work together:

- **Unit Tests (TDD)** verify domain logic matches business rules in `spec.md`
- **Integration Tests (ATDD)** verify bounded contexts interact per `plan.md` architecture
- **BDD Scenarios** express acceptance criteria from `tasks.md` in domain language
- All tests serve as **living documentation** of system behavior

---

## 2. Test Pyramid (Recommended Distribution)

```
        E2E (10%)
      ╱─────────╲
    ╱   ATDD    ╲  (20%)
  ╱─────────────╲
╱    TDD Unit    ╲ (70%)
────────────────────
```

### Coverage Targets

| Level | Target % | Tools | Examples |
|-------|----------|-------|----------|
| **Unit (TDD)** | 70% | pytest | Value objects, domain logic, services |
| **Integration (ATDD)** | 20% | pytest + fixtures | Repository, API contracts, cross-context calls |
| **BDD** | 10% | behave/gherkin | User-facing acceptance criteria |
| **E2E** | As needed | Selenium/Playwright | Critical user journeys |

---

## 3. Unit Testing (TDD) Strategy

### 3.1 Value Object Tests

**Goal**: Validate immutability, validation logic, and business semantics.

#### Pattern: Value Object Test Template

```python
import pytest
from app.contexts.stock_context.domain.ticker import Ticker

class TestTickerValueObject:
    """Ticker is immutable, domain-specific string type."""
    
    def test_creates_valid_ticker(self):
        """Valid ticker is created and accessible."""
        ticker = Ticker("SBIN")
        assert ticker.value == "SBIN"
    
    def test_rejects_lowercase(self):
        """Ticker must be uppercase."""
        with pytest.raises(ValueError, match="Ticker must be uppercase"):
            Ticker("sbin")
    
    def test_rejects_non_alphanumeric(self):
        """Ticker only allows alphanumeric characters."""
        with pytest.raises(ValueError, match="Ticker must be alphanumeric"):
            Ticker("SB-IN")
    
    def test_rejects_length_less_than_1(self):
        """Ticker must have at least 1 character."""
        with pytest.raises(ValueError, match="Ticker length must be 1-5"):
            Ticker("")
    
    def test_rejects_length_greater_than_5(self):
        """Ticker must have at most 5 characters."""
        with pytest.raises(ValueError, match="Ticker length must be 1-5"):
            Ticker("SUPERLONGTICKERABCD")
    
    def test_immutability(self):
        """Ticker value cannot be modified after creation."""
        ticker = Ticker("INFY")
        with pytest.raises(AttributeError):
            ticker.value = "TCS"
    
    def test_equality_by_value(self):
        """Two tickers with same value are equal."""
        ticker1 = Ticker("INFY")
        ticker2 = Ticker("INFY")
        assert ticker1 == ticker2
        assert hash(ticker1) == hash(ticker2)
    
    def test_string_representation(self):
        """String representation is clean and readable."""
        ticker = Ticker("TCS")
        assert str(ticker) == "TCS"
```

### 3.2 Aggregate Tests

**Goal**: Validate aggregate invariants and business logic.

#### Pattern: Stock Aggregate Test

```python
import pytest
from app.contexts.stock_context.domain.stock import Stock, StockId
from app.contexts.stock_context.domain.ticker import Ticker
from app.contexts.stock_context.domain.exchange import Exchange

class TestStockAggregate:
    """Stock aggregate enforces domain invariants."""
    
    def test_creates_stock_with_required_fields(self):
        """Stock can be created with all required fields."""
        stock = Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=50_000_000_000  # 50B
        )
        assert stock.ticker.value == "SBIN"
        assert stock.exchange == Exchange.NSE
    
    def test_stock_id_is_immutable(self):
        """StockId combines ticker + exchange and is immutable."""
        stock = Stock(
            ticker=Ticker("INFY"),
            exchange=Exchange.NSE,
            company_name="Infosys",
            sector="Technology",
            market_cap=600_000_000_000
        )
        stock_id = stock.stock_id
        with pytest.raises(AttributeError):
            stock.stock_id = StockId(Ticker("TCS"), Exchange.NSE)
    
    def test_two_stocks_with_same_ticker_different_exchange_are_different(self):
        """Stock identity includes both ticker and exchange."""
        stock_nse = Stock(Ticker("SBIN"), Exchange.NSE, "State Bank of India", "Finance", 50_000_000_000)
        stock_bse = Stock(Ticker("SBIN"), Exchange.BSE, "State Bank of India", "Finance", 50_000_000_000)
        assert stock_nse.stock_id != stock_bse.stock_id
```

### 3.3 Service/Use Case Tests

**Goal**: Validate domain services and inter-aggregate operations.

#### Pattern: Service Test with Mocked Repository

```python
import pytest
from unittest.mock import Mock
from app.contexts.stock_context.service import StockService
from app.contexts.stock_context.domain.ticker import Ticker
from app.contexts.stock_context.domain.exchange import Exchange

class TestStockService:
    """Stock service orchestrates use cases."""
    
    @pytest.fixture
    def mock_repository(self):
        return Mock()
    
    @pytest.fixture
    def service(self, mock_repository):
        return StockService(repository=mock_repository)
    
    def test_find_stock_by_ticker(self, service, mock_repository):
        """Service retrieves stock from repository by ticker."""
        # Arrange
        ticker = Ticker("INFY")
        expected_stock = Mock()
        mock_repository.find_by_ticker.return_value = expected_stock
        
        # Act
        result = service.find_by_ticker(ticker, Exchange.NSE)
        
        # Assert
        mock_repository.find_by_ticker.assert_called_once_with(ticker, Exchange.NSE)
        assert result == expected_stock
    
    def test_stock_not_found_raises_error(self, service, mock_repository):
        """Service raises StockNotFoundError when stock doesn't exist."""
        mock_repository.find_by_ticker.return_value = None
        
        with pytest.raises(StockNotFoundError):
            service.find_by_ticker(Ticker("UNKNOWN"), Exchange.NSE)
```

---

## 4. Integration Testing (ATDD) Strategy

**Goal**: Verify that bounded contexts interact correctly and that repositories/APIs work as expected.

### 4.1 Repository Integration Tests

```python
import pytest
from pymongo import MongoClient
from app.contexts.stock_context.infrastructure.mongodb_repository import MongoDBStockRepository

class TestMongoDBStockRepository:
    """Integration tests for MongoDB repository implementation."""
    
    @pytest.fixture
    def mongo_client(self):
        client = MongoClient("mongodb://localhost:27017")
        db = client["nseapp_test"]
        yield db
        client.drop_database("nseapp_test")
    
    @pytest.fixture
    def repository(self, mongo_client):
        return MongoDBStockRepository(mongo_client.stocks)
    
    def test_create_and_find_stock(self, repository):
        """Stock can be persisted and retrieved from MongoDB."""
        stock = Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=50_000_000_000
        )
        
        # Create
        repository.save(stock)
        
        # Find
        found = repository.find_by_ticker(Ticker("SBIN"), Exchange.NSE)
        assert found.ticker.value == "SBIN"
        assert found.company_name == "State Bank of India"
    
    def test_find_nonexistent_stock_returns_none(self, repository):
        """Finding non-existent stock returns None."""
        result = repository.find_by_ticker(Ticker("NONEXIST"), Exchange.NSE)
        assert result is None
    
    def test_database_indexes_exist(self, repository):
        """Required indexes are created for performance."""
        indexes = repository.collection.list_indexes()
        index_names = [idx["name"] for idx in indexes]
        assert "ticker_1_exchange_1" in index_names
```

### 4.2 REST API Integration Tests

```python
import pytest
from fastapi.testclient import TestClient
from app.main import app

class TestStockAPI:
    """Integration tests for Stock REST API."""
    
    @pytest.fixture
    def client(self):
        return TestClient(app)
    
    @pytest.fixture
    def seeded_db(self):
        # Seed test data
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Tata Consultancy Services",
            sector="Technology",
            market_cap=15_000_000_000
        )
        # Save to test DB
        # ... yield ...
        # Cleanup
    
    def test_get_stock_by_ticker(self, client, seeded_db):
        """GET /api/stocks?ticker=TCS returns stock metadata."""
        response = client.get("/api/stocks?ticker=TCS&exchange=NSE")
        
        assert response.status_code == 200
        data = response.json()
        assert data["ticker"] == "TCS"
        assert data["company_name"] == "Tata Consultancy Services"
        assert data["sector"] == "Technology"
    
    def test_stock_not_found_returns_404(self, client):
        """GET /api/stocks?ticker=NONEXIST returns 404."""
        response = client.get("/api/stocks?ticker=NONEXIST&exchange=NSE")
        
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()
    
    def test_missing_exchange_returns_400(self, client):
        """Missing exchange parameter returns 400 Bad Request."""
        response = client.get("/api/stocks?ticker=TCS")
        
        assert response.status_code == 400
```

---

## 5. BDD Scenarios (Gherkin)

**Goal**: Express acceptance criteria in business language; serves as documentation and tests.

### 5.1 Stock Context Feature

**File**: `features/stock_context.feature`

```gherkin
Feature: Stock Information Context
  As a retail investor
  I want to query stocks by ticker
  So that I can retrieve company metadata for investment decisions

  Background:
    Given the stock database is populated with NSE stocks
    And the API is running on http://localhost:8000

  Scenario: Query existing NSE stock by ticker
    Given a stock "SBIN" exists on "NSE"
    When I search for stock "SBIN" on "NSE"
    Then the API returns:
      | Field       | Expected Value             |
      | ticker      | SBIN                       |
      | company     | State Bank of India        |
      | sector      | Finance                    |
      | market_cap  | > 0                        |
      | exchange    | NSE                        |

  Scenario: Query non-existent stock returns not found
    When I search for stock "NONEXIST" on "NSE"
    Then the API returns 404 Not Found
    And the error message contains "Stock not found"

  Scenario: Search with invalid parameters
    When I search for stock "" on "NSE"
    Then the API returns 400 Bad Request
    And the error message contains "Invalid ticker"
```

### 5.2 Valuation Context Feature

**File**: `features/valuation_context.feature`

```gherkin
Feature: Valuation Analysis Context
  As an analyst
  I want to compute valuation scores for stocks
  So that I can identify undervalued investment opportunities

  Scenario: Compute strong buy signal for undervalued stock
    Given a stock "SBIN" with these metrics:
      | Metric | Value |
      | P/E    | 10    |
      | P/B    | 0.8   |
      | P/CF   | 4.5   |
      | Debt   | Low   |
      | EPS    | 75    |
    When I request the valuation score
    Then the valuation signal is "Strong Buy"

  Scenario: Compute hold signal for fairly valued stock
    Given a stock "INFY" with these metrics:
      | Metric | Value |
      | P/E    | 22    |
      | P/B    | 5.2   |
      | P/CF   | 18    |
      | Debt   | Moderate |
      | EPS    | 45    |
    When I request the valuation score
    Then the valuation signal is "Hold"
```

---

## 6. Test File Organization

```
tests/
├── unit/
│   ├── stock_context/
│   │   ├── domain/
│   │   │   ├── test_ticker.py
│   │   │   ├── test_exchange.py
│   │   │   ├── test_stock.py
│   │   │   └── test_stock_id.py
│   │   ├── service/
│   │   │   └── test_stock_service.py
│   │   └── repository/
│   │       └── test_fake_repository.py
│   ├── valuation_context/
│   │   ├── domain/
│   │   │   ├── test_pe_ratio.py
│   │   │   ├── test_pb_ratio.py
│   │   │   └── test_valuation_score.py
│   │   └── service/
│   │       └── test_valuation_service.py
│   └── news_context/
│       └── domain/
│           └── test_article.py
├── integration/
│   ├── stock_context/
│   │   ├── test_mongodb_repository.py
│   │   └── test_stock_api.py
│   ├── valuation_context/
│   │   ├── test_influxdb_repository.py
│   │   └── test_valuation_api.py
│   └── test_unified_api.py
├── features/
│   ├── stock_context.feature
│   ├── valuation_context.feature
│   ├── news_context.feature
│   └── steps/
│       ├── stock_steps.py
│       ├── valuation_steps.py
│       └── news_steps.py
└── fixtures/
    ├── sample_stocks.json
    ├── sample_metrics.json
    └── conftest.py (shared pytest fixtures)
```

---

## 7. Running Tests

```bash
# Run all tests
pytest tests/

# Run unit tests only
pytest tests/unit/ -v

# Run integration tests only
pytest tests/integration/ -v --tb=short

# Run with coverage report
pytest tests/ --cov=src --cov-report=html

# Run BDD scenarios
behave features/

# Run specific feature
behave features/stock_context.feature
```

---

## 8. Quality Gates

- [ ] Unit test coverage > 80% (excluding infrastructure)
- [ ] Integration test coverage > 60% of business logic
- [ ] All BDD scenarios green (0 failed)
- [ ] No flaky tests (deterministic results)
- [ ] Test execution < 5 minutes (pipeline speed)
- [ ] Documentation reflects test scenarios

---

## Related Documents

- **Domain Model**: [nseapp-domain-model.md](./nseapp-domain-model.md)
- **Architecture**: [nseapp-architecture.md](./nseapp-architecture.md)
- **Work Items**: [nseapp-phase0-tasks.md](./nseapp-phase0-tasks.md)
- **Constitution**: [tests.md](../../tests.md)
