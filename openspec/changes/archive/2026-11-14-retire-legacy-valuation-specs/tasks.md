# Tasks: Retire Legacy Valuation-Analysis Specifications

## Specification

- [x] Remove both requirements from `valuation-analysis-exceptions`
- [x] Remove all four requirements from `valuation-analysis-infrastructure`
- [x] Remove all six requirements from `valuation-analysis-repository-tests`
- [x] Remove all four requirements from `valuation-analysis-strategy`
- [x] Add `valuation-context-errors` with three requirements and scenarios

## Archive

- [x] Validate the change strictly
- [x] Apply the removal manually (OpenSpec cannot merge a full-capability removal)
- [x] Archive with `--skip-specs`; deltas retained as the audit trail
- [x] Confirm the four capability directories are gone
- [x] Confirm 27 capabilities remain and strict validation passes

## Cleanup

- [x] Fill the four remaining `TBD` purposes in the specification set
- [x] Verify `valuation_analysis` remains only in the `api-dependency-injection`
      MUST-NOT requirement
