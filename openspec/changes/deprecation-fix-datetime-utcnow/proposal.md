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
- [ ] Zero `datetime.utcnow()` occurrences in codebase
- [ ] Zero deprecation warnings in test run
- [ ] All 686 tests pass
- [ ] No functional changes to application behavior