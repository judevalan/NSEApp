"""Unit tests for StockService domain service

Tests the business logic layer between application and repository.
Uses FakeStockRepository for isolation.

Reference: spec.md:3.1 (Stock Aggregate)
"""
import pytest
from decimal import Decimal
from src.stock_context.domain.services import StockService
from src.stock_context.domain.stock import Stock
from src.stock_context.domain.ticker import Ticker
from src.stock_context.domain.exchange import Exchange
from src.stock_context.infrastructure.fake_repository import FakeStockRepository

pytestmark = pytest.mark.spec("stock-query-service")


@pytest.fixture
def repository():
    """Provide a fresh fake repository for each test."""
    return FakeStockRepository()


@pytest.fixture
def service(repository):
    """Provide a fresh service with repository for each test."""
    return StockService(repository)


@pytest.fixture
def sample_stock():
    """Create a sample stock for testing."""
    return Stock(
        ticker=Ticker("SBIN"),
        exchange=Exchange.NSE,
        company_name="State Bank of India",
        sector="Finance",
        market_cap=Decimal("50000000000")
    )


@pytest.fixture
def tech_stocks():
    """Create multiple technology stocks."""
    return [
        Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Tata Consultancy Services",
            sector="Technology",
            market_cap=Decimal("900000000000")
        ),
        Stock(
            ticker=Ticker("INFY"),
            exchange=Exchange.NSE,
            company_name="Infosys",
            sector="Technology",
            market_cap=Decimal("600000000000")
        ),
        Stock(
            ticker=Ticker("WIPRO"),
            exchange=Exchange.NSE,
            company_name="Wipro",
            sector="Technology",
            market_cap=Decimal("200000000000")
        ),
    ]


@pytest.fixture
def finance_stocks():
    """Create multiple finance stocks."""
    return [
        Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=Decimal("50000000000")
        ),
        Stock(
            ticker=Ticker("HDFC"),
            exchange=Exchange.NSE,
            company_name="HDFC Bank",
            sector="Finance",
            market_cap=Decimal("800000000000")
        ),
    ]


class TestStockServiceInitialization:
    """Test service initialization."""
    
    def test_init_with_valid_repository(self, repository):
        """Test creating service with valid repository."""
        service = StockService(repository)
        assert service is not None
    
    def test_init_with_none_repository_raises_error(self):
        """Test that None repository raises TypeError."""
        with pytest.raises(TypeError):
            StockService(None)


class TestStockServiceRegister:
    """Test registering stocks."""
    
    def test_register_single_stock(self, service, sample_stock):
        """Test registering a single stock."""
        service.register_stock(sample_stock)
        
        found = service.find_stock(sample_stock.ticker, sample_stock.exchange)
        assert found is not None
        assert found.company_name == "State Bank of India"
    
    def test_register_multiple_stocks(self, service, tech_stocks):
        """Test registering multiple stocks."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        all_stocks = service.get_all_stocks()
        assert len(all_stocks) == len(tech_stocks)
    
    def test_register_idempotent(self, service, sample_stock):
        """Test that registering same stock twice is safe."""
        service.register_stock(sample_stock)
        service.register_stock(sample_stock)
        
        assert len(service.get_all_stocks()) == 1
    
    def test_register_invalid_type_raises_error(self, service):
        """Test that registering non-Stock object raises TypeError."""
        with pytest.raises(TypeError):
            service.register_stock("not a stock")
    
    def test_register_none_raises_error(self, service):
        """Test that registering None raises TypeError."""
        with pytest.raises(TypeError):
            service.register_stock(None)


class TestStockServiceFind:
    """Test finding individual stocks."""
    
    def test_find_existing_stock(self, service, sample_stock):
        """Test finding an existing stock."""
        service.register_stock(sample_stock)
        
        found = service.find_stock(sample_stock.ticker, sample_stock.exchange)
        assert found is not None
        assert found.company_name == "State Bank of India"
        assert found.sector == "Finance"
    
    def test_find_nonexistent_stock_returns_none(self, service):
        """Test that finding non-existent stock returns None."""
        result = service.find_stock(Ticker("AAPL"), Exchange.NYSE)
        assert result is None
    
    def test_find_requires_both_ticker_and_exchange(self, service):
        """Test that finding requires both ticker and exchange."""
        stock_nse = Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=Decimal("50000000000")
        )
        stock_bse = Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.BSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=Decimal("50000000000")
        )
        
        service.register_stock(stock_nse)
        service.register_stock(stock_bse)
        
        nse_result = service.find_stock(Ticker("SBIN"), Exchange.NSE)
        bse_result = service.find_stock(Ticker("SBIN"), Exchange.BSE)
        
        assert nse_result is not None
        assert bse_result is not None
        assert nse_result.stock_id != bse_result.stock_id


class TestStockServiceGetAll:
    """Test retrieving all stocks."""
    
    def test_get_all_empty(self, service):
        """Test getting all stocks when none exist."""
        result = service.get_all_stocks()
        assert result == []
    
    def test_get_all_single_stock(self, service, sample_stock):
        """Test getting all with single stock."""
        service.register_stock(sample_stock)
        
        result = service.get_all_stocks()
        assert len(result) == 1
        assert result[0].ticker == sample_stock.ticker
    
    def test_get_all_multiple_stocks(self, service, tech_stocks):
        """Test getting all with multiple stocks."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        result = service.get_all_stocks()
        assert len(result) == len(tech_stocks)
    
    def test_get_all_returns_independent_list(self, service, sample_stock):
        """Test that returned list is independent."""
        service.register_stock(sample_stock)
        
        list1 = service.get_all_stocks()
        list2 = service.get_all_stocks()
        
        list1.append(None)
        assert len(list2) == 1


class TestStockServiceExists:
    """Test checking stock existence."""
    
    def test_exists_for_registered_stock(self, service, sample_stock):
        """Test exists returns True for registered stock."""
        service.register_stock(sample_stock)
        
        assert service.stock_exists(sample_stock.ticker, sample_stock.exchange)
    
    def test_exists_for_nonexistent_stock(self, service):
        """Test exists returns False for non-existent stock."""
        assert not service.stock_exists(Ticker("AAPL"), Exchange.NYSE)
    
    def test_exists_distinguishes_exchanges(self, service):
        """Test that exists distinguishes different exchanges."""
        stock_nse = Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=Decimal("50000000000")
        )
        
        service.register_stock(stock_nse)
        
        assert service.stock_exists(Ticker("SBIN"), Exchange.NSE)
        assert not service.stock_exists(Ticker("SBIN"), Exchange.BSE)


class TestStockServiceFindBySector:
    """Test finding stocks by sector."""
    
    def test_find_by_sector_multiple_matches(self, service, tech_stocks):
        """Test finding multiple stocks in same sector."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        tech_result = service.find_stocks_by_sector("Technology")
        assert len(tech_result) == len(tech_stocks)
        assert all(s.sector == "Technology" for s in tech_result)
    
    def test_find_by_sector_case_insensitive(self, service, sample_stock):
        """Test that sector search is case-insensitive."""
        service.register_stock(sample_stock)
        
        result_lower = service.find_stocks_by_sector("finance")
        result_upper = service.find_stocks_by_sector("FINANCE")
        result_mixed = service.find_stocks_by_sector("Finance")
        
        assert len(result_lower) == 1
        assert len(result_upper) == 1
        assert len(result_mixed) == 1
    
    def test_find_by_sector_no_matches(self, service, sample_stock):
        """Test finding stocks with no matches."""
        service.register_stock(sample_stock)
        
        result = service.find_stocks_by_sector("Healthcare")
        assert result == []
    
    def test_find_by_sector_empty_string_raises_error(self, service):
        """Test that empty sector raises ValueError."""
        with pytest.raises(ValueError):
            service.find_stocks_by_sector("")
    
    def test_find_by_sector_whitespace_raises_error(self, service):
        """Test that whitespace-only sector raises ValueError."""
        with pytest.raises(ValueError):
            service.find_stocks_by_sector("   ")
    
    def test_find_by_sector_mixed_results(self, service, tech_stocks, finance_stocks):
        """Test finding in mixed portfolio."""
        for stock in tech_stocks + finance_stocks:
            service.register_stock(stock)
        
        tech_result = service.find_stocks_by_sector("Technology")
        finance_result = service.find_stocks_by_sector("Finance")
        
        assert len(tech_result) == 3
        assert len(finance_result) == 2


class TestStockServiceGetByExchange:
    """Test getting stocks by exchange."""
    
    def test_get_by_exchange_single_match(self, service, sample_stock):
        """Test getting stocks from single exchange."""
        service.register_stock(sample_stock)
        
        result = service.get_stocks_by_exchange(Exchange.NSE)
        assert len(result) == 1
        assert result[0].exchange == Exchange.NSE
    
    def test_get_by_exchange_multiple_matches(self, service, tech_stocks):
        """Test getting multiple stocks from exchange."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        result = service.get_stocks_by_exchange(Exchange.NSE)
        assert len(result) == len(tech_stocks)
        assert all(s.exchange == Exchange.NSE for s in result)
    
    def test_get_by_exchange_no_matches(self, service, sample_stock):
        """Test getting stocks from exchange with no stocks."""
        service.register_stock(sample_stock)
        
        result = service.get_stocks_by_exchange(Exchange.NYSE)
        assert result == []
    
    def test_get_by_exchange_invalid_type_raises_error(self, service):
        """Test that invalid exchange type raises TypeError."""
        with pytest.raises(TypeError):
            service.get_stocks_by_exchange("NSE")


class TestStockServiceFindByMarketCap:
    """Test finding stocks by market cap range."""
    
    def test_find_by_market_cap_range_matches(self, service, tech_stocks):
        """Test finding stocks within market cap range."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        result = service.find_stocks_by_market_cap_range(
            Decimal("100000000000"),    # 100 billion
            Decimal("800000000000")     # 800 billion
        )
        
        assert len(result) == 2  # INFY (600B) and WIPRO (200B)
    
    def test_find_by_market_cap_single_match(self, service, tech_stocks):
        """Test finding single stock in market cap range."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        result = service.find_stocks_by_market_cap_range(
            Decimal("850000000000"),    # 850 billion
            Decimal("950000000000")     # 950 billion
        )
        
        assert len(result) == 1  # Only TCS (900B)
        assert result[0].ticker.symbol == "TCS"
    
    def test_find_by_market_cap_no_matches(self, service, tech_stocks):
        """Test finding with no matches."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        result = service.find_stocks_by_market_cap_range(
            Decimal("1000000000000"),   # 1 trillion
            Decimal("2000000000000")    # 2 trillion
        )
        
        assert result == []
    
    def test_find_by_market_cap_inverted_range_raises_error(self, service):
        """Test that inverted range raises ValueError."""
        with pytest.raises(ValueError):
            service.find_stocks_by_market_cap_range(
                Decimal("800000000000"),
                Decimal("100000000000")
            )
    
    def test_find_by_market_cap_negative_raises_error(self, service):
        """Test that negative market cap raises ValueError."""
        with pytest.raises(ValueError):
            service.find_stocks_by_market_cap_range(
                Decimal("-100000000000"),
                Decimal("100000000000")
            )
    
    def test_find_by_market_cap_inclusive_boundaries(self, service, tech_stocks):
        """Test that range boundaries are inclusive."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        # Exact boundaries
        result = service.find_stocks_by_market_cap_range(
            Decimal("200000000000"),    # WIPRO exact min
            Decimal("600000000000")     # INFY exact max
        )
        
        assert len(result) == 2
        tickers = {s.ticker.symbol for s in result}
        assert "WIPRO" in tickers
        assert "INFY" in tickers


class TestStockServiceDeregister:
    """Test removing stocks."""
    
    def test_deregister_existing_stock(self, service, sample_stock):
        """Test deregistering an existing stock."""
        service.register_stock(sample_stock)
        
        removed = service.deregister_stock(sample_stock.ticker, sample_stock.exchange)
        assert removed is True
        
        found = service.find_stock(sample_stock.ticker, sample_stock.exchange)
        assert found is None
    
    def test_deregister_nonexistent_stock(self, service):
        """Test deregistering non-existent stock returns False."""
        removed = service.deregister_stock(Ticker("AAPL"), Exchange.NYSE)
        assert removed is False
    
    def test_deregister_only_affects_target(self, service, tech_stocks):
        """Test that deregister only removes target stock."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        service.deregister_stock(Ticker("TCS"), Exchange.NSE)
        
        result = service.get_all_stocks()
        assert len(result) == len(tech_stocks) - 1
        assert all(s.ticker.symbol != "TCS" for s in result)


class TestStockServiceReset:
    """Test clearing all stocks."""
    
    def test_reset_empty_repository(self, service):
        """Test resetting already empty repository."""
        service.reset_stocks()
        assert len(service.get_all_stocks()) == 0
    
    def test_reset_removes_all_stocks(self, service, tech_stocks):
        """Test that reset removes all stocks."""
        for stock in tech_stocks:
            service.register_stock(stock)
        
        assert len(service.get_all_stocks()) > 0
        service.reset_stocks()
        assert len(service.get_all_stocks()) == 0
    
    def test_reset_complete_removal(self, service, tech_stocks, finance_stocks):
        """Test complete removal of all stocks."""
        for stock in tech_stocks + finance_stocks:
            service.register_stock(stock)
        
        service.reset_stocks()
        
        for stock in tech_stocks + finance_stocks:
            assert not service.stock_exists(stock.ticker, stock.exchange)
