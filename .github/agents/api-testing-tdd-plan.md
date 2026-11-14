# TDD Agent Specification: API Routes Testing

## Summary
Agent-based testing approach to achieve comprehensive API route coverage using Test-Driven Development methodology.

## Current Coverage Analysis

| Module | Coverage | Missing Lines | Priority |
|--------|----------|---------------|----------|
| `src/api/dependencies.py` | 36% | 28/44 | HIGH |
| `src/api/demo_data.py` | 0% | 4/4 | LOW |
| `src/api/health.py` | 75% | 9/36 | MEDIUM |
| `src/api/routes.py` | 97% | 1/32 | LOW |
| `src/api/stock_query_service.py` | 98% | 1/59 | LOW |
| **TOTAL** | **79%** | **43/202** | - |

## TDD Agent Workflow

### Phase 1: Red (Write Failing Tests)
1. Identify untested code paths
2. Write tests that define expected behavior
3. Tests MUST fail before implementation

### Phase 2: Green (Make Tests Pass)
1. Implement minimal code to satisfy tests
2. No premature optimization
3. Keep tests as documentation

### Phase 3: Refactor
1. Improve code structure
2. Maintain test coverage
3. Ensure all tests still pass

## Test Categories for API Routes

### 1. Route Parameter Validation
- [ ] Empty ticker handling
- [ ] Very long ticker strings
- [ ] Special characters in ticker
- [ ] Exchange case normalization
- [ ] Invalid exchange values

### 2. Query Parameter Edge Cases
- [ ] Empty `include` parameter
- [ ] Whitespace in `include` values
- [ ] Invalid field names in `include`
- [ ] Duplicate fields in `include`

### 3. Response Format Tests
- [ ] Null metrics handling
- [ ] Null valuation handling
- [ ] Empty news array
- [ ] Warning array variations

### 4. Error Response Tests
- [ ] 404 StockNotFoundError response format
- [ ] 400 ValueError response format
- [ ] 503 generic exception response format
- [ ] HTTPException detail format

### 5. Health Endpoint Tests
- [ ] All dependencies green → 200
- [ ] One yellow → 503 with yellow status
- [ ] One red → 503 with red status
- [ ] Multiple red → 503 with red status
- [ ] Response body structure validation

## Missing Test Cases

### dependencies.py (28 lines missing)
```python
# Test: get_stock_repository() in demo mode
# Test: get_stock_repository() in live mode  
# Test: get_valuation_service() seeds demo data
# Test: get_news_repository() returns FakeNewsRepository
# Test: get_stock_query_service() creates service with dependencies
```

### demo_data.py (4 lines missing)
```python
# Test: DEMO_STOCKS contains expected stocks
# Test: DEMO_METRICS structure
```

### health.py (9 lines missing)
```python
# Test: check_mongodb() success path
# Test: check_mongodb() failure path
# Test: check_influxdb() success/failure
# Test: check_redis() success/failure
# Test: check_yahoo_finance() HTTP 200
# Test: check_yahoo_finance() HTTP non-200
# Test: check_yahoo_finance() exception
```

### routes.py (1 line missing)
```python
# Edge case: Line 83 - likely exception handling path
```

### stock_query_service.py (1 line missing)
```python
# Edge case: Line 108 - likely some null check
```

## Implementation Plan

1. **Create test file**: `tests/unit/api/test_api_coverage_gaps.py`
2. **Add tests for dependencies.py** - Mock environment variables
3. **Add tests for demo_data.py** - Verify demo data structure
4. **Add tests for health.py** - Mock external HTTP calls
5. **Add edge case tests for routes.py**
6. **Run coverage and verify 90%+ target**

## Success Criteria
- API routes coverage: **90%+** (from 79%)
- All new tests pass
- No regression in existing tests