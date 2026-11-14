# Fix datetime.utcnow() Deprecation Warnings

## Summary
Replace all deprecated `datetime.utcnow()` calls with `datetime.now(datetime.UTC)` to eliminate 352 deprecation warnings and ensure Python 3.14+ compatibility.

## Why
Python 3.12 deprecated `datetime.utcnow()` and `datetime.utcfromtimestamp()`. They will be removed in Python 3.14. The NSEApp codebase has 352 deprecation warnings that must be fixed before upgrading to Python 3.14.

## Motivation
- Python 3.12+: `datetime.utcnow()` emits `DeprecationWarning`
- Python 3.14: `datetime.utcnow()` will be removed
- All 686 tests currently emit 352 deprecation warnings
- Clean test output is required for CI/CD pipelines

## What Changes
- Replace all `datetime.utcnow()` with `datetime.now(UTC)` in source files
- Replace all `datetime.utcnow()` with `datetime.now(UTC)` in test files
- Update imports to include `UTC` from datetime module
- Verify zero deprecation warnings after migration

## Scope
### In Scope
- Replace `datetime.utcnow()` with `datetime.now(datetime.UTC)` in all Python files
- Replace `datetime.utcfromtimestamp()` with `datetime.fromtimestamp(ts, UTC)` where applicable
- Update imports to include `datetime` and `UTC` from datetime module
- Verify all tests pass without deprecation warnings

### Out of Scope
- Other deprecation warnings (if any)
- Performance optimizations
- API changes

## Approach
1. Create `proposal.md` (this document)
2. Create `design.md` with migration strategy
3. Create/update `deprecation-fix` spec with requirements
4. Create `tasks.md` with implementation checklist
5. Run grep_search to find all `datetime.utcnow()` usages
6. Replace all occurrences with `datetime.now(UTC)`
7. Update imports as needed
8. Run tests to verify no warnings
9. Validate and archive

## Risks
- Some files may use `datetime.utcnow()` in ways that require careful handling
- Import changes may affect other datetime functionality

## Success Criteria
- [x] Zero `datetime.utcnow()` occurrences in codebase
- [x] Zero deprecation warnings in test run
- [x] All 686 tests pass
- [x] No functional changes to application behavior

## Outcome

Completed and verified on 2026-11-14.

- Zero `utcnow` / `utcfromtimestamp` occurrences remain under `src/` and `tests/`.
- The full suite (now 1,335 tests after subsequent features) passes with no deprecation warnings.
- Regression protection has been added in `pytest.ini` (`filterwarnings = error::DeprecationWarning:src\..*`), so reintroducing the pattern fails the suite.

**Archive decision**: this change is archived with `--skip-specs`. The `datetime-migration` delta describes a one-time migration rather than an ongoing capability, so it is deliberately not merged into `openspec/specs`. The behavioural guarantee is enforced by the pytest warning filter instead.

**Note on historical paths**: the task list below names `src/valuation_analysis/...` modules that were renamed to `src/valuation_context/...` in the September 2026 valuation rewrite. The paths are retained as written at the time of the change.