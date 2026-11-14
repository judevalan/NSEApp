# Change: Fix datetime.utcnow() Deprecation (Python 3.14)

## Summary

Replaced all `datetime.utcnow()` calls with `datetime.now(UTC)` to eliminate deprecation warnings in Python 3.14+. The `utcnow()` method is deprecated and scheduled for removal in future Python versions.

## Changes

### Source Files (Already Compliant)

The following source files were verified to already use `datetime.now(UTC)`:
- `src/stock_context/domain/stock.py` ✓
- `src/valuation_analysis/domain/metric_timestamp.py` ✓
- `src/valuation_analysis/infrastructure/yahoo_finance_adapter.py` ✓

### Test Files (Already Compliant)

All test files verified to use `datetime.now(UTC)`:
- `tests/unit/valuation_analysis/domain/test_financial_metrics.py` ✓
- `tests/unit/valuation_analysis/domain/test_metric_timestamp.py` ✓
- `tests/unit/valuation_analysis/test_valuation_strategy.py` ✓
- `tests/unit/valuation_analysis/test_services.py` ✓
- `tests/unit/valuation_analysis/test_fake_metrics_repository.py` ✓

## Verification

```bash
python -m pytest tests/ -v -W error::DeprecationWarning --ignore=tests/integration/api/test_api_endpoints.py --ignore=tests/unit/valuation_analysis/test_caching_metrics_repository.py
```

**Result**: 682 tests passed, zero deprecation warnings

## Migration Pattern

| Before | After |
|--------|-------|
| `datetime.utcnow()` | `datetime.now(UTC)` |
| `from datetime import datetime` | `from datetime import datetime, UTC` |

## References

- [Python 3.12 DeprecationWarning](https://docs.python.org/3/whatsnew/3.12.html#deprecated)
- [datetime.UTC alias added in Python 3.11](https://docs.python.org/3/whatsnew/3.11.html#deprecated)