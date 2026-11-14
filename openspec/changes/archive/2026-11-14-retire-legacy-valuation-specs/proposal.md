# Retire Legacy Valuation-Analysis Specifications

## Summary

Remove the four `valuation-analysis-*` capabilities that describe the
pre-rewrite architecture, and add a small `valuation-context-errors` capability
for the exception hierarchy that actually exists today.

## Why

The September 2026 valuation rewrite (`2026-09-27-valuation-model-v2`) replaced
`src/valuation_analysis/` with `src/valuation_context/`. The old capability
specs were never retired, so they still assert behaviour for classes that no
longer exist:

| Removed class | Current replacement |
|---|---|
| `YahooFinanceAdapter` | `YahooFinanceClient` (`yahoo-finance-acl`) |
| `InfluxDBMetricsRepository` | not implemented; stub removed |
| `MongoMetricsRepository` | not present in the current context |
| `FakeMetricsRepository` | `InMemoryMetricsRepository` (`metrics-repository`) |
| `NormalValuationStrategy` | `FundamentalValuationStrategy` (`valuation-strategy`) |
| `BankingStockValuationStrategy` | `SectorValuationProfile` data (`sector-benchmarking`) |

Keeping these specs means a strict reader cannot tell which specification is
authoritative, and requirement coverage is overstated. Their still-valid
behaviour is already specified by `yahoo-finance-acl`, `metrics-cache`,
`metrics-repository`, `valuation-strategy`, `valuation-assessment`, and
`sector-benchmarking`.

The only behaviour with no current home is the exception hierarchy, which is
added here as `valuation-context-errors`.

## What Changes

- REMOVE all 16 requirements from:
  - `valuation-analysis-exceptions`
  - `valuation-analysis-infrastructure`
  - `valuation-analysis-repository-tests`
  - `valuation-analysis-strategy`
- ADD `valuation-context-errors` with the three exceptions defined in
  `src/valuation_context/domain/exceptions.py`.

## Scope

### In Scope
- Spec text only; no application code changes
- Removing dead capabilities and adding the missing exception capability

### Out of Scope
- Rewriting historical archives (they keep the old text)
- Any change to `api-dependency-injection`, which intentionally mentions
  `valuation_analysis` in a "MUST NOT import" requirement

## Risks

- **Loss of history**: mitigated by the archived copy of this change, which
  retains every removed requirement verbatim, in addition to the
  `pre-governance-baseline` tag.
- **Over-removal**: each removed requirement is mapped to a current owner in
  this proposal and in the per-requirement migration note.

## Execution Note (2026-11-14)

The OpenSpec 1.3.1 archive command refuses to merge a delta set that leaves a
capability with zero requirements ("Spec must have at least one requirement").
Because retiring these capabilities is the whole point of the change, the four
capability directories were removed and `valuation-context-errors` was created
directly in `openspec/specs/`; the change was then archived with `--skip-specs`.

The delta files in this archived change remain the authoritative audit trail for
what was removed and why. This is the documented exception to the normal merge
path; partially-removed capabilities still use `openspec archive` without flags.

## Success Criteria

- [ ] `openspec list --specs` shows no `valuation-analysis-*` capability
- [ ] 27 capabilities remain, all valid under `--strict`
- [ ] Zero references to removed class names in `openspec/specs`
- [ ] `valuation-context-errors` is specified and strict-valid
