## REMOVED Requirements

### Requirement: valuation_analysis ValuationStrategy defines an abstract interface

**Reason**: Superseded by `valuation-strategy` requirement
"ValuationStrategy defines an abstract interface for assessment logic", which
specifies the current request-based `assess(request)` contract.

**Migration**: Use `valuation-strategy`.

### Requirement: valuation_analysis NormalValuationStrategy uses value-object threshold methods

**Reason**: `NormalValuationStrategy` was removed in the valuation rewrite and
replaced by `FundamentalValuationStrategy`, which uses sector-relative scoring
rather than fixed value-object thresholds.

**Migration**: Use `valuation-strategy`, `sector-benchmarking`,
`growth-adjustment`, and `valuation-weighting`.

### Requirement: valuation_analysis ValuationService accepts an optional injected strategy

**Reason**: The current `ValuationService` at `src/valuation_context/service.py`
defaults to `FundamentalValuationStrategy`; the old optional-injection contract
and package path are obsolete.

**Migration**: Use `valuation-strategy` for the strategy contract; the current
`ValuationService` in `src/valuation_context/service.py` is the application
orchestrator and defaults to `FundamentalValuationStrategy`.

### Requirement: valuation_analysis BankingStockValuationStrategy is a Phase 1 stub

**Reason**: The `NotImplementedError` stub was removed. Banking behaviour is now
expressed as a `SectorValuationProfile` rather than a strategy subclass.

**Migration**: Use `sector-benchmarking` for the financial-services profile and
`valuation-strategy` for composite dispatch.
