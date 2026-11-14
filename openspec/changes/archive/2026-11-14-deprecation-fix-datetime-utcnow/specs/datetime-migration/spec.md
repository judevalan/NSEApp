# Deprecation Fix: datetime.utcnow()

## Purpose
Fix the `datetime.utcnow()` deprecation by replacing all occurrences with `datetime.now(datetime.UTC)` to ensure Python 3.14+ compatibility and eliminate 352 deprecation warnings.

## ADDED Requirements

### Requirement: All datetime.utcnow() calls SHALL be replaced
All occurrences of `datetime.utcnow()` in the codebase SHALL be replaced with `datetime.now(datetime.UTC)`.

**Rationale**: `datetime.utcnow()` was deprecated in Python 3.12 and will be removed in Python 3.14.

#### Scenario: Source file migration
- Given a Python source file containing `datetime.utcnow()`
- When the migration is applied
- Then all `datetime.utcnow()` calls are replaced with `datetime.now(UTC)`

#### Scenario: Test file migration
- Given a Python test file containing `datetime.utcnow()`
- When the migration is applied
- Then all `datetime.utcnow()` calls are replaced with `datetime.now(UTC)`

### Requirement: All datetime.utcfromtimestamp() calls SHALL be replaced
All occurrences of `datetime.utcfromtimestamp()` in the codebase SHALL be replaced with `datetime.fromtimestamp(ts, datetime.UTC)`.

**Rationale**: `datetime.utcfromtimestamp()` was deprecated in Python 3.12 and will be removed in Python 3.14.

#### Scenario: Timestamp conversion migration
- Given a Python file containing `datetime.utcfromtimestamp(ts)`
- When the migration is applied
- Then it is replaced with `datetime.fromtimestamp(ts, UTC)`

### Requirement: Imports SHALL include UTC constant
All files using timezone-aware datetime SHALL import `UTC` from `datetime` module.

**Rationale**: `datetime.now(UTC)` requires `UTC` to be imported from `datetime`.

#### Scenario: Import addition
- Given a file with `from datetime import datetime`
- When the migration adds `UTC` support
- Then the import becomes `from datetime import datetime, UTC`

### Requirement: Test suite SHALL emit zero deprecation warnings
After the migration, running `pytest` SHALL emit zero `DeprecationWarning` messages related to `datetime.utcnow()`.

**Rationale**: Clean test output is required for CI/CD pipelines and developer experience.

#### Scenario: Test execution verification
- Given the pytest suite is run after migration
- When the tests complete
- Then no `DeprecationWarning` about `datetime.utcnow()` is emitted

### Requirement: All existing tests SHALL pass
After the migration, all 686 tests SHALL pass without any functional changes.

**Rationale**: The migration is a refactoring, not a behavior change.

#### Scenario: Test suite passes
- Given all 686 tests are executed
- When the migration is complete
- Then all tests pass with the same behavior as before