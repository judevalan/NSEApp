# Tasks

## 1. Widen the metrics contract (additive, no behaviour change)

- [x] 1.1 Add typed value objects to `src/valuation_context/domain/metrics.py`: `MarketCap`, `SharePrice`, `ShareCount`, `FreeCashFlow` (signed), `BookValuePerShare` (signed), `DividendYield`, `Beta`, `ReturnOnEquity` (signed), `ProfitMargin` (signed), `GrowthRate` (signed), `Sector`, `Industry` — all immutable, all rejecting invalid input per the `financial-metrics` delta
- [x] 1.2 Add a `PERatio.unavailable()` classmethod returning `(None, reason)`; stop treating a non-positive P/E as a `ValueError` (decision D9)
- [x] 1.3 Make `pb_ratio` and `price_to_cash_flow` explicitly optional on `FinancialMetrics`; validate each optional field's type when present
- [x] 1.4 Extend the `FinancialMetrics` constructor with `market_cap`, `sector`, `industry`, `price`, `shares_outstanding`, `free_cash_flow`, `book_value_per_share`, `dividend_yield`, `beta`, `return_on_equity`, `profit_margin`, `revenue_growth`, `earnings_growth`, each optional and each carrying an unavailable-reason when absent
- [x] 1.5 Stop substituting `Debt(0)` for missing `totalDebt` in `src/clients/yahoo_finance.py:_build_metrics`; record debt as unavailable with a reason
- [x] 1.6 Remove the `dividendYield`, `beta`, `returnOnEquity`, `profitMargins`, `revenueGrowth`, and `price` keys from the `additional` dict; keep `additional` only as passthrough
- [x] 1.7 Extract `assetProfile.industry` in `_extract_quote_values`; add it to `RawValues` and propagate it through `_build_from_quote` and `_build_from_chart`
- [x] 1.8 Add `earningsTrend` to `DEFAULT_MODULES`; extract forward EPS without back-filling trailing EPS when absent
- [x] 1.9 Build the aggregate even when P/E, P/B and P/CF are all absent, provided EPS, debt and price are present
- [x] 1.10 Update `_confidence` to score over the widened field set
- [x] 1.11 Update `tests/unit/valuation_context/test_value_objects.py` to reverse the `PERatio` non-positive assertion and cover the new value objects
- [x] 1.12 Run the full existing test suite and confirm no regression — this is the rollback checkpoint for steps 1–3

## 2. Sector profiles and peer groups

- [x] 2.1 Create `src/valuation_context/domain/sector_profile.py` with an immutable `SectorValuationProfile` (benchmarks, expected growth, cost-of-equity adjustment, signal weights, method weights, leverage benchmark, band boundaries, required-applicable signal list, `source`, `as_of`)
- [x] 2.2 Create `src/valuation_context/domain/peer_group.py` with an immutable `PeerGroup` (members, `granularity` of `industry` or `sector`, sample size) and an empty-group case
- [x] 2.3 Implement catalog-based peer resolution: industry match first, widen to sector when the industry has fewer than `min_peers` members, exclude the subject, cap at `max_peers` (decision D10)
- [x] 2.4 Add per-`(sector, industry)` TTL caching so a repeat request performs no resolution work
- [x] 2.5 Return an empty peer group (never raise) when the sector has no catalog members
- [x] 2.6 Create `src/valuation_context/infrastructure/sector_profile_registry.py` with case-insensitive sector lookup and a `DEFAULT` profile fallback
- [x] 2.7 Create `src/valuation_context/infrastructure/peer_group_resolver.py` importing the catalog from `src.catalog.ticker_seed` (not `src.api`) and peer fundamentals from `src.clients.yahoo_finance`
- [x] 2.8 Author the first `SectorValuationProfile`: a financial services profile that excludes P/CF and free-cash-flow signals from its required-applicable list, sets a balance-sheet-appropriate leverage benchmark, and cross-checks P/B against ROE
- [x] 2.9 Author a `DEFAULT` profile covering the generic multiples, and unit-test both profiles' validation and immutability

## 3. Market environment

- [x] 3.1 Resolve the risk-free rate source per the D5 open question and record the decision as a comment in `src/valuation_context/infrastructure/market_environment_provider.py`
- [x] 3.2 Create `src/valuation_context/domain/market_environment.py` with an immutable `MarketEnvironment` (risk-free rate, equity risk premium, index P/E, per-value `as_of` and `source`) and a `cost_of_equity(beta)` method implementing CAPM
- [x] 3.3 Support the unlevered-beta path when total debt is zero, recording that no relevering was required
- [x] 3.4 Apply the sector profile's cost-of-equity adjustment after CAPM
- [x] 3.5 Create `src/valuation_context/infrastructure/market_environment_provider.py` with TTL caching, refresh on expiry, stale-fallback to the last cached value, and `None` when nothing was ever resolved
- [x] 3.6 Unit-test CAPM, the unlevered path, the profile adjustment, cache hit, cache expiry, refresh failure with stale fallback, and total failure returning `None`

## 4. Relative scoring and growth adjustment

- [x] 4.1 Implement `MultipleSignal` (value, peer median, P25, P75, IQR, sample size, explicit `higher_is_better` flag) and its percentile and z-score scoring
- [x] 4.2 Implement interpolated percentiles on a sorted `Decimal` list, and the population standard deviation of the peer sample, with no `float` in the path
- [x] 4.3 Return an unavailable `MultipleSignal` when the sample size is below `min_peers`
- [x] 4.4 Return z-score 0 and percentile 50 when the IQR is zero (decision D5)
- [x] 4.5 Implement the leverage signal as `total_debt / market_capitalisation` benchmarked against the sector profile, with no absolute threshold anywhere (decision D6); return it unavailable when market cap is missing or non-positive
- [x] 4.6 Create `src/valuation_context/domain/growth.py`: justified P/E as `payout × (1 + g) / (ke - g)`, unavailable when `ke <= g`
- [x] 4.7 Fall back to the profile's default payout ratio when the actual payout is unavailable, and record that it was defaulted
- [x] 4.8 Detect and flag high-growth/high-payout inconsistency by comparing implied internal growth against the supplied growth rate
- [x] 4.9 Implement the `ROIC > WACC` gate that caps the growth premium at the sector benchmark when unmet, and caps conservatively when ROIC is unavailable (decision D4)
- [x] 4.10 Implement the PEG screen against the sector benchmark, unavailable for non-positive or zero growth, reported as an independent signal that is never summed with the justified multiple
- [x] 4.11 Implement the earnings guard that skips all earnings-dependent signals for non-positive EPS while still assessing the issuer (decision D9)
- [x] 4.12 Unit-test each formula against the numeric scenarios in the `sector-benchmarking` and `growth-adjustment` deltas

## 5. Intrinsic value

- [x] 5.1 Create `src/valuation_context/domain/intrinsic_value.py` with `DcfResult`, `GrahamNumber`, and `PeerImpliedValue` result types, all reporting unavailability rather than raising
- [x] 5.2 Implement the two-stage DCF: high growth decaying linearly to terminal over the configured horizon, then a perpetuity, discounted at the caller-supplied rate
- [x] 5.3 Return the DCF as unavailable when terminal growth is at or above the discount rate, and when free cash flow is zero or negative
- [x] 5.4 Build the DCF sensitivity grid over (discount rate × terminal growth) and derive `low` and `high` as the grid min and max
- [x] 5.5 Implement the Graham number as `sqrt(22.5 × EPS × BVPS)`, unavailable for non-positive EPS or BVPS
- [x] 5.6 Implement the peer-implied value as `peer_median_PE × forward_EPS`, flagged as relative, unavailable when forward EPS is non-positive or the peer sample is below `min_peers`
- [x] 5.7 Implement method-weight redistribution so the available weights sum to one, and the published range as the union of contributing methods' ranges
- [x] 5.8 Implement `upside_pct` as `(intrinsic_value - price) / price`, unavailable when either input is missing or non-positive
- [x] 5.9 Unit-test every numeric scenario in the `intrinsic-valuation` delta, including the `0.5 × 100 + 0.2 × 140` / `0.7` renormalisation case

## 6. Weighting, composite and the enriched assessment

- [x] 6.1 Create `src/valuation_context/domain/weighting.py` with a `Contribution` value object (signal name, raw value, normalised score, base weight, availability, effective weight, weighted contribution)
- [x] 6.2 Implement `w_eff = w_base × availability_weight` with renormalization so available effective weights sum to exactly one (decision D7)
- [x] 6.3 Report unavailable signals in `contributions` with `availability` false and a reason; exclude them from the numerator
- [x] 6.4 Implement the composite as the weight-normalised sum of effective weighted scores, bounded to `[-1, +1]`
- [x] 6.5 Implement band mapping onto the three `ValuationScore` outcomes using the sector profile's boundaries, with the upside band as fallback and no directional claim when both are unavailable
- [x] 6.6 Implement `data_coverage` as the fraction of total base weight available
- [x] 6.7 Implement confidence as coverage × agreement × `(1 - IQR/peer_median)` clamped to `[0, 1]` and rounded, with 100 unreachable while any evidence is missing
- [x] 6.8 Extend `ValuationAssessment` with `intrinsic_value`, `intrinsic_low`, `intrinsic_high`, `upside_pct`, `composite_score`, `contributions`, `method_weights`, `peer_percentiles`, `data_coverage`, `dcf_assumptions`; keep all read-only
- [x] 6.9 Guarantee `None` is used for every unavailable numeric field and that no field ever serialises `0` for "missing"
- [x] 6.10 Replace the `"P/E <v> (< <t>) + ..."` reason generator with a summary that describes relative multiples against the peer distribution, leverage as a ratio to market capitalisation, and names every skipped signal
- [x] 6.11 Keep `reason` within the 500-character limit and validate the whole contribution record is reproducible from the structured fields
- [x] 6.12 Rewrite `tests/unit/valuation_context/test_valuation_assessment.py` against the new contract

## 7. Request object and strategy

- [x] 7.1 Create `src/valuation_context/domain/valuation_request.py` bundling `metrics`, `stock_profile`, `peer_group`, and optional `market_environment` (decision D2)
- [x] 7.2 Create `src/valuation_context/domain/composite.py` with `FundamentalValuationStrategy` implementing `assess(request) -> ValuationAssessment` as a pure function
- [x] 7.3 Change the `ValuationStrategy` ABC signature to `assess(request: ValuationRequest)`, keeping it free of I/O
- [x] 7.4 Wire the sequence: resolve the sector profile, build the signals, apply the growth adjustment, compute the intrinsic value, aggregate with weighting, band, and produce the assessment
- [x] 7.5 Return an assessment even when the market environment is `None`, recording the skipped discount-rate-dependent methods
- [x] 7.6 Delete `NormalValuationStrategy` and `BankingStockValuationStrategy`
- [x] 7.7 Update `src/valuation_context/service.py` to default to `FundamentalValuationStrategy` and to pass a `ValuationRequest` through
- [x] 7.8 Rewrite `tests/unit/valuation_context/test_valuation_strategy.py` — remove the four-threshold, `passing_count / total_metrics`, and banking-stub assertions; add coverage for the profile-selected composite, the no-environment path, and the loss-making-issuer path
- [x] 7.9 Update `tests/unit/valuation_context/test_valuation_service.py` and `conftest.py` for the new signature and fixtures

## 8. Orchestration, DI and API

- [x] 8.1 Update `StockQueryService` to accept the peer group resolver and market environment provider as injected collaborators and to assemble the `ValuationRequest` (decision D2)
- [x] 8.2 Add a `StockProfile` carrying sector, industry and market capitalisation, sourced from the `Stock` aggregate and the metrics snapshot
- [x] 8.3 Degrade rather than fail: an empty peer group and a `None` market environment must both still yield an assessment
- [x] 8.4 Map the enriched assessment onto `StockQueryResult.valuation`, serialising unavailable numerics as `None`
- [x] 8.5 Add `industry` to the `stock` block of the response
- [x] 8.6 Register the peer group resolver, market environment provider, sector profile registry and `FundamentalValuationStrategy` in `src/api/dependencies.py`, constructed once and cached, imported from `src.valuation_context` only
- [x] 8.7 Extend `ValuationData` in `src/api/models.py` with the new fields plus `ContributionModel` and `DcfAssumptionsModel`
- [x] 8.8 Update `tests/unit/api/test_stock_query_service.py` and `tests/unit/api/test_routes.py` for the widened response and the injected collaborators
- [x] 8.9 Add an integration test asserting the 500ms budget holds with peer and environment resolution in the path
- [x] 8.10 Add an integration test asserting slow peer resolution returns 200 with a warning rather than blocking
- [x] 8.11 Mirror the response types in `workspace/frontend/src/types/api.ts` and render intrinsic value, upside and contributions in the valuation panel

## 9. Cleanup and verification

- [x] 9.1 Grep the whole tree for `valuation_analysis`, `NormalValuationStrategy`, `BankingStockValuationStrategy`, `domain.valuation_service`, and `domain.assessment` before deleting anything
- [x] 9.2 Delete the unreferenced `src/valuation_context/domain/valuation_service.py` and `src/valuation_context/domain/assessment.py`; confirm nothing imports them
- [x] 9.3 Confirm no domain module imports an infrastructure adapter, the `YahooFinanceClient`, or performs I/O
- [x] 9.4 Confirm no infrastructure module imports from `src.api`, and that the peer resolver imports the catalog from `src.catalog`
- [x] 9.5 Confirm no `float` arithmetic exists in the new valuation domain code paths
- [x] 9.6 Run a comparative check over a fixed set of NSE tickers spanning finance, IT and consumer sectors, confirming every ticker yields an assessment — including loss-making ones, which the previous model could not assess
- [x] 9.7 Manually spot-check composite score direction against review on the unambiguous cases
- [x] 9.8 Run the full test suite and the linter
- [x] 9.9 Mark `spec.md:3.3` and the MVP threshold table in `REFINEMENT-valuation-strategy.md` as superseded with a pointer to this change, per the open-question resolution
