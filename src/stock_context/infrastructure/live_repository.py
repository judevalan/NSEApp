"""Live StockRepository that fetches stock info from Yahoo Finance on-demand

Implements real-time stock information retrieval without pre-seeded data.
Any valid NSE ticker can be queried dynamically.

Reference: spec.md:3.1 (Stock Aggregate)
"""

import logging
from datetime import datetime
from typing import List, Optional

from ..domain.stock import Stock
from ..domain.ticker import Ticker
from ..domain.exchange import Exchange
from ..factory import StockFactory
from ..repository import StockRepository
from src.catalog.ticker_seed import NSE_TICKERS
from src.clients.yahoo_finance import YahooFinanceClient

logger = logging.getLogger(__name__)


class LiveStockRepository(StockRepository):
    """Live StockRepository that queries stock info from Yahoo Finance.
    
    Features:
    - No pre-seeded data; queries any valid ticker on-demand
    - Automatic NSE ticker suffix (.NS) handling with .BO fallback
    - Graceful fallback for missing company data
    - Lazy loading: only fetches when requested
    """

    def __init__(self, client: Optional[YahooFinanceClient] = None):
        """Initialize LiveStockRepository.

        Args:
            client: Shared Yahoo Finance client (a default instance is created
                lazily if not provided).
        """
        self._client = client or YahooFinanceClient()
        self._cache = {}  # ticker key → Stock
        self._last_fetched = {}  # ticker key → datetime
        self._cache_ttl_seconds = 3600  # 1 hour — consistent with LiveMetricsRepository

    def _get_ticker_variants(self, ticker_value: str) -> List[str]:
        """Generate ticker symbol variants to try.
        
        Tries suffixes in order of likelihood for NSE stocks:
        1. .NS (NSE) - most common for Indian stocks
        2. .BO (BSE) - fallback for stocks that moved to BSE
        3. Raw symbol - some stocks work without suffix
        """
        variants = []
        if not ticker_value.endswith('.NS') and not ticker_value.endswith('.BO'):
            variants.append(f"{ticker_value}.NS")
            variants.append(f"{ticker_value}.BO")
            variants.append(ticker_value)
        else:
            variants.append(ticker_value)
        return variants

    def _fetch_from_yahoo(self, yahoo_ticker: str) -> Optional[dict]:
        """Fetch stock info from Yahoo Finance.

        Args:
            yahoo_ticker: Yahoo Finance ticker symbol
            
        Returns:
            Info dict if successful, None otherwise
        """
        try:
            info = self._client.fetch_stock_info(yahoo_ticker)
            if info and info.company_name is not None:
                return {
                    "longName": info.company_name,
                    "sector": info.sector,
                    "marketCap": int(info.market_cap or 0) or 0,
                    "regularMarketPrice": float(info.price or 0) or None,
                }
            return None
        except Exception as e:
            logger.debug("Yahoo Finance fetch failed for %s: %s", yahoo_ticker, e)
            return None

    def find_by_ticker(
        self, ticker: Ticker, exchange: Exchange = None
    ) -> Optional[Stock]:
        """Find stock by ticker from Yahoo Finance.
        
        Args:
            ticker: Stock ticker symbol (e.g., Ticker("SBIN"))
            exchange: Stock exchange (default: NSE if None)
            
        Returns:
            Stock if found and valid, None otherwise
        """
        if exchange is None:
            exchange = Exchange.NSE
        
        ticker_value = ticker.value
        cache_key = f"{ticker_value}:{exchange.value}"
        
        # Return from cache if still fresh
        if cache_key in self._cache:
            age = (datetime.now() - self._last_fetched.get(cache_key, datetime.now())).total_seconds()
            if age < self._cache_ttl_seconds:
                return self._cache[cache_key]
        
        # Try ticker variants with fallback
        ticker_variants = self._get_ticker_variants(ticker_value)
        best_info = None
        successful_ticker = None
        
        for variant in ticker_variants:
            info = self._fetch_from_yahoo(variant)
            if info:
                best_info = info
                successful_ticker = variant
                logger.info("Found stock %s via ticker variant %s", ticker_value, variant)
                break
            else:
                logger.debug("Ticker variant %s not found, trying next...", variant)
        
        if not best_info:
            catalog_entry = next(
                (entry for entry in NSE_TICKERS if entry["ticker"] == ticker_value),
                None,
            )
            if catalog_entry:
                stock = StockFactory.create(
                    ticker=ticker_value,
                    exchange=exchange.value,
                    company_name=catalog_entry["company_name"],
                    sector=catalog_entry.get("sector", "Unknown"),
                    market_cap=0,
                )
                self._cache[cache_key] = stock
                logger.warning("Using catalog metadata for %s because Yahoo Finance is unavailable", ticker_value)
                return stock
            logger.warning("No info found for ticker %s (tried: %s)", ticker_value, ticker_variants)
            return None
        
        # Extract company information with sensible defaults
        company_name = best_info.get('longName') or best_info.get('shortName') or ticker_value
        sector = best_info.get('sector') or 'Unknown'
        market_cap = int(best_info.get('marketCap', 0)) or 0
        
        # Create and cache the stock
        stock = StockFactory.create(
            ticker=ticker_value,
            exchange=exchange.value,
            company_name=company_name,
            sector=sector,
            market_cap=market_cap,
        )
        
        self._cache[cache_key] = stock
        self._last_fetched[cache_key] = datetime.now()
        logger.info("Found stock %s: %s (%s)", ticker_value, company_name, sector)
        return stock

    def find_all(self) -> List[Stock]:
        """Not supported by live repository (too many tickers).
        
        Returns empty list. Use find_by_ticker for individual lookups.
        """
        logger.warning("find_all not supported by LiveStockRepository — no pre-seeded data")
        return []

    def exists(self, ticker: Ticker, exchange: Exchange = None) -> bool:
        """Check if a stock exists by attempting to fetch it.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange (default: NSE if None)
            
        Returns:
            True if stock found, False otherwise
        """
        return self.find_by_ticker(ticker, exchange) is not None

    def save(self, stock: Stock) -> None:
        """No-op for live repository (read-only from Yahoo Finance)."""
        pass

    def delete(self, ticker: Ticker, exchange: Exchange = None) -> bool:
        """No-op for live repository (read-only from Yahoo Finance).
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            False (stock cannot be deleted from live Yahoo Finance)
        """
        return False

    def clear(self) -> None:
        """Clear local cache.
        
        Note: This only clears the in-memory cache, not Yahoo Finance data.
        """
        self._cache.clear()
        logger.info("Cleared stock repository cache")
