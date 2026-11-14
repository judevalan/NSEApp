"""Demo in-memory stock data for Phase 0 MVP launch

Used when MongoDB/InfluxDB/Redis are not yet provisioned.
Provides a realistic set of NSE stocks with pre-computed metrics.

Reference: spec.md §8 (MVP Scope)
"""

from datetime import datetime, timezone

DEMO_STOCKS = {
    "SBIN": {
        "ticker": "SBIN",
        "company_name": "State Bank of India",
        "sector": "Finance",
        "market_cap": 5_000_000_000_000,
        "exchange": "NSE",
    },
    "TCS": {
        "ticker": "TCS",
        "company_name": "Tata Consultancy Services",
        "sector": "Information Technology",
        "market_cap": 14_000_000_000_000,
        "exchange": "NSE",
    },
    "INFY": {
        "ticker": "INFY",
        "company_name": "Infosys Limited",
        "sector": "Information Technology",
        "market_cap": 6_000_000_000_000,
        "exchange": "NSE",
    },
    "RELIANCE": {
        "ticker": "RELIANCE",
        "company_name": "Reliance Industries Limited",
        "sector": "Energy",
        "market_cap": 18_000_000_000_000,
        "exchange": "NSE",
    },
    "HDFCBANK": {
        "ticker": "HDFCBANK",
        "company_name": "HDFC Bank Limited",
        "sector": "Finance",
        "market_cap": 12_000_000_000_000,
        "exchange": "NSE",
    },
    "WIPRO": {
        "ticker": "WIPRO",
        "company_name": "Wipro Limited",
        "sector": "Information Technology",
        "market_cap": 2_800_000_000_000,
        "exchange": "NSE",
    },
    "BAJFINANCE": {
        "ticker": "BAJFINANCE",
        "company_name": "Bajaj Finance Limited",
        "sector": "Finance",
        "market_cap": 4_500_000_000_000,
        "exchange": "NSE",
    },
    "MARUTI": {
        "ticker": "MARUTI",
        "company_name": "Maruti Suzuki India Limited",
        "sector": "Automobile",
        "market_cap": 3_500_000_000_000,
        "exchange": "NSE",
    },
}

DEMO_METRICS = {
    "SBIN": {
        "pe_ratio": 9.2,
        "pb_ratio": 0.9,
        "price_to_cash_flow": 6.1,
        "eps": 68.5,
        "debt": 0,
    },
    "TCS": {
        "pe_ratio": 28.4,
        "pb_ratio": 13.1,
        "price_to_cash_flow": 24.0,
        "eps": 120.3,
        "debt": 0,
    },
    "INFY": {
        "pe_ratio": 23.1,
        "pb_ratio": 7.2,
        "price_to_cash_flow": 18.5,
        "eps": 58.2,
        "debt": 0,
    },
    "RELIANCE": {
        "pe_ratio": 26.8,
        "pb_ratio": 2.4,
        "price_to_cash_flow": 15.3,
        "eps": 94.1,
        "debt": 1_200_000_000_000,
    },
    "HDFCBANK": {
        "pe_ratio": 17.5,
        "pb_ratio": 2.8,
        "price_to_cash_flow": 14.2,
        "eps": 82.6,
        "debt": 0,
    },
    "WIPRO": {
        "pe_ratio": 19.8,
        "pb_ratio": 3.1,
        "price_to_cash_flow": 16.0,
        "eps": 22.4,
        "debt": 50_000_000_000,
    },
    "BAJFINANCE": {
        "pe_ratio": 32.5,
        "pb_ratio": 5.2,
        "price_to_cash_flow": 28.0,
        "eps": 78.9,
        "debt": 0,
    },
    "MARUTI": {
        "pe_ratio": 24.3,
        "pb_ratio": 4.5,
        "price_to_cash_flow": 20.1,
        "eps": 340.5,
        "debt": 0,
    },
}

DEMO_NEWS = {
    "SBIN": [
        {
            "headline": "SBI Reports Strong Q4 FY26 Earnings",
            "summary": "State Bank of India posts 18% YoY profit growth driven by improved asset quality and strong retail loan book.",
            "source": "Economic Times",
            "published_at": "2026-05-15T09:00:00Z",
        },
        {
            "headline": "SBI Raises ₹10,000 Crore via Infrastructure Bonds",
            "summary": "SBI successfully raises funds to support long-term infrastructure lending at attractive rates.",
            "source": "Business Standard",
            "published_at": "2026-05-14T11:30:00Z",
        },
    ],
    "TCS": [
        {
            "headline": "TCS Wins $500M AI Transformation Deal",
            "summary": "Tata Consultancy Services secures a major multi-year digital transformation contract with a European automotive giant.",
            "source": "Reuters",
            "published_at": "2026-05-15T08:00:00Z",
        },
        {
            "headline": "TCS Q4 Revenue Grows 8% YoY in Constant Currency",
            "summary": "TCS delivers steady growth amid cautious macro environment, with BFSI and manufacturing verticals leading.",
            "source": "Mint",
            "published_at": "2026-05-13T12:00:00Z",
        },
    ],
    "INFY": [
        {
            "headline": "Infosys Raises FY27 Revenue Guidance",
            "summary": "Infosys upgrades its annual revenue growth guidance to 8-10% citing strong deal pipeline and GenAI adoption.",
            "source": "Bloomberg",
            "published_at": "2026-05-14T07:00:00Z",
        },
    ],
    "RELIANCE": [
        {
            "headline": "Reliance Jio Surpasses 500 Million Subscribers",
            "summary": "Reliance Jio marks a historic milestone as India's largest telecom operator crosses half a billion subscribers.",
            "source": "Economic Times",
            "published_at": "2026-05-15T10:00:00Z",
        },
    ],
    "HDFCBANK": [
        {
            "headline": "HDFC Bank Net Interest Margin Improves to 4.2%",
            "summary": "HDFC Bank reports improved NIM driven by better deposit mix and disciplined loan pricing.",
            "source": "Financial Express",
            "published_at": "2026-05-15T08:30:00Z",
        },
    ],
    "WIPRO": [],
    "BAJFINANCE": [
        {
            "headline": "Bajaj Finance AUM Crosses ₹3 Lakh Crore",
            "summary": "Bajaj Finance reaches a landmark AUM milestone backed by strong consumer and SME lending growth.",
            "source": "Business Standard",
            "published_at": "2026-05-14T09:00:00Z",
        },
    ],
    "MARUTI": [
        {
            "headline": "Maruti Suzuki April Sales Rise 12% on SUV Demand",
            "summary": "Maruti Suzuki posts robust monthly sales driven by strong demand for its Brezza, Grand Vitara, and Jimny models.",
            "source": "Auto Car India",
            "published_at": "2026-05-02T10:00:00Z",
        },
    ],
}

# Public demo catalog is iterable by stock record; metrics remain ticker-keyed.
DEMO_STOCKS = [
    {**stock, "name": stock["company_name"]}
    for stock in DEMO_STOCKS.values()
]
