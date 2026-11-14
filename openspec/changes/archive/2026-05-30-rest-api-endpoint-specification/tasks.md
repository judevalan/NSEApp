# Tasks: REST API Endpoint Implementation

## Status: In Progress

### Phase 1: Setup & Models
- [ ] 1.1 Review existing `src/api/models.py` for StockResponse model
- [ ] 1.2 Update StockResponse model if needed to match spec
- [ ] 1.3 Ensure Pydantic models support all required fields

### Phase 2: Route Implementation
- [ ] 2.1 Review existing `src/api/routes.py`
- [ ] 2.2 Add ticker normalization (uppercase)
- [ ] 2.3 Add default exchange (NSE) handling
- [ ] 2.4 Implement `?include` query parameter parsing
- [ ] 2.5 Add StockNotFoundError → 404 mapping
- [ ] 2.6 Implement partial response with warnings
- [ ] 2.7 Add data_freshness timestamp

### Phase 3: StockQueryService Integration
- [ ] 3.1 Review existing `src/api/stock_query_service.py`
- [ ] 3.2 Ensure service supports include filtering
- [ ] 3.3 Handle MetricsNotFoundError gracefully

### Phase 4: Testing
- [ ] 4.1 Create unit tests for ticker normalization
- [ ] 4.2 Create unit tests for include filter parsing
- [ ] 4.3 Create integration tests for endpoint
- [ ] 4.4 Test 404 for unknown tickers
- [ ] 4.5 Test partial response with warnings
- [ ] 4.6 Test performance (< 500ms)

### Phase 5: Validation & Archive
- [ ] 5.1 Run openspec validate
- [ ] 5.2 Fix any validation errors
- [ ] 5.3 Run full test suite
- [ ] 5.4 Archive change

---

## Notes
- All specs already exist in main specs directory (merged from fastapi change)
- Focus is on implementation and testing