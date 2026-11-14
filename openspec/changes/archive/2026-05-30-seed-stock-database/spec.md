# Seed Stock Database Specification

## Purpose
Populate the stock repository with initial NSE stocks for development and testing.

## Requirements

### Requirement: Seed data service populates repository with NSE stocks

The system SHALL provide a `SeedStockService` that seeds the `StockRepository` with
a predefined list of NSE stocks when called.

#### Scenario: Seed service creates stocks in repository
- **WHEN** `SeedStockService.seed(repository)` is called
- **THEN** at least 10 NSE stocks are persisted to the repository

#### Scenario: Seed service uses Stock factory
- **WHEN** `SeedStockService.seed(repository)` is called
- **THEN** each stock is created via `StockFactory.create()` with proper domain validation

#### Scenario: Seed service is idempotent
- **WHEN** `SeedStockService.seed(repository)` is called twice
- **THEN** the second call does not duplicate stocks (uses `exists` check)

---

### Requirement: Seed data includes common NSE stocks

The seed data SHALL include at minimum:
- TCS (Tata Consultancy Services) - IT sector
- INFY (Infosys) - IT sector
- SBIN (State Bank of India) - Banking sector
- HDFCBANK (HDFC Bank) - Banking sector
- RELIANCE (Reliance Industries) - Energy/Conglomerate
- ITC (ITC Limited) - FMCG sector
- KOTAKBANK (Kotak Mahindra Bank) - Banking sector
- LT (Larsen & Toubro) - Engineering/Construction
- HINDUNILVR (Hindustan Unilever) - FMCG sector
- AXISBANK (Axis Bank) - Banking sector

#### Scenario: Seed data contains required stocks
- **WHEN** `SeedStockService.seed(repository)` is called
- **THEN** `find_by_ticker(Ticker("TCS"), Exchange.NSE)` returns a Stock
- **AND** `find_by_ticker(Ticker("SBIN"), Exchange.NSE)` returns a Stock
- **AND** `find_by_ticker(Ticker("RELIANCE"), Exchange.NSE)` returns a Stock

---

### Requirement: Seed stocks have realistic market capitalizations

Each seeded stock SHALL have a market capitalization appropriate for its size:
- Large-cap stocks (TCS, RELIANCE, HDFCBANK): > 1 trillion INR
- Mid-cap stocks (INFY, SBIN, ITC, LT, HINDUNILVR): 100B - 1T INR
- Other stocks: appropriate market cap

#### Scenario: Market caps are within expected ranges
- **WHEN** a seeded stock is retrieved
- **THEN** `stock.market_cap` is a positive Decimal value

---

### Requirement: Seed service can be run via CLI or API

The seed functionality SHALL be accessible via:
- A CLI command: `python -m src.stock_context.seed_data`
- A service method: `SeedStockService.seed(repository)`

#### Scenario: CLI seeds the database
- **WHEN** `python -m src.stock_context.seed_data` is executed
- **AND** a `FakeStockRepository` is used
- **THEN** the repository contains seeded stocks

---

## Implementation Notes

### Stock Factory Integration
Use `StockFactory.create()` to ensure proper domain validation:
```python
stock = StockFactory.create(
    ticker="TCS",
    exchange=Exchange.NSE,
    company_name="Tata Consultancy Services Limited",
    sector="IT",
    market_cap=Decimal("15_000_000_000_000"),  # 15 trillion
)
```

### Repository Interface
The seed service accepts any `StockRepository` implementation:
```python
def seed(repository: StockRepository) -> int:
    """Seed the repository with initial stocks.
    
    Returns:
        Number of stocks seeded
    """
```

### Idempotency
Before saving each stock, check if it already exists:
```python
if not repository.exists(ticker, exchange):
    repository.save(stock)
```