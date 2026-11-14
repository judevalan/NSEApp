"""Seed stock data service

Populates the stock repository with initial NSE stocks for development and testing.

Usage:
    # As CLI script
    python -m src.stock_context.seed_data

    # As module
    from src.stock_context.seed_data import SeedStockService
    SeedStockService.seed(repository)

Reference: openspec/changes/seed-stock-database/spec.md
"""

import logging
import sys
from decimal import Decimal
from typing import List, Tuple

from .domain.exchange import Exchange
from .factory import StockFactory
from .repository import StockRepository

logger = logging.getLogger(__name__)


# Seed data: (ticker, company_name, sector, market_cap_inr)
# Note: Tickers must be 1-5 characters per Ticker validation
NSE_SEED_STOCKS: List[Tuple[str, str, str, Decimal]] = [
    # Large-cap IT
    ("TCS", "Tata Consultancy Services Limited", "IT", Decimal("15_000_000_000_000")),
    # Large-cap IT
    ("INFY", "Infosys Limited", "IT", Decimal("5_000_000_000_000")),
    # Large-cap Banking
    ("HDFC", "HDFC Bank Limited", "Banking", Decimal("12_000_000_000_000")),
    # Large-cap Energy
    ("RELI", "Reliance Industries Limited", "Energy", Decimal("18_000_000_000_000")),
    # Mid-cap FMCG
    ("ITC", "ITC Limited", "FMCG", Decimal("5_500_000_000_000")),
    # Mid-cap Banking
    ("SBIN", "State Bank of India", "Banking", Decimal("7_000_000_000_000")),
    # Mid-cap Engineering
    ("LT", "Larsen & Toubro Limited", "Engineering", Decimal("4_000_000_000_000")),
    # Mid-cap FMCG (Hindustan Unilever)
    ("HUL", "Hindustan Unilever Limited", "FMCG", Decimal("6_000_000_000_000")),
    # Mid-cap Banking
    ("KOTAK", "Kotak Mahindra Bank Limited", "Banking", Decimal("3_500_000_000_000")),
    # Mid-cap Banking
    ("AXBK", "Axis Bank Limited", "Banking", Decimal("3_000_000_000_000")),
]


class SeedStockService:
    """Service for seeding the stock repository with initial data.

    This service populates the repository with a predefined list of NSE stocks
    for development and testing purposes.

    The seed operation is idempotent — calling it multiple times will not
    duplicate stocks in the repository.
    """

    @staticmethod
    def seed(repository: StockRepository) -> int:
        """Seed the repository with initial NSE stocks.

        Args:
            repository: StockRepository to populate

        Returns:
            Number of stocks seeded (excluding already-existing stocks)
        """
        seeded_count = 0

        for ticker, company_name, sector, market_cap in NSE_SEED_STOCKS:
            try:
                # Check if stock already exists (idempotency)
                ticker_vo = StockFactory.create(
                    ticker=ticker,
                    exchange="NSE",
                    company_name=company_name,
                    sector=sector,
                    market_cap=float(market_cap),
                )

                if repository.exists(ticker_vo.stock_id.ticker, ticker_vo.stock_id.exchange):
                    logger.debug("Stock %s already exists, skipping", ticker)
                    continue

                # Create and save the stock
                stock = StockFactory.create(
                    ticker=ticker,
                    exchange="NSE",
                    company_name=company_name,
                    sector=sector,
                    market_cap=float(market_cap),
                )
                repository.save(stock)
                seeded_count += 1
                logger.info("Seeded stock: %s (%s)", ticker, company_name)

            except Exception as exc:
                logger.warning("Failed to seed stock %s: %s", ticker, exc)

        logger.info("Seed complete: %d stocks seeded", seeded_count)
        return seeded_count


def main() -> None:
    """CLI entry point for seeding stock data."""
    from .infrastructure.fake_repository import FakeStockRepository

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    # Use FakeStockRepository for CLI (can be swapped for MongoDB repo)
    repository: StockRepository = FakeStockRepository()

    print("Seeding stock database with NSE stocks...")
    count = SeedStockService.seed(repository)
    print(f"Done! Seeded {count} stocks.")

    # Print summary
    print("\nSeeded stocks:")
    for stock in repository.find_all():
        print(f"  {stock.stock_id.ticker.value}: {stock.company_name} ({stock.sector})")

    return 0 if count > 0 else 1


if __name__ == "__main__":
    sys.exit(main())