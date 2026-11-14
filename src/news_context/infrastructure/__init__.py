"""News Context infrastructure implementations."""

from .fake_repository import FakeNewsRepository
from .mongo_repository import MongoNewsRepository
from .yahoo_finance_repository import YahooFinanceNewsRepository

__all__ = ["FakeNewsRepository", "MongoNewsRepository", "YahooFinanceNewsRepository"]