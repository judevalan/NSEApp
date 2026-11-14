"""Repository pattern abstraction for Stock aggregate

Reference: spec.md:3.1 (Stock Aggregate)
Reference: plan.md:ADR-3 (Database isolation per context)
"""
from abc import ABC, abstractmethod
from typing import List, Optional
from .domain.stock import Stock
from .domain.ticker import Ticker
from .domain.exchange import Exchange


class StockRepository(ABC):
    """Repository abstraction for Stock aggregate persistence.
    
    Defines the interface for accessing and persisting Stock entities.
    Enables dependency inversion: domain logic depends on repository interface,
    not on concrete storage implementation (MongoDB, in-memory, etc.).
    
    Business Rules:
    - Every stock must be uniquely identified by Ticker + Exchange
    - Repository implementations must enforce data consistency
    - Immutability: Stocks retrieved from repository are domain objects (immutable)
    
    Reference: plan.md:ADR-3 (Database isolation per context)
    """
    
    @abstractmethod
    def find_by_ticker(self, ticker: Ticker, exchange: Exchange) -> Optional[Stock]:
        """Find a stock by ticker and exchange.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            Stock if found, None otherwise
            
        Raises:
            ValueError: If ticker or exchange is invalid
            
        Example:
            >>> repo = StockRepository()
            >>> stock = repo.find_by_ticker(Ticker("SBIN"), Exchange.NSE)
            >>> stock.company_name if stock else "Not found"
        """
        pass
    
    @abstractmethod
    def find_all(self) -> List[Stock]:
        """Find all stocks.
        
        Returns:
            List of all Stock entities
            
        Note:
            - May return empty list if no stocks exist
            - Order of results is not guaranteed (use sorting in service layer)
            
        Example:
            >>> repo = StockRepository()
            >>> all_stocks = repo.find_all()
            >>> len(all_stocks)
        """
        pass
    
    @abstractmethod
    def exists(self, ticker: Ticker, exchange: Exchange) -> bool:
        """Check if a stock exists.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            True if stock exists, False otherwise
            
        Raises:
            ValueError: If ticker or exchange is invalid
            
        Example:
            >>> repo = StockRepository()
            >>> has_sbin = repo.exists(Ticker("SBIN"), Exchange.NSE)
        """
        pass
    
    @abstractmethod
    def save(self, stock: Stock) -> None:
        """Persist a stock (create or update).
        
        Args:
            stock: Stock entity to persist
            
        Raises:
            ValueError: If stock is invalid
            
        Note:
            - Idempotent: calling save twice with same stock is safe
            - Stocks are identified by StockId (Ticker + Exchange)
            
        Example:
            >>> repo = StockRepository()
            >>> stock = Stock(ticker=Ticker("TCS"), ...)
            >>> repo.save(stock)
        """
        pass
    
    @abstractmethod
    def delete(self, ticker: Ticker, exchange: Exchange) -> bool:
        """Delete a stock.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            True if stock was deleted, False if not found
            
        Raises:
            ValueError: If ticker or exchange is invalid
            
        Note:
            - This is primarily for testing/maintenance
            - Production code should avoid deleting stocks
        """
        pass
    
    @abstractmethod
    def clear(self) -> None:
        """Clear all stocks from repository.
        
        Note:
            - Only for testing purposes
            - Use with caution in production
        """
        pass
