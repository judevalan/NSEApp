# REST API Endpoint Specification

## Summary
Define and implement the `GET /api/stocks/{ticker}` REST API endpoint that provides a unified stock response including stock data, metrics, valuation, and news.

## Why
Phase 0 requires a functional REST API that serves demo data from in-memory repositories. The endpoint must handle:
- Case-insensitive ticker normalization
- Default NSE exchange
- Optional `?include` filtering
- Graceful degradation with warnings
- Sub-500ms response times

## Motivation
Phase 0 requires a functional REST API that serves demo data from in-memory repositories. The endpoint must handle:
- Case-insensitive ticker normalization
- Default NSE exchange
- Optional `?include` filtering
- Graceful degradation with warnings
- Sub-500ms response times

## Scope
### In Scope
- `GET /api/stocks/{ticker}` endpoint
- Query parameters: `exchange`, `include`
- Response schema: `StockResponse` Pydantic model
- Error handling: 404 for unknown tickers
- Partial response handling with warnings

### Out of Scope
- POST/PUT/DELETE endpoints
- Authentication/authorization
- Rate limiting
- Production data sources

## Approach
1. Create `proposal.md` (this document)
2. Create `design.md` with API design decisions
3. Create/update `rest-api-endpoint` spec with requirements
4. Create `tasks.md` with implementation checklist
5. Implement endpoint in `src/api/routes.py`
6. Add tests in `tests/integration/api/`
7. Validate and archive

## Risks
- Spec validation may fail if SHALL/MUST keywords are missing
- Performance testing requires load testing setup

## Success Criteria
- [ ] Endpoint returns 200 with all required fields
- [ ] 404 returned for unknown tickers
- [ ] `?include` filter works correctly
- [ ] Partial responses include warnings
- [ ] Response time < 500ms in demo mode