"""Domain services for Stock Information context

Domain services orchestrate business logic across domain objects and repositories.
They implement use cases that don't naturally belong to a single entity.

Reference: spec.md:3.1 (Stock Aggregate)
Reference: plan.md:2.1 (Stock Information Context)
"""
from typing import TYPE_CHECKING, List, Optional
from decimal import Decimal
from .stock import Stock
from .ticker import Ticker
from .exchange import Exchange
from .stock_id import StockId

if TYPE_CHECKING:
    # Annotation-only. StockRepository is the persistence port in
    # src/stock_context/repository.py, which sits outside the domain package and
    # imports back into it. Importing it here at runtime would invert the
    # layering, so the dependency is declared for static analysis only and the
    # service keeps accepting whatever concrete repository it is handed. As in
    # the background jobs, get_type_hints() cannot resolve it at runtime.
    from src.stock_context.repository import StockRepository


class StockService:
    """Domain service for stock management and querying.
    
    Orchestrates operations across Stock aggregate and repository.
    Implements business logic that spans multiple stocks or requires
    repository coordination.
    
    Example:
        >>> from src.stock_context.infrastructure.fake_repository import FakeStockRepository
        >>> repo = FakeStockRepository()
        >>> service = StockService(repo)
        >>> stock = Stock(Ticker("TCS"), Exchange.NSE, "TCS", "IT", 900_000_000_000)
        >>> service.register_stock(stock)
        >>> found = service.find_stock(Ticker("TCS"), Exchange.NSE)
        >>> found.company_name
        'TCS'
    """
    
    def __init__(self, repository: 'StockRepository') -> None:
        """Initialize service with repository.
        
        Args:
            repository: Repository for stock persistence
            
        Raises:
            TypeError: If repository is None
        """
        if repository is None:
            raise TypeError("repository cannot be None")
        self._repository = repository
    
    def register_stock(self, stock: Stock) -> None:
        """Register a new stock in the system.
        
        Validates stock exists and persists it to repository.
        
        Business Rules:
        - Stock must be valid (enforced by Stock constructor)
        - Idempotent: registering same stock twice is safe
        - Overwrites existing stock with same StockId
        
        Args:
            stock: Stock aggregate to register
            
        Raises:
            TypeError: If stock is not a Stock instance
            ValueError: If stock is invalid
            
        Example:
            >>> stock = Stock(Ticker("INFY"), Exchange.NSE, "Infosys", "IT", 600_000_000_000)
            >>> service.register_stock(stock)
        """
        if not isinstance(stock, Stock):
            raise TypeError(f"stock must be Stock instance, not {type(stock).__name__}")
        
        self._repository.save(stock)
    
    def find_stock(self, ticker: Ticker, exchange: Exchange) -> Optional[Stock]:
        """Find a stock by ticker and exchange.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            Stock if found, None otherwise
            
        Raises:
            ValueError: If ticker or exchange is invalid
            
        Example:
            >>> stock = service.find_stock(Ticker("SBIN"), Exchange.NSE)
            >>> if stock:
            ...     print(f"Found: {stock.company_name}")
        """
        return self._repository.find_by_ticker(ticker, exchange)
    
    def get_all_stocks(self) -> List[Stock]:
        """Retrieve all stocks from the system.
        
        Returns:
            List of all registered stocks; empty list if none exist
            
        Note:
            - Results may be unsorted; apply sorting in application layer
            - Returns independent list; modifications don't affect repository
            
        Example:
            >>> all_stocks = service.get_all_stocks()
            >>> count = len(all_stocks)
        """
        return self._repository.find_all()
    
    def stock_exists(self, ticker: Ticker, exchange: Exchange) -> bool:
        """Check if a stock is registered.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            True if stock exists, False otherwise
            
        Raises:
            ValueError: If ticker or exchange is invalid
            
        Example:
            >>> if service.stock_exists(Ticker("SBIN"), Exchange.NSE):
            ...     print("SBIN is listed on NSE")
        """
        return self._repository.exists(ticker, exchange)
    
    def find_stocks_by_sector(self, sector: str) -> List[Stock]:
        """Find all stocks in a given sector.
        
        Args:
            sector: Sector name (e.g., "Technology", "Finance")
            
        Returns:
            List of stocks in sector; empty if none match
            
        Raises:
            ValueError: If sector is empty string
            
        Example:
            >>> tech_stocks = service.find_stocks_by_sector("Technology")
            >>> [s.ticker for s in tech_stocks]
        """
        if not isinstance(sector, str) or not sector.strip():
            raise ValueError("sector must be non-empty string")
        
        all_stocks = self._repository.find_all()
        return [s for s in all_stocks if s.sector.lower() == sector.lower()]
    
    def get_stocks_by_exchange(self, exchange: Exchange) -> List[Stock]:
        """Find all stocks listed on a given exchange.
        
        Args:
            exchange: Stock exchange
            
        Returns:
            List of stocks on exchange; empty if none
            
        Raises:
            TypeError: If exchange is not an Exchange instance
            
        Example:
            >>> nse_stocks = service.get_stocks_by_exchange(Exchange.NSE)
            >>> len(nse_stocks)
        """
        if not isinstance(exchange, Exchange):
            raise TypeError(f"exchange must be Exchange instance, not {type(exchange).__name__}")
        
        all_stocks = self._repository.find_all()
        return [s for s in all_stocks if s.exchange == exchange]
    
    def find_stocks_by_market_cap_range(
        self,
        min_market_cap: Decimal,
        max_market_cap: Decimal
    ) -> List[Stock]:
        """Find stocks within a market cap range (in INR).
        
        Args:
            min_market_cap: Minimum market cap (inclusive)
            max_market_cap: Maximum market cap (inclusive)
            
        Returns:
            List of stocks within range; empty if none match
            
        Raises:
            ValueError: If range is invalid (min > max)
            TypeError: If amounts are not numeric
            
        Example:
            >>> large_cap = service.find_stocks_by_market_cap_range(
            ...     Decimal("1000000000"),    # 1 billion INR
            ...     Decimal("1000000000000")  # 1 trillion INR
            ... )
            >>> len(large_cap)
        """
        min_cap = Decimal(str(min_market_cap))
        max_cap = Decimal(str(max_market_cap))
        
        if min_cap > max_cap:
            raise ValueError(f"min_market_cap ({min_cap}) cannot exceed max_market_cap ({max_cap})")
        
        if min_cap < 0:
            raise ValueError(f"market cap cannot be negative, got {min_cap}")
        
        all_stocks = self._repository.find_all()
        return [
            s for s in all_stocks
            if min_cap <= s.market_cap <= max_cap
        ]
    
    def deregister_stock(self, ticker: Ticker, exchange: Exchange) -> bool:
        """Remove a stock from the system.
        
        Args:
            ticker: Stock ticker symbol
            exchange: Stock exchange
            
        Returns:
            True if stock was removed, False if not found
            
        Raises:
            ValueError: If ticker or exchange is invalid
            
        Note:
            - This is primarily for testing/maintenance
            - Production code should avoid deleting stocks
            
        Example:
            >>> removed = service.deregister_stock(Ticker("OLD"), Exchange.NSE)
        """
        return self._repository.delete(ticker, exchange)
    
    def reset_stocks(self) -> None:
        """Clear all stocks from the system.
        
        Note:
            - Only for testing purposes
            - Use with extreme caution; removes all data
            
        Example:
            >>> service.reset_stocks()  # All stocks removed
        """
        self._repository.clear()
