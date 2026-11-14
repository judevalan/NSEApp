## REMOVED Requirements

### Requirement: ValuationAnalysisError is the base exception for the valuation_analysis context

**Reason**: The exception base class was renamed to `ValuationContextError` when
`src/valuation_analysis/` became `src/valuation_context/`. The old name no
longer exists in the codebase.

**Migration**: Use `ValuationContextError` from
`src/valuation_context/domain/exceptions.py`; see the `valuation-context-errors`
capability.

### Requirement: MetricsFetchError carries ticker and reason attributes

**Reason**: Superseded by the `valuation-context-errors` capability, which
specifies the current `MetricsFetchError` against
`src/valuation_context/domain/exceptions.py`. This entry named the old package
path and duplicated the behaviour.

**Migration**: Use the `valuation-context-errors` requirement
"`MetricsFetchError` carries ticker and reason attributes".
