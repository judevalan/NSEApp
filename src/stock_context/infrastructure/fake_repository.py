"""In-memory fake implementation of StockRepository for testing

Reference: spec.md:3.1 (Stock Aggregate)
Reference: nseapp-test-strategy.md (Fake repository for unit tests)
"""
from typing import Dict, List, Optional
from ..repository import StockRepository
from ..domain.stock import Stock
from ..domain.stock_id import StockId
from ..domain.ticker import Ticker
from ..domain.exchange import Exchange


class FakeStockRepository(StockRepository):
    """In-memory fake implementation of StockRepository.
    
    Used for unit testing and development without database dependency.
    
    Features:
    - Stores stocks in a dictionary keyed by StockId
    - Thread-safe for single-threaded tests
    - Supports all repository operations
    
    Example:
        >>> repo = FakeStockRepository()
        >>> stock = Stock(Ticker("TCS"), Exchange.NSE, "TCS", "IT", 1_000_000_000)
        >>> repo.save(stock)
        >>> found = repo.find_by_ticker(Ticker("TCS"), Exchange.NSE)
        >>> found.company_name
        'TCS'
    """
    
    def __init__(self) -> None:
        """Initialize empty in-memory stock store."""
        self._stocks: Dict[StockId, Stock] = {}
    
    def find_by_ticker(self, ticker: Ticker, exchange: Exchange) -> Optional[Stock]:
        """Find a stock by ticker and exchange.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            Stock if found, None otherwise
        """
        stock_id = StockId(ticker, exchange)
        return self._stocks.get(stock_id)
    
    def find_all(self) -> List[Stock]:
        """Find all stocks.
        
        Returns:
            List of all stocks in the repository
        """
        return list(self._stocks.values())
    
    def exists(self, ticker: Ticker, exchange: Exchange) -> bool:
        """Check if a stock exists.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            True if stock exists, False otherwise
        """
        stock_id = StockId(ticker, exchange)
        return stock_id in self._stocks
    
    def save(self, stock: Stock) -> None:
        """Persist a stock (create or update).
        
        Args:
            stock: Stock entity to persist
        """
        self._stocks[stock.stock_id] = stock
    
    def delete(self, ticker: Ticker, exchange: Exchange) -> bool:
        """Delete a stock.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            True if stock was deleted, False if not found
        """
        stock_id = StockId(ticker, exchange)
        if stock_id in self._stocks:
            del self._stocks[stock_id]
            return True
        return False
    
    def clear(self) -> None:
        """Clear all stocks from repository."""
        self._stocks.clear()
