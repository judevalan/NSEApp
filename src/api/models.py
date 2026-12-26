"""
Pydantic models for FastAPI responses.

Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/ticker-catalog/spec.md
Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/rest-api-endpoint/spec.md
"""
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List, Dict


class StockData(BaseModel):
    """Stock metadata."""
    ticker: str
    company_name: str
    sector: str
    market_cap: int
    exchange: str
    # Known only when the metrics snapshot carried one. Null is the honest
    # answer for an unclassified stock; inventing one would misinform the peer
    # group the comparison is drawn from.
    industry: Optional[str] = None


class MetricsData(BaseModel):
    """Financial metrics with quality information."""
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    price_to_cash_flow: Optional[float] = None
    eps: Optional[float] = None
    debt: Optional[str] = None
    timestamp: Optional[str] = None
    # Data quality fields
    confidence: Optional[float] = None  # 0.0 to 1.0
    missing_fields: List[str] = Field(default_factory=list)  # List of unavailable metrics
    source: str = "yahoo_finance"
    price: Optional[float] = None
    currency: Optional[str] = None
    dividend_yield: Optional[float] = None
    beta: Optional[float] = None
    return_on_equity: Optional[float] = None
    profit_margin: Optional[float] = None
    revenue_growth: Optional[float] = None


class ContributionModel(BaseModel):
    """One signal's contribution to the composite score.

    The skipped case is as important as the scored one, so a contribution always
    carries its base weight, its effective weight and — when it did not
    contribute — the reason it did not.
    """

    name: str
    raw_value: Optional[float] = None
    score: Optional[float] = None
    base_weight: Optional[float] = None
    available: bool = False
    effective_weight: Optional[float] = None
    weighted_contribution: Optional[float] = None
    reason: Optional[str] = None


class PeerPercentileModel(BaseModel):
    """A signal's rank in its peer distribution, and how big that group was."""

    percentile: Optional[float] = None
    sample_size: int = 0


class DcfAssumptionsModel(BaseModel):
    """The rates a DCF was computed from, or the reason there was none.

    Reported rather than inferred: a per-share value with no visible discount
    rate is a number a reader has to take on trust.
    """

    discount_rate: Optional[float] = None
    high_growth_rate: Optional[float] = None
    terminal_growth_rate: Optional[float] = None
    projection_horizon: Optional[int] = None
    reason: Optional[str] = None


class ValuationData(BaseModel):
    """The enriched valuation assessment.

    Every numeric field is nullable and every unavailable one serialises as
    ``null``. A missing intrinsic value is a statement about the evidence; a
    zero is a claim that the company is worth nothing, and the two must never be
    confused by a consumer of this API.
    """

    score: Optional[str] = None
    reason: Optional[str] = None
    confidence: Optional[int] = None
    intrinsic_value: Optional[float] = None
    intrinsic_low: Optional[float] = None
    intrinsic_high: Optional[float] = None
    upside_pct: Optional[float] = None
    composite_score: Optional[float] = None
    contributions: List[ContributionModel] = Field(default_factory=list)
    method_weights: Dict[str, float] = Field(default_factory=dict)
    peer_percentiles: Dict[str, PeerPercentileModel] = Field(default_factory=dict)
    data_coverage: Optional[float] = None
    dcf_assumptions: Optional[DcfAssumptionsModel] = None
    undervalued_band: Optional[float] = None
    overvalued_band: Optional[float] = None
    score_basis: Optional[str] = None
    peer_sample_size: Optional[int] = None


class NewsArticle(BaseModel):
    """News article."""
    headline: str
    summary: str
    source: str
    published_at: str
    url: Optional[str] = None


class DataFreshness(BaseModel):
    """Data freshness metadata."""
    metrics_age_minutes: Optional[int] = None
    news_age_minutes: Optional[int] = None
    cached: bool = False


class StockResponse(BaseModel):
    """Response model for stock queries."""
    stock: StockData
    metrics: Optional[MetricsData] = None
    valuation: Optional[ValuationData] = None
    news: Optional[List[NewsArticle]] = None
    data_freshness: Optional[DataFreshness] = None
    warnings: List[str] = Field(default_factory=list)  # Data quality warnings for user


class TickerSuggestion(BaseModel):
    """Ticker suggestion for search results."""
    ticker: str
    company_name: str
    sector: str = ""
    exchange: str = "NSE"
    source: str = "catalog"

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "ticker": "SBIN",
                "company_name": "State Bank of India",
                "sector": "Finance",
                "exchange": "NSE",
                "source": "catalog",
            }
        }
    )


class TickerListResponse(BaseModel):
    """Paginated ticker list returned by GET /api/tickers."""
    items: List[TickerSuggestion]
    total: int
    page: int
    page_size: int
    total_pages: int


class DependencyStatus(BaseModel):
    """Status of a dependency (green/yellow/red)."""
    status: str = "green"  # "green", "yellow", "red"


class HealthResponse(BaseModel):
    """Response model for health checks."""
    status: str  # "green", "yellow", "red"
    dependencies: Dict[str, DependencyStatus]
    warnings: Optional[List[str]] = None
    # Non-secret build metadata, present only when injected by the environment.
    version: Optional[str] = None
    commit: Optional[str] = None
    build_time: Optional[str] = None


class ReadinessResponse(BaseModel):
    """Response model for the orchestrator readiness probe."""
    ready: bool
    dependencies: Dict[str, str] = Field(default_factory=dict)
    blocking: List[str] = Field(default_factory=list)


class MarketIndex(BaseModel):
    """A single market benchmark (e.g. NIFTY 50)."""

    symbol: str
    name: str
    value: Optional[float] = None
    previous_close: Optional[float] = None
    change: Optional[float] = None
    change_pct: Optional[float] = None
    currency: str = "INR"
    as_of: Optional[str] = None
    source: str = "yahoo_finance"


class MarketIndicesResponse(BaseModel):
    """Response model for /api/market/indices."""

    indices: List[MarketIndex] = Field(default_factory=list)
    as_of: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "indices": [
                    {
                        "symbol": "^NSEI",
                        "name": "NIFTY 50",
                        "value": 24512.3,
                        "previous_close": 24380.1,
                        "change": 132.2,
                        "change_pct": 0.54,
                        "currency": "INR",
                        "as_of": "2026-12-12T09:58:00Z",
                        "source": "yahoo_finance",
                    }
                ],
                "as_of": "2026-12-12T09:58:00Z",
                "warnings": [],
            }
        }
    )