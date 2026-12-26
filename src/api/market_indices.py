"""Market indices (NIFTY 50, NIFTY BANK, SENSEX, INDIA VIX) served from Yahoo Finance.

Offline-first: the bundled seed catalog determines which indices are shown and
serves deterministic demo values when NSEAPP_MODE=demo. Live mode reads
real-time prices from the shared YahooFinanceClient with a 60-second TTL.
Never raises: upstream failures are silently omitted and surfaced only as
warnings; the endpoint always returns 200 OK.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional

from pydantic import Field
from src.config import get_settings
from src.clients.yahoo_finance import YahooFinanceClient, QuoteResult


INDEX_BENCHMARKS: list[str] = os.getenv(
    "NSEAPP_MARKET_INDICES",
    "^NSEI,^NSEBANK,^BSESN,^INDIAVIX",
).split(",")

INDEX_NAMES: dict[str, str] = {
    "^NSEI": "NIFTY 50",
    "^NSEBANK": "NIFTY BANK",
    "^BSESN": "SENSEX",
    "^INDIAVIX": "INDIA VIX",
}

TTL_SECONDS = 60


@dataclass
class MarketIndex:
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


@dataclass
class MarketIndicesResponse:
    """Response model for /api/market/indices."""

    indices: List[MarketIndex] = Field(default_factory=list)
    as_of: Optional[str] = None
    warnings: List[str] = Field(default_factory=list)

    model_config = __import__("pydantic").BaseModel.model_config


def _parse_index_quote(qr: Optional[QuoteResult]) -> Optional[MarketIndex]:
    """Convert a YahooFinance QuoteResult into a MarketIndex, or None if unusable."""
    if qr is None or qr.values is None or qr.values.price is None:
        return None
    price: float = float(qr.values.price)
    as_of: Optional[str] = None
    if qr.values.regular_market_time is not None:
        from datetime import datetime, timezone
        as_of = datetime.fromtimestamp(
            qr.values.regular_market_time, tz=timezone.utc
        ).isoformat(timespec="seconds")
    change: Optional[float] = None
    previous_close: Optional[float] = None
    change_pct: Optional[float] = None
    # Chart meta may include; if not, we cannot compute change.
    return MarketIndex(
        symbol=qr.values.company_name or qr.symbol.split(".")[0],
        name=INDEX_NAMES.get(qr.symbol, qr.symbol),
        value=price,
        previous_close=previous_close,
        change=change,
        change_pct=change_pct,
        currency=qr.values.currency or "INR",
        as_of=as_of,
        source=qr.source,
    )


def _demo_response(as_of: str) -> MarketIndicesResponse:
    """Deterministic demo indices, clearly labelled, zero network calls."""
    demo_indices: list[MarketIndex] = [
        MarketIndex(
            symbol="^NSEI",
            name="NIFTY 50",
            value=24512.3,
            previous_close=24380.1,
            change=132.2,
            change_pct=0.54,
            currency="INR",
            as_of=as_of,
            source="demo",
        ),
        MarketIndex(
            symbol="^NSEBANK",
            name="NIFTY BANK",
            value=51204.7,
            previous_close=51402.0,
            change=-197.3,
            change_pct=-0.38,
            currency="INR",
            as_of=as_of,
            source="demo",
        ),
        MarketIndex(
            symbol="^BSESN",
            name="SENSEX",
            value=80331.2,
            previous_close=80100.5,
            change=230.7,
            change_pct=0.29,
            currency="INR",
            as_of=as_of,
            source="demo",
        ),
        MarketIndex(
            symbol="^INDIAVIX",
            name="INDIA VIX",
            value=13.42,
            previous_close=13.55,
            change=-0.13,
            change_pct=-0.96,
            currency="INR",
            as_of=as_of,
            source="demo",
        ),
    ]
    return MarketIndicesResponse(indices=demo_indices, as_of=as_of, warnings=[])


def get_market_indices(client: Optional[YahooFinanceClient] = None) -> MarketIndicesResponse:
    """Build the market-indices response, best-effort per benchmark.

    - Live mode: reads each benchmark via the shared YahooFinanceClient.
      Failures are per-benchmark and recorded as warnings; the endpoint never
      returns 5xx.
    - Demo mode (NSEAPP_MODE=demo): serves deterministic static data with
      source="demo"; no network calls.
    """
    settings = get_settings()
    mode = settings.mode.lower()

    now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    as_of = now.isoformat(timespec="seconds")

    if mode == "demo":
        return _demo_response(as_of)

    from src.clients.yahoo_finance import YahooFinanceClient as _YFC

    use_client = client or YahooFinanceClient()
    now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc)
    as_of = now.isoformat(timespec="seconds")

    response_warnings: list[str] = []
    indices: list[MarketIndex] = []

    for sym in INDEX_BENCHMARKS:
        name = INDEX_NAMES.get(sym, sym)
        try:
            qr = use_client.fetch_index_quote(sym)
            mi = _parse_index_quote(qr)
            if mi is not None:
                # Compute change_pct if we have previous_close
                if mi.value is not None and mi.previous_close is not None and mi.previous_close != 0:
                    mi.change_pct = round((mi.value - mi.previous_close) / abs(mi.previous_close) * 100, 2)
                elif mi.previous_close is None and mi.value is not None:
                    # No prior close available; leave change_pct None
                    pass
                indices.append(mi)
            else:
                # Unusable quote — record warning but keep going
                response_warnings.append(f"Index {sym} ({name}): quote had no price data")
        except Exception as exc:  # noqa: BLE001 - client never raises, but guard anyway
            response_warnings.append(f"Index {sym} ({name}): fetch failed — {str(exc)[:80]}")

    return MarketIndicesResponse(
        indices=indices,
        as_of=as_of,
        warnings=response_warnings,
    )
