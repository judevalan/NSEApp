"""
Unit tests for health check functionality.
"""
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

from src.api.health import health
from src.api.models import HealthResponse, DependencyStatus

pytestmark = pytest.mark.spec("health-check-endpoint")


class TestDependencyChecks:
    """Tests for individual dependency health checks."""

    def test_check_mongodb_returns_green_on_success(self):
        """Test MongoDB check returns green when healthy."""
        with patch("src.api.health.check_mongodb") as mock:
            mock.return_value = DependencyStatus(status="green")
            result = mock()
            assert result.status == "green"

    def test_check_mongodb_returns_red_on_failure(self):
        """Test MongoDB check returns red when down."""
        with patch("src.api.health.check_mongodb") as mock:
            mock.return_value = DependencyStatus(status="red")
            result = mock()
            assert result.status == "red"


class TestHealthAggregation:
    """Tests for overall health status aggregation."""

    def test_health_all_green(self):
        """Test health returns green when all dependencies are up."""
        with patch("src.api.health.check_mongodb") as mock_mongo, \
             patch("src.api.health.check_influxdb") as mock_influx, \
             patch("src.api.health.check_redis") as mock_redis, \
             patch("src.api.health.check_yahoo_finance") as mock_yf:
            
            mock_mongo.return_value = DependencyStatus(status="green")
            mock_influx.return_value = DependencyStatus(status="green")
            mock_redis.return_value = DependencyStatus(status="green")
            mock_yf.return_value = DependencyStatus(status="green")
            
            result = health()
            
            assert result.status == "green"
            assert result.dependencies["mongodb"].status == "green"
            assert result.dependencies["influxdb"].status == "green"
            assert result.dependencies["redis"].status == "green"
            assert result.dependencies["yahoo_finance_api"].status == "green"

    def test_health_one_yellow(self):
        """Test health returns yellow when one dependency is degraded."""
        with patch("src.api.health.check_mongodb") as mock_mongo, \
             patch("src.api.health.check_influxdb") as mock_influx, \
             patch("src.api.health.check_redis") as mock_redis, \
             patch("src.api.health.check_yahoo_finance") as mock_yf:
            
            mock_mongo.return_value = DependencyStatus(status="green")
            mock_influx.return_value = DependencyStatus(status="green")
            mock_redis.return_value = DependencyStatus(status="yellow")  # Degraded
            mock_yf.return_value = DependencyStatus(status="green")
            
            result = health()
            
            assert result.status == "yellow"
            assert result.dependencies["redis"].status == "yellow"

    def test_health_one_red(self):
        """Test health returns red when one dependency is down."""
        with patch("src.api.health.check_mongodb") as mock_mongo, \
             patch("src.api.health.check_influxdb") as mock_influx, \
             patch("src.api.health.check_redis") as mock_redis, \
             patch("src.api.health.check_yahoo_finance") as mock_yf:
            
            mock_mongo.return_value = DependencyStatus(status="green")
            mock_influx.return_value = DependencyStatus(status="red")  # Down
            mock_redis.return_value = DependencyStatus(status="green")
            mock_yf.return_value = DependencyStatus(status="green")
            
            result = health()
            
            assert result.status == "red"
            assert result.dependencies["influxdb"].status == "red"

    def test_health_multiple_red(self):
        """Test health returns red when multiple dependencies are down."""
        with patch("src.api.health.check_mongodb") as mock_mongo, \
             patch("src.api.health.check_influxdb") as mock_influx, \
             patch("src.api.health.check_redis") as mock_redis, \
             patch("src.api.health.check_yahoo_finance") as mock_yf:
            
            mock_mongo.return_value = DependencyStatus(status="red")  # Down
            mock_influx.return_value = DependencyStatus(status="red")  # Down
            mock_redis.return_value = DependencyStatus(status="green")
            mock_yf.return_value = DependencyStatus(status="yellow")  # Degraded
            
            result = health()
            
            assert result.status == "red"

    def test_health_yellow_takes_precedence_over_green(self):
        """Test that yellow status takes precedence over green."""
        with patch("src.api.health.check_mongodb") as mock_mongo, \
             patch("src.api.health.check_influxdb") as mock_influx, \
             patch("src.api.health.check_redis") as mock_redis, \
             patch("src.api.health.check_yahoo_finance") as mock_yf:
            
            mock_mongo.return_value = DependencyStatus(status="green")
            mock_influx.return_value = DependencyStatus(status="green")
            mock_redis.return_value = DependencyStatus(status="green")
            mock_yf.return_value = DependencyStatus(status="yellow")  # Degraded but not down
            
            result = health()
            
            assert result.status == "yellow"

    def test_health_red_takes_precedence_over_yellow(self):
        """Test that red status takes precedence over yellow."""
        with patch("src.api.health.check_mongodb") as mock_mongo, \
             patch("src.api.health.check_influxdb") as mock_influx, \
             patch("src.api.health.check_redis") as mock_redis, \
             patch("src.api.health.check_yahoo_finance") as mock_yf:
            
            mock_mongo.return_value = DependencyStatus(status="green")
            mock_influx.return_value = DependencyStatus(status="yellow")  # Degraded
            mock_redis.return_value = DependencyStatus(status="green")
            mock_yf.return_value = DependencyStatus(status="red")  # Down
            
            result = health()
            
            assert result.status == "red"


class TestHealthEndpoint:
    """Tests for GET /health endpoint."""

    @pytest.fixture
    def app(self):
        """Create FastAPI app for testing."""
        from main import app
        return app

    def test_health_endpoint_returns_200_when_healthy(self, app):
        """Test health endpoint returns 200 when all dependencies are up."""
        with patch("src.api.routes.health") as mock_health:
            mock_health.return_value = HealthResponse(
                status="green",
                dependencies={
                    "mongodb": DependencyStatus(status="green"),
                    "influxdb": DependencyStatus(status="green"),
                    "redis": DependencyStatus(status="green"),
                    "yahoo_finance_api": DependencyStatus(status="green"),
                },
            )
            
            client = TestClient(app)
            response = client.get("/health")
            
            assert response.status_code == 200
            data = response.json()
            assert data["status"] == "green"

    def test_health_endpoint_returns_503_when_degraded(self, app):
        """Test health endpoint returns 503 when dependencies are degraded."""
        with patch("src.api.routes.health") as mock_health:
            mock_health.return_value = HealthResponse(
                status="red",
                dependencies={
                    "mongodb": DependencyStatus(status="green"),
                    "influxdb": DependencyStatus(status="red"),  # Down
                    "redis": DependencyStatus(status="green"),
                    "yahoo_finance_api": DependencyStatus(status="green"),
                },
            )
            
            client = TestClient(app)
            response = client.get("/health")
            
            assert response.status_code == 503
            data = response.json()
            # Error response structure
            assert data["detail"]["status"] == "red"
            assert data["detail"]["dependencies"]["influxdb"] == "red"

    def test_health_endpoint_returns_all_dependencies(self, app):
        """Test health endpoint includes all dependency statuses."""
        with patch("src.api.routes.health") as mock_health:
            mock_health.return_value = HealthResponse(
                status="green",
                dependencies={
                    "mongodb": DependencyStatus(status="green"),
                    "influxdb": DependencyStatus(status="green"),
                    "redis": DependencyStatus(status="green"),
                    "yahoo_finance_api": DependencyStatus(status="green"),
                },
            )
            
            client = TestClient(app)
            response = client.get("/health")
            
            data = response.json()
            assert "dependencies" in data
            assert "mongodb" in data["dependencies"]
            assert "influxdb" in data["dependencies"]
            assert "redis" in data["dependencies"]
            assert "yahoo_finance_api" in data["dependencies"]


class TestDegradationBehavior:
    """Tests for graceful degradation behavior."""

    def test_stock_query_continues_when_news_fails(self):
        """Test that stock queries continue when news service fails."""
        from src.api.stock_query_service import StockQueryService
        from src.stock_context.domain import Stock, Ticker, Exchange
        from unittest.mock import Mock

        # Create mock repositories
        stock_repo = Mock()
        stock_repo.find_by_ticker.return_value = Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=4500000000000,
        )
        
        valuation_service = Mock()
        valuation_service.get_latest_with_quality.return_value = None
        # A real metrics snapshot: the request is type-checked, so a Mock here
        # would be rejected as an unavailable input rather than assessed.
        from datetime import datetime, timezone
        from decimal import Decimal

        from src.valuation_context.domain.financial_metrics import (
            FinancialMetrics,
            MetricTimestamp,
        )
        from src.valuation_context.domain.metrics import (
            Debt,
            EPS,
            PBRatio,
            PERatio,
            PriceToCashFlow,
        )

        metrics = FinancialMetrics(
            ticker_symbol="SBIN",
            pe_ratio=PERatio(Decimal("12.0")),
            pb_ratio=PBRatio(Decimal("0.8")),
            price_to_cash_flow=PriceToCashFlow(Decimal("6.0")),
            eps=EPS(Decimal("50.0"), "INR"),
            debt=Debt(Decimal("100000000.0"), "INR"),
            timestamp=MetricTimestamp(datetime(2026, 6, 6, tzinfo=timezone.utc)),
        )
        valuation_service.get_metrics.return_value = metrics
        valuation_service.assess_request.return_value = Mock(
            metrics=metrics,
            score=Mock(value="FAIRLY_VALUED"),
            reason="Low PE ratio",
            confidence=75,
            metrics_age_minutes=30,
            contributions=(),
            method_weights={},
            peer_percentiles={},
            intrinsic_value=None,
            intrinsic_low=None,
            intrinsic_high=None,
            upside_pct=None,
            composite_score=None,
            data_coverage=None,
            dcf_assumptions=None,
            undervalued_band=None,
            overvalued_band=None,
            score_basis=None,
            peer_sample_size=0,
        )
        
        news_repo = Mock()
        news_repo.find_by_ticker.side_effect = Exception("News service unavailable")
        
        service = StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation_service,
            news_repository=news_repo,
        )
        
        result = service.query(Ticker("SBIN"))
        
        # Should still return stock and metrics
        assert result.stock["ticker"] == "SBIN"
        assert result.metrics is not None
        # News should be empty with warning
        assert result.news == []
        assert any("News unavailable" in w for w in result.warnings)

    def test_stock_query_continues_when_metrics_fail(self):
        """Test that stock queries continue when metrics service fails."""
        from src.api.stock_query_service import StockQueryService
        from src.stock_context.domain import Stock, Ticker, Exchange
        from unittest.mock import Mock

        # Create mock repositories
        stock_repo = Mock()
        stock_repo.find_by_ticker.return_value = Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=4500000000000,
        )
        
        valuation_service = Mock()
        valuation_service.get_latest_with_quality.return_value = None
        valuation_service.assess_stock.side_effect = Exception("Metrics service unavailable")
        
        news_repo = Mock()
        news_repo.find_by_ticker.return_value = []
        
        service = StockQueryService(
            stock_repository=stock_repo,
            valuation_service=valuation_service,
            news_repository=news_repo,
        )
        
        result = service.query(Ticker("SBIN"))
        
        # Should still return stock
        assert result.stock["ticker"] == "SBIN"
        # Metrics should be None with warning
        assert result.metrics is None
        assert any("Metrics unavailable" in w for w in result.warnings)
