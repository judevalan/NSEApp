"""
Integration tests for FastAPI endpoints.
"""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock
from fastapi import FastAPI

from src.api.routes import router
from src.api.dependencies import get_stock_query_service
from src.api.stock_query_service import StockQueryResult, StockNotFoundError

pytestmark = pytest.mark.spec("rest-api-endpoint")

# Create test app
app = FastAPI()
app.include_router(router)

# Store original dependency
_original_get_stock_query_service = get_stock_query_service


def get_mock_service_success():
    """Mock service for successful stock query."""
    mock_service = Mock()
    mock_service.get_stock.return_value = StockQueryResult(
        stock={
            "ticker": "SBIN",
            "company_name": "State Bank of India",
            "sector": "Finance",
            "market_cap": 50000000000,
            "exchange": "NSE",
        },
        metrics={"pe_ratio": 12.5},
        valuation={"score": "UNDERVALUED"},
        news=[{
            "headline": "SBIN announces record profits",
            "summary": "State Bank of India reports record quarterly profits",
            "source": "Financial Times",
            "published_at": "2026-05-22T09:00:00Z",
        }],
        data_freshness={"metrics_age_minutes": 2},
    )
    return mock_service


def get_mock_service_not_found():
    """Mock service for stock not found."""
    mock_service = Mock()
    mock_service.get_stock.side_effect = StockNotFoundError("Stock not found")
    return mock_service


def get_mock_service_degraded():
    """Mock service for degraded service."""
    mock_service = Mock()
    mock_service.get_stock.side_effect = Exception("Service degraded")
    return mock_service


@pytest.fixture(autouse=True)
def reset_overrides():
    """Reset dependency overrides before each test."""
    app.dependency_overrides.clear()
    yield
    app.dependency_overrides.clear()


client = TestClient(app)


def test_get_stock_success():
    """Test successful retrieval of stock data."""
    app.dependency_overrides[get_stock_query_service] = get_mock_service_success
    response = client.get("/api/stocks/SBIN")
    assert response.status_code == 200
    data = response.json()
    assert data["stock"]["ticker"] == "SBIN"
    assert data["metrics"]["pe_ratio"] == 12.5
    assert data["valuation"]["score"] == "UNDERVALUED"


def test_get_stock_not_found():
    """Test stock not found returns 404."""
    app.dependency_overrides[get_stock_query_service] = get_mock_service_not_found
    response = client.get("/api/stocks/XXX")  # Valid ticker length
    assert response.status_code == 404
    assert response.json()["detail"] == "Stock not found"


def test_get_stock_degraded():
    """Test degraded service returns 503."""
    app.dependency_overrides[get_stock_query_service] = get_mock_service_degraded
    response = client.get("/api/stocks/SBIN")
    assert response.status_code == 503
    assert "Service degraded" in response.json()["detail"]


def test_health_endpoint():
    """Test health check endpoint."""
    response = client.get("/health")
    # Health endpoint returns 200 when all green, 503 when degraded
    assert response.status_code in [200, 503]
    data = response.json()
    
    # Check response structure based on status code
    if response.status_code == 200:
        # Healthy response - direct structure
        assert data["status"] in ["green", "yellow", "red"]
        assert "mongodb" in data["dependencies"]
        assert "influxdb" in data["dependencies"]
        assert "redis" in data["dependencies"]
        assert "yahoo_finance_api" in data["dependencies"]
    else:
        # Degraded response - nested under detail
        assert data["detail"]["status"] in ["yellow", "red"]
        assert "mongodb" in data["detail"]["dependencies"]
        assert "influxdb" in data["detail"]["dependencies"]
        assert "redis" in data["detail"]["dependencies"]
        assert "yahoo_finance_api" in data["detail"]["dependencies"]
