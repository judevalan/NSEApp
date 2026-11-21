"""Unit tests for StockRepository interface

Reference: nseapp-test-strategy.md (Repository pattern tests)
"""
import pytest
from src.stock_context.infrastructure.fake_repository import FakeStockRepository
from src.stock_context.domain.stock import Stock
from src.stock_context.domain.ticker import Ticker
from src.stock_context.domain.exchange import Exchange

pytestmark = pytest.mark.spec("stock-repository")


@pytest.fixture
def repository():
    """Provide a fresh fake repository for each test."""
    return FakeStockRepository()


@pytest.fixture
def sample_stock():
    """Create a sample stock for testing."""
    return Stock(
        ticker=Ticker("SBIN"),
        exchange=Exchange.NSE,
        company_name="State Bank of India",
        sector="Finance",
        market_cap=50_000_000_000
    )


@pytest.fixture
def multiple_stocks():
    """Create multiple stocks for testing."""
    return [
        Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.NSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=50_000_000_000
        ),
        Stock(
            ticker=Ticker("INFY"),
            exchange=Exchange.NSE,
            company_name="Infosys",
            sector="Technology",
            market_cap=600_000_000_000
        ),
        Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="Tata Consultancy Services",
            sector="Technology",
            market_cap=900_000_000_000
        ),
        Stock(
            ticker=Ticker("SBIN"),
            exchange=Exchange.BSE,
            company_name="State Bank of India",
            sector="Finance",
            market_cap=50_000_000_000
        ),
    ]


class TestStockRepositorySave:
    """Test saving stocks to repository."""
    
    def test_save_single_stock(self, repository, sample_stock):
        """Test saving a single stock."""
        repository.save(sample_stock)
        assert repository.exists(sample_stock.ticker, sample_stock.exchange)
    
    def test_save_multiple_stocks(self, repository, multiple_stocks):
        """Test saving multiple stocks."""
        for stock in multiple_stocks:
            repository.save(stock)
        
        assert len(repository.find_all()) == len(multiple_stocks)
    
    def test_save_idempotent(self, repository, sample_stock):
        """Test that saving same stock twice is safe."""
        repository.save(sample_stock)
        repository.save(sample_stock)
        
        # Should still have only one stock
        assert len(repository.find_all()) == 1


class TestStockRepositoryFindByTicker:
    """Test finding stocks by ticker."""
    
    def test_find_existing_stock(self, repository, sample_stock):
        """Test finding an existing stock."""
        repository.save(sample_stock)
        found = repository.find_by_ticker(sample_stock.ticker, sample_stock.exchange)
        
        assert found is not None
        assert found.company_name == "State Bank of India"
        assert found.ticker == sample_stock.ticker
    
    def test_find_nonexistent_stock_returns_none(self, repository):
        """Test that finding non-existent stock returns None."""
        result = repository.find_by_ticker(Ticker("AAPL"), Exchange.NSE)
        assert result is None
    
    def test_find_stock_requires_both_ticker_and_exchange(self, repository, multiple_stocks):
        """Test that ticker alone is not enough - need exchange too."""
        for stock in multiple_stocks:
            repository.save(stock)
        
        # SBIN exists on both NSE and BSE
        sbin_nse = repository.find_by_ticker(Ticker("SBIN"), Exchange.NSE)
        sbin_bse = repository.find_by_ticker(Ticker("SBIN"), Exchange.BSE)
        
        assert sbin_nse is not None
        assert sbin_bse is not None
        assert sbin_nse.stock_id != sbin_bse.stock_id


class TestStockRepositoryFindAll:
    """Test finding all stocks."""
    
    def test_find_all_empty_repository(self, repository):
        """Test finding all stocks in empty repository."""
        stocks = repository.find_all()
        assert stocks == []
        assert len(stocks) == 0
    
    def test_find_all_single_stock(self, repository, sample_stock):
        """Test finding all with single stock."""
        repository.save(sample_stock)
        stocks = repository.find_all()
        
        assert len(stocks) == 1
        assert stocks[0].ticker == sample_stock.ticker
    
    def test_find_all_multiple_stocks(self, repository, multiple_stocks):
        """Test finding all with multiple stocks."""
        for stock in multiple_stocks:
            repository.save(stock)
        
        stocks = repository.find_all()
        assert len(stocks) == len(multiple_stocks)
    
    def test_find_all_returns_list_copy(self, repository, sample_stock):
        """Test that find_all returns independent list."""
        repository.save(sample_stock)
        stocks1 = repository.find_all()
        stocks2 = repository.find_all()
        
        # Modifying one list shouldn't affect the other
        stocks1.append(None)
        assert len(stocks2) == 1


class TestStockRepositoryExists:
    """Test checking stock existence."""
    
    def test_exists_for_saved_stock(self, repository, sample_stock):
        """Test that exists returns True for saved stock."""
        repository.save(sample_stock)
        assert repository.exists(sample_stock.ticker, sample_stock.exchange)
    
    def test_exists_for_nonexistent_stock(self, repository):
        """Test that exists returns False for non-existent stock."""
        assert not repository.exists(Ticker("AAPL"), Exchange.NSE)
    
    def test_exists_distinguishes_exchanges(self, repository, multiple_stocks):
        """Test that exists distinguishes between same ticker on different exchanges."""
        for stock in multiple_stocks:
            repository.save(stock)
        
        # SBIN exists on NSE and BSE
        assert repository.exists(Ticker("SBIN"), Exchange.NSE)
        assert repository.exists(Ticker("SBIN"), Exchange.BSE)
        
        # But not on NYSE
        assert not repository.exists(Ticker("SBIN"), Exchange.NYSE)


class TestStockRepositoryDelete:
    """Test deleting stocks from repository."""
    
    def test_delete_existing_stock(self, repository, sample_stock):
        """Test deleting an existing stock."""
        repository.save(sample_stock)
        deleted = repository.delete(sample_stock.ticker, sample_stock.exchange)
        
        assert deleted is True
        assert not repository.exists(sample_stock.ticker, sample_stock.exchange)
    
    def test_delete_nonexistent_stock_returns_false(self, repository):
        """Test that deleting non-existent stock returns False."""
        deleted = repository.delete(Ticker("AAPL"), Exchange.NSE)
        assert deleted is False
    
    def test_delete_only_affected_stock(self, repository, multiple_stocks):
        """Test that delete only removes the specified stock."""
        for stock in multiple_stocks:
            repository.save(stock)
        
        # Delete SBIN@NSE
        repository.delete(Ticker("SBIN"), Exchange.NSE)
        
        # Other stocks should still exist
        assert repository.exists(Ticker("INFY"), Exchange.NSE)
        assert repository.exists(Ticker("TCS"), Exchange.NSE)
        assert repository.exists(Ticker("SBIN"), Exchange.BSE)
        
        # Only SBIN@NSE should be gone
        assert not repository.exists(Ticker("SBIN"), Exchange.NSE)


class TestStockRepositoryClear:
    """Test clearing repository."""
    
    def test_clear_empty_repository(self, repository):
        """Test clearing an already empty repository."""
        repository.clear()
        assert len(repository.find_all()) == 0
    
    def test_clear_removes_all_stocks(self, repository, multiple_stocks):
        """Test that clear removes all stocks."""
        for stock in multiple_stocks:
            repository.save(stock)
        
        assert len(repository.find_all()) > 0
        repository.clear()
        assert len(repository.find_all()) == 0
    
    def test_clear_is_complete(self, repository, multiple_stocks):
        """Test that clear removes all stocks completely."""
        for stock in multiple_stocks:
            repository.save(stock)
        
        repository.clear()
        
        # Verify no stock exists
        for stock in multiple_stocks:
            assert not repository.exists(stock.ticker, stock.exchange)


class TestStockRepositoryDataIntegrity:
    """Test data integrity and immutability."""
    
    def test_retrieved_stock_is_independent(self, repository, sample_stock):
        """Test that retrieved stocks don't affect stored state."""
        repository.save(sample_stock)
        retrieved = repository.find_by_ticker(sample_stock.ticker, sample_stock.exchange)
        
        # Stock should be immutable (can't modify properties)
        # Trying to modify should raise AttributeError
        with pytest.raises(AttributeError):
            retrieved.company_name = "Modified"
    
    def test_find_all_contains_expected_stocks(self, repository, multiple_stocks):
        """Test that find_all returns exactly the saved stocks."""
        for stock in multiple_stocks:
            repository.save(stock)
        
        all_stocks = repository.find_all()
        
        # Check all saved stocks are in results
        for saved_stock in multiple_stocks:
            assert any(
                s.stock_id == saved_stock.stock_id
                for s in all_stocks
            )


class TestStockRepositoryEdgeCases:
    """Test edge cases and error conditions."""
    
    def test_save_stock_with_same_ticker_different_exchange(self, repository):
        """Test saving same ticker on different exchanges."""
        stock_nse = Stock(
            ticker=Ticker("INFY"),
            exchange=Exchange.NSE,
            company_name="Infosys",
            sector="Technology",
            market_cap=600_000_000_000
        )
        stock_nyse = Stock(
            ticker=Ticker("INFY"),
            exchange=Exchange.NYSE,
            company_name="Infosys",
            sector="Technology",
            market_cap=600_000_000_000
        )
        
        repository.save(stock_nse)
        repository.save(stock_nyse)
        
        assert repository.exists(Ticker("INFY"), Exchange.NSE)
        assert repository.exists(Ticker("INFY"), Exchange.NYSE)
        assert len(repository.find_all()) == 2
    
    def test_repository_isolation(self):
        """Test that multiple repository instances are independent."""
        repo1 = FakeStockRepository()
        repo2 = FakeStockRepository()
        
        stock = Stock(
            ticker=Ticker("TCS"),
            exchange=Exchange.NSE,
            company_name="TCS",
            sector="IT",
            market_cap=900_000_000_000
        )
        
        repo1.save(stock)
        
        assert repo1.exists(Ticker("TCS"), Exchange.NSE)
        assert not repo2.exists(Ticker("TCS"), Exchange.NSE)
