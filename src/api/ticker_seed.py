"""
NSE Ticker Seed Data — re-export from the shared catalog.

The seed data itself lives in `src/catalog/ticker_seed.py` so that both the
API layer and infrastructure layers (e.g. the live stock repository) can
import it without crossing architectural layers.

Reference: openspec/changes/rewrite-realtime-data-pipeline/specs/ticker-catalog/spec.md
"""

from src.catalog.ticker_seed import NSE_TICKERS, POPULAR_TICKERS  # noqa: F401