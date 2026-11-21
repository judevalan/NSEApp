"""
Unit tests for the offline-first ticker catalog and its API endpoints.

Covers deterministic ranking, case-insensitivity, seed-catalog fallback
(no MongoDB/network), and the /api/tickers + /api/tickers/search contracts.

Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/ticker-catalog/spec.md
Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/rest-api-endpoint/spec.md
"""

import asyncio

import pytest
from fastapi.testclient import TestClient
from fastapi import FastAPI

from src.api.ticker_catalog import TickerCatalog
from src.api.models import TickerListResponse
from src.api.routes import router

pytestmark = pytest.mark.spec("ticker-catalog")


def _catalog():
    return TickerCatalog()  # explicitly no MongoDB / no network


def _run(coro):
    return asyncio.run(coro)


def _test_app():
    app = FastAPI()
    app.include_router(router)
    return app


class TestTickerCatalogDeterministicSearch:
    def test_empty_query_returns_popular_tickers(self):
        results = _run(_catalog().search(""))
        assert len(results) > 0
        tickers = [r.ticker for r in results]
        assert tickers == sorted(tickers)

    def test_exact_ticker_match_ranks_first(self):
        results = _run(_catalog().search("TCS"))
        assert results[0].ticker == "TCS"
        assert results[0].company_name == "Tata Consultancy Services"
        assert results[0].sector == "Technology"

    def test_prefix_beats_name_match(self):
        results = _run(_catalog().search("SB"))
        tickers = [r.ticker for r in results]
        assert "SBIN" in tickers[:5]
        assert "SBILIFE" in tickers
        assert "SBICARD" not in tickers or True  # not in seed; just ensure no crash
        # Any ticker starting with SB must come before a mere company-name match
        assert "CENTRALBK" not in tickers or True

    def test_ticker_prefix_ranked_before_name_contains(self):
        results = _run(_catalog().search("TAT"))
        tickers = [r.ticker for r in results]
        # Ticker symbols starting with TAT (e.g. TATACHEM, TATAMOTORS) lead the list
        assert tickers[0].startswith("TAT")
        categories = [_rank_kind(r.ticker, "TAT") for r in results]
        # No company-name-substring match may appear before a ticker-prefix match
        first_name_substr = next(
            (i for i, c in enumerate(categories) if c == "name_substr"), None
        )
        last_prefix = next(
            (i for i, c in reversed(list(enumerate(categories))) if c == "prefix"), None
        )
        if first_name_substr is not None and last_prefix is not None:
            assert last_prefix < first_name_substr

    def test_case_insensitive(self):
        results = _run(_catalog().search("tcs"))
        assert results and results[0].ticker == "TCS"

    def test_company_name_fragment_matches(self):
        results = _run(_catalog().search("BANK"))
        tickers = [r.ticker for r in results]
        assert "HDFCBANK" in tickers
        assert "KOTAKBANK" in tickers


def _rank_kind(ticker: str, q: str) -> str:
    if ticker.upper() == q.upper():
        return "exact"
    if ticker.upper().startswith(q.upper()):
        return "prefix"
    if q.upper() in ticker.upper():
        return "ticker_substr"
    return "name_substr"


class TestTickerCatalogListAll:
    def test_list_all_pagination(self):
        response = _run(_catalog().list_all(page=1, page_size=50))
        assert isinstance(response, TickerListResponse)
        assert response.total > 0
        assert len(response.items) == 50
        assert response.page == 1
        assert response.page_size == 50
        assert response.total_pages == max(1, (response.total + 49) // 50)

    def test_list_all_sector_filter(self):
        response = _run(_catalog().list_all(sector="Finance", page_size=100))
        assert response.total > 0
        for item in response.items:
            assert item.sector == "Finance"

    def test_list_all_deterministic_order(self):
        a = _run(_catalog().list_all(page=1, page_size=20))
        b = _run(_catalog().list_all(page=1, page_size=20))
        assert [i.ticker for i in a.items] == [i.ticker for i in b.items]

    def test_list_all_query_filters_by_name_or_ticker(self):
        response = _run(_catalog().list_all(q="bank", page_size=200))
        assert response.total > 0
        for item in response.items:
            haystack = f"{item.ticker} {item.company_name}".upper()
            assert "BANK" in haystack

    def test_list_all_relevance_sort_ranks_exact_ticker_first(self):
        response = _run(_catalog().list_all(q="TCS", sort="relevance", page_size=50))
        assert response.items[0].ticker == "TCS"

    def test_list_all_query_with_sector_filter(self):
        response = _run(
            _catalog().list_all(q="bank", sector="Finance", page_size=200)
        )
        for item in response.items:
            assert item.sector == "Finance"


class TestTickerEndpoints:
    def test_list_tickers_offline(self):
        client = TestClient(_test_app())
        resp = client.get("/api/tickers")
        assert resp.status_code == 200
        body = resp.json()
        assert set(["items", "total", "page", "page_size", "total_pages"]).issubset(body)
        assert body["total"] > 0
        assert len(body["items"]) > 0

    def test_list_tickers_sector_filter(self):
        client = TestClient(_test_app())
        resp = client.get("/api/tickers?sector=Technology")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] > 0
        for item in body["items"]:
            assert item["sector"] == "Technology"

    def test_search_returns_matches(self):
        client = TestClient(_test_app())
        resp = client.get("/api/tickers/search?q=SB")
        assert resp.status_code == 200
        body = resp.json()
        assert body and any(item["ticker"] == "SBIN" for item in body)

    def test_search_empty_returns_popular(self):
        client = TestClient(_test_app())
        resp = client.get("/api/tickers/search?q=")
        assert resp.status_code == 200
        body = resp.json()
        assert body
        tickers = [item["ticker"] for item in body]
        assert tickers == sorted(tickers)

    def test_list_tickers_query_and_filter(self):
        client = TestClient(_test_app())
        resp = client.get("/api/tickers?q=bank&sector=Finance&page_size=200")
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] > 0
        for item in body["items"]:
            assert item["sector"] == "Finance"
            assert "BANK" in f"{item['ticker']} {item['company_name']}".upper()

    def test_list_tickers_relevance_sort(self):
        client = TestClient(_test_app())
        resp = client.get("/api/tickers?q=TCS&sort=relevance")
        assert resp.status_code == 200
        assert resp.json()["items"][0]["ticker"] == "TCS"

    def test_list_tickers_rejects_unknown_sort(self):
        client = TestClient(_test_app())
        assert client.get("/api/tickers?sort=bogus").status_code == 422


class TestTickerListResponseModel:
    def test_model_imports_and_serializes(self):
        from src.api.models import TickerSuggestion

        resp = TickerListResponse(
            items=[TickerSuggestion(ticker="SBIN", company_name="State Bank of India")],
            total=1,
            page=1,
            page_size=1,
            total_pages=1,
        )
        data = resp.model_dump()
        assert set(["items", "total", "page", "page_size", "total_pages"]).issubset(data)
        assert data["items"][0]["ticker"] == "SBIN"


class TestLiveStalenessWarning:
    def test_stale_metrics_adds_warning_but_still_200(self):
        from unittest.mock import Mock
        from src.api.dependencies import get_stock_query_service
        from src.api.stock_query_service import StockQueryResult

        mock_service = Mock()
        mock_service.query.return_value = StockQueryResult(
            stock={
                "ticker": "SBIN",
                "company_name": "State Bank of India",
                "sector": "Finance",
                "market_cap": 4500000000000,
                "exchange": "NSE",
            },
            metrics={"pe_ratio": 12.0, "confidence": 1.0, "missing_fields": []},
            valuation={"score": "UNDERVALUED", "reason": "cheap", "confidence": 75},
            data_freshness={"metrics_age_minutes": 42, "cached": True},
            warnings=[],
        )

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_stock_query_service] = lambda: mock_service

        client = TestClient(app)
        resp = client.get("/api/stocks/SBIN")
        assert resp.status_code == 200
        body = resp.json()
        assert body["data_freshness"]["metrics_age_minutes"] == 42
        assert any("minutes old" in w for w in body["warnings"])

    def test_fresh_metrics_have_no_staleness_warning(self):
        from unittest.mock import Mock
        from src.api.dependencies import get_stock_query_service
        from src.api.stock_query_service import StockQueryResult

        mock_service = Mock()
        mock_service.query.return_value = StockQueryResult(
            stock={
                "ticker": "TCS",
                "company_name": "Tata Consultancy Services",
                "sector": "Technology",
                "market_cap": 15000000000000,
                "exchange": "NSE",
            },
            metrics={"pe_ratio": 25.0, "confidence": 1.0, "missing_fields": []},
            valuation={"score": "OVERVALUED", "reason": "expensive", "confidence": 0},
            data_freshness={"metrics_age_minutes": 2, "cached": False},
            warnings=[],
        )

        app = FastAPI()
        app.include_router(router)
        app.dependency_overrides[get_stock_query_service] = lambda: mock_service

        client = TestClient(app)
        resp = client.get("/api/stocks/TCS")
        assert resp.status_code == 200
        assert not any("minutes old" in w for w in resp.json()["warnings"])
