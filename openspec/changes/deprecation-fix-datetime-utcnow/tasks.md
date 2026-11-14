# Tasks: Fix datetime.utcnow() Deprecation

## Implementation Tasks

### Source Files
- [x] 1. Update `src/stock_context/domain/stock.py` - Replace 3 occurrences
- [x] 2. Update `src/valuation_analysis/infrastructure/yahoo_finance_adapter.py` - Replace 1 occurrence
- [x] 3. Update `src/valuation_analysis/domain/metric_timestamp.py` - Replace in docstring and code
- [x] 4. Update `src/valuation_analysis/domain/financial_metrics.py` - Update docstring

### Test Files
- [x] 5. Update `tests/unit/valuation_analysis/test_financial_metrics.py`
- [x] 6. Update `tests/unit/valuation_analysis/test_valuation_strategy.py`
- [x] 7. Update `tests/unit/valuation_analysis/test_services.py`
- [x] 8. Update `tests/unit/valuation_analysis/test_fake_metrics_repository.py`

### Validation
- [x] 9. Run `pytest` and verify zero deprecation warnings
- [x] 10. Verify all 686 tests still pass
- [x] 11. Validate OpenSpec change
- [x] 12. Archive change

**Completed**: May 31, 2026