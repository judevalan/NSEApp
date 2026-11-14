# Capability: rest-api-endpoint

## ADDED Requirements

### Requirement: GET /api/tickers returns popular NSE stocks

The endpoint `GET /api/tickers` SHALL return HTTP 200 with a list of popular NSE stocks.

#### Scenario: Popular tickers list is returned

- WHEN `GET /api/tickers` is requested
- THEN the response status is `200 OK`
- THEN the JSON body contains a list of tickers, a count, and the exchange name

---

### Requirement: GET /api/tickers/search allows searching stocks

The endpoint `GET /api/tickers/search` SHALL allow searching stocks by ticker symbol or company name using a case-insensitive query parameter `q`.

#### Scenario: Searching for a stock returns suggestions

- WHEN `GET /api/tickers/search?q=SB` is requested
- THEN the response status is `200 OK`
- THEN the JSON body contains suggestions matching "SB" (e.g. SBIN)
