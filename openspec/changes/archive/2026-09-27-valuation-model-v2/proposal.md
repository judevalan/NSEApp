## Why

The production valuation model is a rule-based labeler, not a valuation model. `NormalValuationStrategy.assess()` applies four hardcoded absolute thresholds (P/E < 15, P/B < 1.0, P/CF < 5.0, total debt < INR 5,000,000,000) and reports `confidence = passing_count / total_count`. This produces answers that are wrong in ways that matter for NSE-listed equities:

- **The debt threshold is scale-blind.** INR 5bn is a pass/fail on absolute size, not on leverage. A INR 50cr micro-cap fails the check while a INR 5 lakh-cr mega-cap passes it. Leverage is only meaningful relative to enterprise value or market capitalisation. The dead `domain/valuation_service.py:42` already used `debt / market_cap < 0.3`; the shipped strategy discarded that.
- **The data needed for real valuation is fetched and then thrown away.** `_extract_quote_values` (`src/clients/yahoo_finance.py:381`) parses `assetProfile.sector`, `marketCap`, `freeCashflow`, `revenueGrowth`, `returnOnEquity`, `profitMargins`, `beta` and `dividendYield` — but `_build_metrics` (`yahoo_finance.py:527`) promotes only five of them into an untyped `additional` dict, and `sector`, `industry` and `marketCap` are dropped entirely. The strategy physically cannot perform a sector or peer comparison.
- **Growth is not a factor at all.** A stock compounding earnings at 25% and one at 3% trading at the same P/E receive identical assessments.
- **Loss-making companies cannot be valued.** `PERatio._validate_value` (`domain/metrics.py:53`) rejects values `<= 0`, and Yahoo returns no `trailingPE` for loss-makers, so `_build_metrics` returns `None` and the whole aggregate is discarded. The spec scenario "negative EPS → skip P/E signal" (`openspec/specs/valuation-strategy/spec.md:124`) is unreachable in practice; the company is dropped instead of assessed.
- **The model never states a value.** It emits a three-way label plus a 500-character reason string that packs arithmetic into prose. There is no intrinsic value, no upside, no way for a user to see *what* the stock is worth, only whether it cleared arbitrary gates.
- **`BankingStockValuationStrategy` raises `NotImplementedError`** (`domain/valuation_strategy.py:113`), so the one sector where P/B and raw-debt logic is actively wrong is precisely the sector that cannot be handled.

The thresholds were never wrong by accident; they were placeholders written to be safe, and they were never replaced.

## What Changes

- **BREAKING** — Replace the single fixed-threshold `NormalValuationStrategy` with a composite `FundamentalValuationStrategy` driven by a `ValuationRequest` (metrics + stock profile + peer set + market environment) instead of `assess(metrics)`.
- **BREAKING** — `confidence` semantics change from "percentage of metrics that passed a boolean threshold" to an evidence-weighted, dispersion-discounted score. `100` no longer means "4 of 4 booleans were true".
- **BREAKING** — `reason` no longer follows the mandated `"P/E <v> (< <t>) + P/B ..."` format. Numeric findings move to structured fields; `reason` becomes a generated human summary.
- **BREAKING** — `BankingStockValuationStrategy` stops raising `NotImplementedError`. Banking becomes a `SectorValuationProfile` data row, not a strategy subclass.
- **BREAKING** — `FinancialMetrics` gains `market_cap`, `sector`, `industry`, `price`, `shares_outstanding`, `free_cash_flow`, `dividend_yield`, `book_value_per_share`, `roe`, `profit_margin`, `revenue_growth`, `earnings_growth` as first-class typed fields instead of untyped `additional` keys.
- **BREAKING** — `PERatio` no longer rejects non-positive values as *invalid*; a missing or non-meaningful P/E is modelled as *unavailable* (`None`) so loss-makers are still assessed on the remaining evidence.
- Introduce **intrinsic value** via triangulated two-stage DCF, Graham number, and peer-implied fair value, combined by method weights, published with a sensitivity-derived range and an explicit `upside_pct`.
- Introduce **growth adjustment** via a justified multiple (`payout × (1+g) / (ke − g)`) and a PEG screen, gated on `ROIC > WACC` and internally-funded growth.
- Introduce **sector and industry benchmarking**: every multiple becomes a percentile/z-score against a resolved peer set, with a `SectorValuationProfile` supplying per-sector benchmark multiples, WACC adjustments and weights. New sectors are data, not code.
- Introduce **weighting**: per-signal weights, per-method weights, availability-based renormalization (`w_eff = w × availability`, renormalized) so missing evidence dilutes rather than silently vanishes, and a signed composite score in [-1, +1] banded into the three `ValuationScore` outcomes.
- Introduce a **market environment** input (risk-free rate, equity risk premium, index-level P/E) that is sourced, dated, cached, and surfaced with the assessment.
- Add a **peer group resolver** that maps a ticker to its sector/industry peer set from the bundled catalog plus live fundamentals, with a bounded peer count to respect the 500ms endpoint budget.
- `ValuationAssessment` gains `intrinsic_value`, `intrinsic_low`, `intrinsic_high`, `upside_pct`, `composite_score`, `contributions[]`, `method_weights`, `peer_percentiles`, `data_coverage` and `dcf_assumptions`.
- `StockQueryService` becomes responsible for assembling the `ValuationRequest` (profile + peers + market environment) and mapping the enriched assessment onto the API response.
- Delete the dead duplicate valuation aggregates `domain/valuation_service.py` and `domain/assessment.py`, which carry a conflicting `ConfidenceLevel` contract and are referenced by no production module.

## Capabilities

### New Capabilities

- `intrinsic-valuation`: triangulated intrinsic value — two-stage DCF with a sensitivity grid, Graham number, peer-implied fair value, method-weighted combination, published range and upside versus market price.
- `sector-benchmarking`: `SectorValuationProfile` as configuration data, sector/industry peer-set resolution, and per-multiple relative scoring via percentile and z-score against peer distribution statistics.
- `growth-adjustment`: justified-multiple and PEG based growth adjustment, quality gating on `ROIC > WACC`, and explicit handling of negative or absent earnings.
- `valuation-weighting`: per-signal and per-method weight vectors, availability-based weight renormalization, peer-dispersion confidence discount, and the signed composite score that bands into `ValuationScore`.
- `market-environment`: sourced and dated macro inputs (risk-free rate, equity risk premium, index multiple) required by the discount rate and by market-relative context.

### Modified Capabilities

- `valuation-strategy`: BREAKING. Retire the "exactly ONE `NormalValuationStrategy`" and "four fixed thresholds" requirements; replace the `assess(metrics)` contract with a request-based composite; convert `BankingStockValuationStrategy` from a `NotImplementedError` stub into a sector profile; redefine confidence.
- `valuation-assessment`: The `ValuationAssessment` aggregate gains the intrinsic-value, contribution, weighting and coverage fields. The "confidence reflects metric alignment" requirement is redefined, and the mandated `"P/E <v> (< <t>) + ..."` `reason` format is replaced by structured fields plus a generated summary.
- `financial-metrics`: `FinancialMetrics` gains the market, size, sector, industry and cash-flow fields as typed attributes; `PERatio` changes from rejecting non-positive values to representing them as unavailable.
- `yahoo-finance-acl`: Extract `assetProfile.industry` alongside `sector`, and promote the already-parsed market-cap and cash-flow fields out of the untyped `additional` dict onto the aggregate.
- `stock-query-service`: The orchestrator builds the `ValuationRequest` and maps the enriched assessment into `StockQueryResult`.
- `rest-api-endpoint`: The `valuation` block of the response gains the intrinsic-value, upside, contributions and weights fields; the 500ms budget is now shared with peer resolution.
- `api-dependency-injection`: Wires the peer-group resolver, market-environment provider and sector-profile registry into the canonical valuation context.

## Impact

**Domain (`src/valuation_context/`)**
- `domain/valuation_strategy.py` — rewritten: `ValuationStrategy` ABC, `FundamentalValuationStrategy`, deleted `BankingStockValuationStrategy`.
- `domain/financial_metrics.py` — expanded constructor, expanded `__init__` validation.
- `domain/metrics.py` — new value objects (`MarketCap`, `SharePrice`, `BookValuePerShare`, `FreeCashFlow`, `GrowthRate`, `ReturnOnEquity`, `Sector`, `Industry`); `PERatio` validation relaxed.
- `domain/valuation_assessment.py` — expanded aggregate.
- `domain/valuation_service.py`, `domain/assessment.py` — **deleted** (dead duplicates, conflicting `ConfidenceLevel` contract).
- New: `domain/sector_profile.py`, `domain/peer_group.py`, `domain/growth.py`, `domain/weighting.py`, `domain/intrinsic_value.py`, `domain/composite.py`, `domain/valuation_request.py`, `domain/market_environment.py`.

**Infrastructure (`src/valuation_context/infrastructure/`, `src/clients/`)**
- `src/clients/yahoo_finance.py` — `RawValues` gains `industry`; `_build_metrics` populates the new aggregate fields.
- New: `infrastructure/peer_group_resolver.py`, `infrastructure/market_environment_provider.py`, `infrastructure/sector_profile_registry.py`.

**API (`src/api/`)**
- `models.py` — `ValuationData` expanded; new `ContributionModel`, `DcfAssumptionsModel`.
- `stock_query_service.py` — assembles the request, maps the enriched assessment.
- `dependencies.py` — new providers registered in the canonical valuation context only (the `DI imports only the canonical valuation context` requirement is preserved).

**Frontend (`workspace/frontend/`)**
- `src/types/api.ts` — mirrored response types.

**Specs**
- `valuation-strategy` and `valuation-assessment` requirements are rewritten, not extended. `spec.md:3.3` and the MVP threshold tables in `REFINEMENT-valuation-strategy.md` are superseded.

**Tests**
- `tests/unit/valuation_context/test_valuation_strategy.py` and `test_valuation_assessment.py` assert the old threshold and `reason`-format contract and must be rewritten.
- `tests/unit/valuation_context/test_value_objects.py` asserts `PERatio` rejects non-positive values; that assertion is intentionally reversed.
- `tests/integration/api/test_api_endpoints.py` asserts the current response shape.

**Constraints**
- `openspec/specs/rest-api-endpoint/spec.md:124` requires the endpoint to respond within 500ms. Peer resolution is N additional upstream quote fetches and therefore MUST be bounded, cached, and degradable to a sector-level fallback that does not block the response.
- The app uses `Decimal` throughout the valuation domain; all new monetary and ratio arithmetic MUST continue to use `Decimal`, never `float`.
- No new third-party dependencies; the DCF and statistics must be computed with the standard library.
