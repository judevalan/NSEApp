# Design: Fix datetime.utcnow() Deprecation

## Overview
Replace all `datetime.utcnow()` calls with `datetime.now(datetime.UTC)` across the codebase.

## Files to Modify

### Source Files (8 occurrences)
| File | Lines | Change |
|------|-------|--------|
| `src/stock_context/domain/stock.py` | 58, 154, 163 | Replace `datetime.utcnow()` |
| `src/valuation_analysis/infrastructure/yahoo_finance_adapter.py` | 148 | Replace `datetime.utcnow()` |
| `src/valuation_analysis/domain/metric_timestamp.py` | 23, 48, 65 | Replace in docstring and code |
| `src/valuation_analysis/domain/financial_metrics.py` | 38 | Replace in docstring |

### Test Files (12+ occurrences)
| File | Change |
|------|--------|
| `tests/unit/valuation_analysis/test_financial_metrics.py` | Replace in test fixtures |
| `tests/unit/valuation_analysis/test_valuation_strategy.py` | Replace in test fixtures |
| `tests/unit/valuation_analysis/test_services.py` | Replace in test fixtures |
| `tests/unit/valuation_analysis/test_fake_metrics_repository.py` | Replace in test fixtures |

## Migration Pattern

### Before
```python
from datetime import datetime

timestamp = datetime.utcnow()
```

### After
```python
from datetime import datetime, UTC

timestamp = datetime.now(UTC)
```

## Import Strategy
- Add `UTC` to existing `datetime` imports
- Use `datetime.now(UTC)` instead of `datetime.utcnow()`
- For `utcfromtimestamp`, use `datetime.fromtimestamp(ts, UTC)`

## Testing
1. Run full test suite to verify no warnings
2. Verify all timestamps are timezone-aware (UTC)
3. Check that time comparisons still work correctly