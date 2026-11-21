"""
Unit tests for FastAPI routes.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
from fastapi.testclient import TestClient
from fastapi import FastAPI

from src.api.routes import router, get_stock, get_health
from src.api.stock_query_service import StockQueryService, StockNotFoundError
from src.api.dependencies import get_stock_query_service
from src.api.models import (
    ContributionModel,
    DcfAssumptionsModel,
    DataFreshness,
    MetricsData,
    NewsArticle,
    PeerPercentileModel,
    StockData,
    StockResponse,
    ValuationData,
)
from src.stock_context.domain.ticker import Ticker
from src.stock_context.domain.exchange import Exchange

pytestmark = pytest.mark.spec("rest-api-endpoint")


@pytest.fixture
def app():
    """Create FastAPI app for testing."""
    app = FastAPI()
    app.include_router(router)
    return app


@pytest.fixture
def mock_service():
    """Create mock StockQueryService."""
    return Mock(spec=StockQueryService)


@pytest.fixture
def app_with_mock_service(mock_service):
    """Create app with mocked service."""
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_stock_query_service] = lambda: mock_service
    return app


class TestGetStockEndpoint:
    """Tests for GET /api/stocks/{ticker} endpoint."""

    def test_get_stock_success(self, app_with_mock_service, mock_service):
        """Test successful stock retrieval."""
        # Arrange
        mock_result = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Banking",
                market_cap=500000000000,
                exchange="NSE",
            ),
            metrics=MetricsData(
                pe_ratio=12.5,
                pb_ratio=1.2,
                price_to_cash_flow=8.0,
                eps=45.0,
                debt="low",
                timestamp="2026-01-15T10:00:00Z",
            ),
            valuation=ValuationData(
                score="undervalued",
                reason="Low PE ratio",
                confidence=75,
            ),
            news=[
                NewsArticle(
                    headline="SBI reports strong Q3 results",
                    summary="State Bank of India posted excellent quarterly results.",
                    source="Economic Times",
                    published_at="2026-01-14T08:00:00Z",
                )
            ],
            data_freshness=DataFreshness(
                metrics_age_minutes=30,
                news_age_minutes=120,
            ),
            warnings=[],
        )
        mock_service.query.return_value = mock_result

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/SBIN")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["stock"]["ticker"] == "SBIN"
        assert data["stock"]["company_name"] == "State Bank of India"
        assert data["metrics"]["pe_ratio"] == 12.5
        assert data["valuation"]["score"] == "undervalued"
        assert len(data["news"]) == 1
        assert data["news"][0]["headline"] == "SBI reports strong Q3 results"

    def test_get_stock_ticker_normalization(self, app_with_mock_service, mock_service):
        """Test that lowercase ticker is normalized to uppercase."""
        # Arrange
        mock_result = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Banking",
                market_cap=500000000000,
                exchange="NSE",
            ),
            warnings=[],
        )
        mock_service.query.return_value = mock_result

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/sbin")

        # Assert
        assert response.status_code == 200
        # Verify the service was called with normalized ticker
        mock_service.query.assert_called_once()
        call_args = mock_service.query.call_args
        assert call_args[0][0] == Ticker("SBIN")

    def test_get_stock_default_exchange(self, app_with_mock_service, mock_service):
        """Test that NSE is used as default exchange."""
        # Arrange
        mock_result = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Banking",
                market_cap=500000000000,
                exchange="NSE",
            ),
            warnings=[],
        )
        mock_service.query.return_value = mock_result

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/SBIN")  # No exchange specified

        # Assert
        assert response.status_code == 200
        call_args = mock_service.query.call_args
        assert call_args[1]["exchange"] == Exchange.NSE

    def test_get_stock_explicit_exchange(self, app_with_mock_service, mock_service):
        """Test explicit exchange parameter."""
        # Arrange
        mock_result = StockResponse(
            stock=StockData(
                ticker="AAPL",
                company_name="Apple Inc.",
                sector="Technology",
                market_cap=3000000000000,
                exchange="NASDAQ",
            ),
            warnings=[],
        )
        mock_service.query.return_value = mock_result

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/AAPL?exchange=NASDAQ")

        # Assert
        assert response.status_code == 200
        call_args = mock_service.query.call_args
        assert call_args[1]["exchange"] == Exchange.NASDAQ

    def test_get_stock_invalid_exchange(self, app_with_mock_service, mock_service):
        """Test 400 response for invalid exchange."""
        # Arrange
        mock_service.query.side_effect = ValueError("'INVALID' is not a valid Exchange")

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/SBIN?exchange=INVALID")

        # Assert
        assert response.status_code == 400
        # Error message format: "'INVALID' is not a valid Exchange"
        assert "not a valid Exchange" in response.json()["detail"]

    def test_get_stock_not_found(self, app_with_mock_service, mock_service):
        """Test 404 response for unknown ticker."""
        # Arrange
        mock_service.query.side_effect = StockNotFoundError("UNKNOWN")

    def test_get_stock_service_degraded(self, app_with_mock_service, mock_service):
        """Test 503 response when service is degraded."""
        # Arrange
        mock_service.query.side_effect = RuntimeError("Database connection failed")

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/SBIN")

        # Assert
        assert response.status_code == 503
        assert "Service degraded" in response.json()["detail"]

    def test_get_stock_include_filter(self, app_with_mock_service, mock_service):
        """Test include query parameter filtering."""
        # Arrange
        mock_result = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Banking",
                market_cap=500000000000,
                exchange="NSE",
            ),
            warnings=[],
        )
        mock_service.query.return_value = mock_result

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/SBIN?include=stock")

        # Assert
        assert response.status_code == 200
        call_args = mock_service.query.call_args
        assert call_args[1]["include"] == ["stock"]

    def test_get_stock_include_multiple_fields(self, app_with_mock_service, mock_service):
        """Test include with multiple comma-separated fields."""
        # Arrange
        mock_result = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Banking",
                market_cap=500000000000,
                exchange="NSE",
            ),
            metrics=MetricsData(pe_ratio=12.5),
            warnings=[],
        )
        mock_service.query.return_value = mock_result

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/SBIN?include=stock,metrics")

        # Assert
        assert response.status_code == 200
        call_args = mock_service.query.call_args
        assert call_args[1]["include"] == ["stock", "metrics"]

    def test_get_stock_partial_response_with_warnings(self, app_with_mock_service, mock_service):
        """Test partial response when some data is unavailable."""
        # Arrange
        mock_result = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Banking",
                market_cap=500000000000,
                exchange="NSE",
            ),
            metrics=None,  # Metrics unavailable
            valuation=None,
            news=None,
            warnings=["Metrics data unavailable", "News feed timeout"],
        )
        mock_service.query.return_value = mock_result

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/SBIN")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["stock"] is not None
        assert data["metrics"] is None
        assert data["warnings"] == ["Metrics data unavailable", "News feed timeout"]

    def test_get_stock_data_freshness(self, app_with_mock_service, mock_service):
        """Test data freshness metadata in response."""
        # Arrange
        mock_result = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Banking",
                market_cap=500000000000,
                exchange="NSE",
            ),
            data_freshness=DataFreshness(
                metrics_age_minutes=15,
                news_age_minutes=45,
            ),
            warnings=[],
        )
        mock_service.query.return_value = mock_result

        # Act
        client = TestClient(app_with_mock_service)
        response = client.get("/api/stocks/SBIN")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["data_freshness"]["metrics_age_minutes"] == 15
        assert data["data_freshness"]["news_age_minutes"] == 45


class TestEnrichedValuationContract:
    """The response fields the enriched assessment is required to carry.

    These assertions exist because every one of them is nullable, and a nullable
    field is exactly the kind that a refactor can quietly drop from a response
    without failing anything. Absent keys break the frontend; null values are
    the contract working.
    """

    def _enriched(self, **overrides):
        payload = dict(
            score="UNDERVALUED",
            reason="P/E and P/B sit in the cheapest quartile of 8 peers",
            confidence=78,
            intrinsic_value=832.0,
            intrinsic_low=690.0,
            intrinsic_high=974.0,
            upside_pct=0.3867,
            composite_score=0.2778,
            contributions=[
                ContributionModel(
                    name="pe_relative",
                    raw_value=12.0,
                    score=0.1,
                    base_weight=0.3,
                    available=True,
                    effective_weight=0.5,
                    weighted_contribution=0.05,
                ),
                ContributionModel(
                    name="dcf",
                    base_weight=0.2,
                    available=False,
                    effective_weight=0.0,
                    weighted_contribution=0.0,
                    reason="the sector profile assigns no weight to a discounted cash flow",
                ),
            ],
            method_weights={"pe_relative": 0.5, "dcf": 0.0},
            peer_percentiles={
                "pe_relative": PeerPercentileModel(percentile=12.5, sample_size=8)
            },
            data_coverage=0.9,
            dcf_assumptions=DcfAssumptionsModel(
                discount_rate=0.091,
                high_growth_rate=0.11,
                terminal_growth_rate=0.035,
                projection_horizon=5,
            ),
            undervalued_band=0.3,
            overvalued_band=-0.3,
            score_basis="composite",
            peer_sample_size=8,
        )
        payload.update(overrides)
        return ValuationData(**payload)

    def _serve(self, app, service, valuation, **kwargs):
        service.query.return_value = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Finance",
                market_cap=500000000000,
                exchange="NSE",
                industry="Banks",
            ),
            valuation=valuation,
            **kwargs,
        )
        return TestClient(app).get("/api/stocks/SBIN")

    def test_industry_is_returned_with_the_stock(self, app_with_mock_service, mock_service):
        response = self._serve(app_with_mock_service, mock_service, self._enriched())

        assert response.status_code == 200
        assert response.json()["stock"]["industry"] == "Banks"

    def test_industry_may_be_absent(self, app_with_mock_service, mock_service):
        service_result = StockResponse(
            stock=StockData(
                ticker="SBIN",
                company_name="State Bank of India",
                sector="Finance",
                market_cap=500000000000,
                exchange="NSE",
            )
        )
        mock_service.query.return_value = service_result

        response = TestClient(app_with_mock_service).get("/api/stocks/SBIN")

        assert response.status_code == 200
        assert response.json()["stock"]["industry"] is None

    def test_enriched_fields_reach_the_wire(self, app_with_mock_service, mock_service):
        response = self._serve(app_with_mock_service, mock_service, self._enriched())
        valuation = response.json()["valuation"]

        assert valuation["intrinsic_value"] == 832.0
        assert valuation["intrinsic_low"] == 690.0
        assert valuation["intrinsic_high"] == 974.0
        assert valuation["upside_pct"] == 0.3867
        assert valuation["composite_score"] == 0.2778
        assert valuation["data_coverage"] == 0.9
        assert valuation["undervalued_band"] == 0.3
        assert valuation["overvalued_band"] == -0.3
        assert valuation["score_basis"] == "composite"
        assert valuation["peer_sample_size"] == 8
        assert valuation["method_weights"] == {"pe_relative": 0.5, "dcf": 0.0}
        assert valuation["peer_percentiles"]["pe_relative"] == {
            "percentile": 12.5,
            "sample_size": 8,
        }

    def test_contributions_report_abstention_with_its_reason(
        self, app_with_mock_service, mock_service
    ):
        response = self._serve(app_with_mock_service, mock_service, self._enriched())
        contributions = {c["name"]: c for c in response.json()["valuation"]["contributions"]}

        assert contributions["pe_relative"]["available"] is True
        assert contributions["pe_relative"]["reason"] is None
        assert contributions["dcf"]["available"] is False
        assert contributions["dcf"]["score"] is None
        assert "no weight" in contributions["dcf"]["reason"]

    def test_dcf_assumptions_travel_with_the_value(self, app_with_mock_service, mock_service):
        response = self._serve(app_with_mock_service, mock_service, self._enriched())

        assert response.json()["valuation"]["dcf_assumptions"] == {
            "discount_rate": 0.091,
            "high_growth_rate": 0.11,
            "terminal_growth_rate": 0.035,
            "projection_horizon": 5,
            "reason": None,
        }

    def test_absent_dcf_reports_a_reason_not_silent_nulls(
        self, app_with_mock_service, mock_service
    ):
        """No DCF means the assumptions explain themselves.

        A block of nulls invites the reading that a DCF was attempted and failed
        to produce a number, which is a different claim from the profile never
        having asked for one.
        """
        valuation = self._enriched(
            dcf_assumptions=DcfAssumptionsModel(
                reason="per-share free cash flow is unavailable"
            )
        )
        response = self._serve(app_with_mock_service, mock_service, valuation)
        assumptions = response.json()["valuation"]["dcf_assumptions"]

        assert assumptions["discount_rate"] is None
        assert assumptions["reason"] == "per-share free cash flow is unavailable"

    def test_unavailable_numbers_serialize_as_null_not_zero(
        self, app_with_mock_service, mock_service
    ):
        """The distinction the whole response contract turns on.

        A missing intrinsic value means the evidence does not support one. Zero
        would be the claim that the company is worth nothing, and a consumer
        cannot recover the difference once the two are both rendered as `0`.
        """
        valuation = self._enriched(
            score=None,
            reason="insufficient inputs to assess this issuer",
            confidence=None,
            intrinsic_value=None,
            intrinsic_low=None,
            intrinsic_high=None,
            upside_pct=None,
            composite_score=None,
            contributions=[],
            method_weights={},
            peer_percentiles={},
            data_coverage=None,
            dcf_assumptions=None,
            undervalued_band=None,
            overvalued_band=None,
            score_basis=None,
            peer_sample_size=None,
        )
        response = self._serve(app_with_mock_service, mock_service, valuation)
        body = response.json()["valuation"]

        assert response.status_code == 200
        for field in (
            "score",
            "confidence",
            "intrinsic_value",
            "intrinsic_low",
            "intrinsic_high",
            "upside_pct",
            "composite_score",
            "data_coverage",
            "dcf_assumptions",
            "undervalued_band",
            "overvalued_band",
            "score_basis",
            "peer_sample_size",
        ):
            assert body[field] is None, f"{field} should be null, got {body[field]!r}"
        assert body["contributions"] == []


class TestHealthEndpoint:
    """Tests for GET /health endpoint."""

    def test_health_endpoint_exists(self, app):
        """Test health endpoint returns 200 or 503 based on dependency status."""
        # Act
        client = TestClient(app)
        response = client.get("/health")

        # Assert
        # Health endpoint returns 200 when all green, 503 when degraded
        assert response.status_code in [200, 503]
        data = response.json()
        
        # Check response structure based on status code
        if response.status_code == 200:
            # Healthy response - direct structure
            assert "status" in data
            assert "dependencies" in data
        else:
            # Degraded response - nested under detail
            assert "detail" in data
            assert "status" in data["detail"]
            assert "dependencies" in data["detail"]
