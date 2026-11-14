## Context

`src/valuation_context/` currently produces a three-way label from four boolean threshold
checks. `NormalValuationStrategy.assess()` (`domain/valuation_strategy.py:57`) evaluates
P/E < 15, P/B < 1.0, P/CF < 5.0, and total debt < INR 5,000,000,000, counts the passes, and
derives `confidence = round(passing / total * 100)`. `BankingStockValuationStrategy` raises
`NotImplementedError`. `ValuationAssessment` carries a score, a 500-character prose reason,
and an integer confidence — no value, no upside, no inputs, no explanation of weighting.

The data for a real model is already arriving at the boundary and being discarded.
`_extract_quote_values` (`src/clients/yahoo_finance.py:381`) parses `assetProfile.sector`,
`marketCap`, `freeCashflow`, `sharesOutstanding`, `bookValue`, `revenueGrowth`,
`returnOnEquity`, `profitMargins`, `beta`, and `dividendYield` into `RawValues`.
`_build_metrics` (`yahoo_finance.py:527`) then promotes only five of them into an untyped
`additional` dict and discards `sector` and `market_cap` entirely; `industry` is never
extracted. So the strategy cannot compare sectors even in principle.

Two structural constraints shape the design:

- **The domain is I/O-free and must stay that way.** `ValuationStrategy` currently takes
  `FinancialMetrics` only, and `api-dependency-injection` requires that only the canonical
  `src.valuation_context` be referenced and that live repositories not import from `src.api`.
  Intrinsic value needs peers and macro inputs, so those must arrive through the request
  object rather than through a fetch inside the strategy.
- **The endpoint has a 500ms budget** (`rest-api-endpoint` spec:124). Peer resolution is
  *N* additional upstream quote fetches. This is the single hardest engineering constraint
  in the change.

`Decimal` is used throughout the valuation domain and must stay that way. There is no
scientific-computing dependency in `requirements.txt` and the design assumes none is added.

## Goals / Non-Goals

**Goals:**

- Produce a defensible **intrinsic value** with a published range, an explicit assumptions
  record, and an upside versus market price.
- Make **growth** an explicit, quality-gated adjustment rather than an absent factor.
- Make **sector and industry** comparison structural: every relative multiple is scored
  against a resolved peer distribution, and sector behaviour lives in configuration.
- Make **weighting** auditable: per-signal and per-method weights, availability-based
  renormalization, dispersion-discounted confidence, and a per-signal contribution record.
- Make the absence of evidence **visible and safe**: missing inputs dilute through weight
  renormalization and reduce confidence; they are never silently dropped, never counted as
  failures, and never replaced with zero.
- Make sector coverage extensible by **data**, not by subclassing.

**Non-Goals:**

- No new third-party dependencies. DCF, percentiles, z-scores, and CAPM are implemented with
  the standard library on `Decimal`.
- No ML or learned thresholds (the Phase 2 direction in `REFINEMENT-valuation-strategy.md` §6.3).
- No change to the news context, the ticker catalog seed data, or the exchange model.
- Not a replacement for a research analyst. This is a screening model, and the assessment
  must be reported as such.
- No persistence of historical assessments. Assessments remain computed per query, as
  `spec.md:3.3` already states.

## Decisions

### D1: `SectorValuationProfile` as data, not a strategy hierarchy

**Decision.** All per-sector behaviour lives in an immutable `SectorValuationProfile` value
object: benchmark multiples (median, P25, P75), expected growth, cost-of-equity adjustment,
signal weights, method weights, leverage benchmark, band boundaries, and a
required-applicable signal list. A registry resolves a ticker to a profile by sector with a
`DEFAULT` fallback. `FundamentalValuationStrategy` is the only production strategy.

**Rationale.** The existing spec mandates exactly one strategy and the refinement document
plans a `BankingStockValuationStrategy`, a `TechStockValuationStrategy`, and so on — a class
per sector, each a copy of the same arithmetic with different constants. Every real divergence
between sectors is a *number*, not an algorithm: a bank has no P/CF, its leverage norm is
inverted, and its P/B is only interpretable against ROE. Encoding those as constants in a
profile means adding a sector is adding a dict entry, and it means the divergence is
inspectable data rather than control flow.

**Alternatives considered.**
- *One subclass per sector.* Rejected: duplicates the algorithm N times, and the differences
  (which multiples apply, which benchmark, what weights) are exactly what a data structure
  expresses well.
- *Keep the strategy ABC and add a registry of strategies.* Rejected for now: it preserves
  the "no algorithm sharing" problem. The ABC is retained so a genuinely different algorithm
  (e.g. a sum-of-the-parts model) can be added later without changing the contract.
- *Hardcode sector benchmarks in the strategy.* Rejected: not inspectable, not testable
  against data, and makes every sector a code change.

**Consequence.** `BankingStockValuationStrategy` is deleted. Banking becomes a profile whose
required-applicable list excludes P/CF and free-cash-flow signals, whose leverage benchmark
reflects a balance-sheet business, and whose P/B is scored against the sector median and
cross-checked against ROE via the Gordon relationship.

### D2: `ValuationRequest` carries peers and market environment

**Decision.** The ABC becomes `assess(request: ValuationRequest) -> ValuationAssessment`.
`ValuationRequest` bundles `metrics: FinancialMetrics`, `stock_profile: StockProfile`,
`peer_group: PeerGroup`, and `market_environment: Optional[MarketEnvironment]`. The strategy
performs no I/O. `StockQueryService` assembles the request from injected collaborators.

**Rationale.** Intrinsic value is impossible without a discount rate, and relative scoring is
impossible without peers. If the strategy fetched either, it would violate the domain's
I/O-free property, become untestable without a network, and — given the 500ms budget — would
have no place to enforce a cache. Passing them in makes the strategy a pure function of its
request, which makes it exhaustively testable and makes the degradation paths (no peers, no
environment) explicit inputs rather than runtime surprises.

**Alternative considered.** *Let the strategy hold a `PeerGroupResolver` interface.* Rejected:
it re-imports I/O into the domain and hides the latency budget behind an interface that the
domain cannot honour.

### D3: Triangulate three methods, weight by availability, publish a range

**Decision.** Three independent methods produce a per-share value with a range:
1. **Two-stage DCF** on free cash flow, with a discount rate from the market environment,
   high growth decaying linearly to terminal, and a sensitivity grid over
   (discount rate × terminal growth) supplying `low` and `high`.
2. **Graham number** `sqrt(22.5 × EPS × BVPS)` — an independent, model-free cross-check.
3. **Peer-implied** `peer_median_PE × forward_EPS` — flagged as a *relative* estimate.

Combination is `Σ(wᵢ · vᵢ) / Σ(wᵢ)` over available methods, i.e. the weights of unavailable
methods are redistributed rather than treated as zero-value contributions. The published
range is the union of contributing methods' ranges.

**Rationale.** Each method fails differently. DCF is entirely hostage to the discount rate
and terminal assumptions, which for an Indian mid-cap with a thin beta estimate is the
weakest link — which is precisely why it must publish a grid rather than a point. The Graham
number is robust but only meaningful for asset-heavy issuers with positive earnings. The
peer-implied value is the most empirically grounded for a liquid NSE large-cap but says
nothing absolute — it tells you the stock is cheap *relative to its peers*, which is a
different claim from "this is what it is worth". No single method carries all three failure
modes, so the union of ranges is honest about the spread.

Weight redistribution rather than zero-substitution is the key detail: a company with no
cash-flow data should be scored on the methods that work for it, at their proper relative
importance, not scored on a DCF that silently assumed zero cash flow.

**Alternatives considered.**
- *DCF only.* Rejected: entirely dependent on the least reliable input, and produces a
  false-precision point estimate.
- *Peer multiples only.* Rejected: this is a relative model. It cannot identify a whole
  sector as mispriced, and its "fair value" moves with the sector regardless of fundamentals.
- *Weighted average of all three including zeros for missing.* Rejected: it silently biases
  toward whatever method happens to be available — a company with no FCF gets its intrinsic
  value pulled toward the Graham number purely by absence.

### D4: Growth as a justified multiple, gated on `ROIC > WACC`

**Decision.** `PE_justified = payout × (1 + g) / (ke - g)`. The growth premium is **capped
at the sector benchmark** unless `ROIC > WACC` and growth is internally funded. Separately, a
PEG screen against the sector benchmark is computed as an independent relative signal, and is
never combined with the justified multiple (that would double-count growth).

**Rationale.** The naive move — "cheap P/E is good, but scale it by growth" — pays for growth
regardless of whether that growth creates value. A company compounding at 25% with an ROIC
below its cost of capital is destroying value while the P/E looks reasonable, and the Gordon
form makes this explicit: as `g → ke` the justified multiple diverges, which is the model
correctly saying that growth at that level is not sustainable at that price. Gating on
`ROIC > WACC` is the standard economic-value test and it is cheap to compute from data
already fetched. The double-counting guard matters: the justified multiple and PEG are two
views of the same growth fact, so summing them would silently double the growth weight.

**Alternative considered.** *PEG as the sole growth mechanism.* Rejected: PEG is a ratio with
no cost-of-equity term, so it is scale-blind in exactly the way the old debt threshold was,
and it breaks down near zero growth.

### D5: Relative scoring by percentile and z-score, with explicit inversion

**Decision.** Each comparable multiple becomes a `MultipleSignal` carrying the stock's value
plus peer median, P25, P75, IQR, and sample size, scored as both a percentile rank and a
z-score. Lower-is-better inversion (P/E, P/B, P/CF, P/S) is an **explicit flag on the
signal**, not an implicit sign flip in the aggregator. Samples below `min_peers` yield an
unavailable signal. A zero IQR yields z-score 0 and percentile 50 rather than a division by
zero.

**Rationale.** A percentile is the natural unit for a screening model: it is robust to the
long right tail that makes mean-based comparison useless for P/E, and it is directly
comparable across metrics with different units. Reporting the z-score alongside gives a sense
of *how far* into the tail the stock sits, which a percentile alone loses. Making the
inversion explicit on the signal means the aggregator contains no per-metric special cases —
otherwise every future metric requires editing the aggregation code, which is how the current
strategy ended up with metric-specific threshold tables.

**Alternative considered.** *z-score only.* Rejected: with small peer sets the z-score is
unstable and unbounded, and a stock 3σ out on a thin peer set is not meaningfully different
from one 3σ out on a thick one.

### D6: Leverage is a ratio; absolute thresholds are removed

**Decision.** `leverage = total_debt / market_capitalisation`, benchmarked against the
sector profile's leverage benchmark. No absolute rupee threshold anywhere. Missing market cap
yields an unavailable signal, never a division by zero.

**Rationale.** This is the clearest defect in the current model. INR 5bn is a threshold on
*size*, not on *leverage*: an INR 5,000cr company with 0.1x debt-to-equity fails it while an
INR 5 lakh crore company with 0.9x passes. The dead `domain/valuation_service.py:42` already
had this right with `debt / market_cap < 0.3`, so this is a restoration of a previously
correct idea that was lost in the rewrite.

### D7: Weight renormalization for missing evidence; dispersion-discounted confidence

**Decision.** `w_eff = w_base × availability_weight`, renormalized across *available* signals
so the effective weights sum to exactly one. Unavailable signals are excluded from the
numerator and reported with a reason. Confidence is derived from
`data_coverage × agreement × (1 - IQR/peer_median)`, clamped and rounded.

**Rationale.** The old model handled missing P/CF by dividing by a smaller denominator, which
happened to be reasonable; the spec's "missing P/CF yields a confidence penalty" requirement
was satisfied by accident of arithmetic. Explicit renormalization makes the intent
declarative, makes the contributions auditable, and generalises to any missing input. The
dispersion discount is the substantive addition: in a relative model, a stock at the 10th
percentile of a peer group that spans P/E 6 to 90 is a much weaker signal than the same
percentile in a group spanning 14 to 19, and confidence that cannot express that will
eventually mislead.

**Alternative considered.** *Confidence = share of signals agreeing with the score.* Rejected:
it is the quantity the change is replacing. It cannot distinguish "three signals agree
weakly" from "three signals agree decisively", and it reaches 100 whenever three of four
booleans are true regardless of peer quality.

### D8: Composite score on [-1, +1], banded into the three existing outcomes

**Decision.** All available signals are normalised to `[-1, +1]`, combined into
`composite_score`, and banded using boundaries from the sector profile:
`≥ undervalued_band` → `UNDERVALUED`, `≤ overvalued_band` → `OVERVALUED`, else
`FAIRLY_VALUED`. When the composite is unavailable, band the intrinsic upside instead; when
that is also unavailable, report no directional claim.

**Rationale.** Keeping the three-value `ValuationScore` enum preserves the entire existing API
contract, the frontend, and the `reason`-carrying response shape — the blast radius is
confined to added fields rather than a changed vocabulary. A signed continuous score is needed
internally regardless, because with weights the number of favourable signals no longer
determines the outcome (a heavily-weighted favourable signal can outweigh two light
unfavourable ones). The band boundaries are per-sector because the right answer to "how cheap
is cheap enough" genuinely differs between a bank and a software company.

**Alternative considered.** *Keep a five-value score (strongly undervalued etc.).* Rejected:
it breaks the frontend and the API contract for a distinction that the continuous
`composite_score` already exposes.

### D9: `None` means unavailable; zero is never a substitute

**Decision.** Every missing financial input propagates as unavailable with a reason. Debt is
no longer coerced to `Debt(0)`; non-positive P/E is modelled as unavailable rather than
invalid; forward earnings is never back-filled with trailing earnings. The assessment reports
`data_coverage` and the reason for each skipped signal.

**Rationale.** `yahoo_finance.py:507` substitutes `Debt(0)` for missing debt, which makes a
company whose debt Yahoo did not report indistinguishable from a genuinely debt-free
company — and debt-free is the best possible leverage signal, so the failure mode biases
towards undervaluation. Combined with the `PERatio` rejection of non-positive values, which
causes `_build_metrics` to return `None` and discard the whole aggregate, the two current
behaviours fail in opposite directions: one hides bad data, the other hides everything. A
single `None`-means-unavailable discipline, propagated end to end, removes both.

### D10: Peer resolution is catalog-first and bounded

**Decision.** Resolve peers from the bundled catalog (`src/catalog/ticker_seed.py`) by
industry, widening to sector when the industry has fewer than `min_peers` members. Exclude
the subject. Cap at `max_peers`. Cache per (sector, industry) for a TTL. The resolver needs
no upstream fetch to *resolve* membership — membership is local. Live fundamentals for the
selected peers come from the shared `YahooFinanceClient` cache, which is already
single-flight per ticker key with a 300s TTL.

**Rationale.** This is what makes the feature affordable. Peer *membership* is a static
property of the seed catalog, so it costs no network at all; only the peer *multiples* need
live data, and those come from a cache the app already maintains. The industry-then-sector
widening gives the tighter comparison where it exists and degrades gracefully where it does
not. Capping `max_peers` bounds both the latency and the noise contributed by outliers.

**Alternatives considered.**
- *Fetch N peers live on every request.* Rejected: 10 sequential upstream calls cannot fit
  the 500ms budget, and the client is rate-limit sensitive (`live_metrics_repository.py`
  uses a 1-hour cache specifically to reduce that pressure).
- *Hand-maintain peer lists per ticker.* Rejected: 200+ entries to maintain by hand, and it
  would drift from the catalog.
- *Use sector index multiples (e.g. Nifty Bank P/E) as the only benchmark.* Rejected as the
  sole benchmark: an index multiple is a fine sanity check but is too coarse to rank a stock
  against its actual competitors. It is retained as market context in the index P/E field.

### D11: All statistics computed on `Decimal` with the standard library

**Decision.** Percentiles use sorted-list indexing with linear interpolation; z-scores use
the population standard deviation of the peer sample; CAPM, Gordon, and the DCF use
`Decimal` arithmetic with explicit quantisation for the published figures.

**Rationale.** `requirements.txt` has no numerical stack, and adding one for a percentile
would be disproportionate. `Decimal` throughout is required anyway for monetary correctness,
and mixing in `float` for the statistics would reintroduce the imprecision the rest of the
domain avoids. Interpolated percentiles rather than nearest-rank is chosen because
nearest-rank on a 5-peer sample produces only five possible answers.

**Trade-off.** Hand-rolled statistics are a place bugs hide. Mitigated by pinning each formula
in a spec scenario with concrete numbers (e.g. the `0.4 × 1.10 / (0.12 - 0.10) = 22` case),
so the test suite is an executable statement of the intended arithmetic.

## Risks / Trade-offs

- **DCF output is sensitive to inputs the data source cannot supply well.** Indian mid-cap
  betas from Yahoo are noisy, and free cash flow as a single reported number ignores
  working-capital swings. → The DCF is never the sole method, its range comes from a
  sensitivity grid rather than a point, its full assumptions are published on the assessment,
  and its default method weight is 0.5 rather than 1.0. A caller who distrusts the DCF can
  read `method_weights` and the per-method contributions.

- **Peer resolution adds latency to the critical path.** → Resolution is catalog-only and
  cached; peer *fundamentals* reuse the existing `YahooFinanceClient` cache; `max_peers` and a
  resolution timeout bound the work; and timeout produces a degraded assessment with a
  warning rather than a slow or failed response. The 500ms budget is explicitly a scenario in
  the `rest-api-endpoint` delta.

- **More live fields means more `missing_fields` in production.** Yahoo frequently omits
  `bookValue`, `earningsTrend`, and `industry`. → This is why D9's `None`-means-unavailable
  discipline and the renormalization in D7 exist: the model degrades to fewer signals with
  lower confidence instead of failing. Data coverage is surfaced to the client so the
  weakness is visible rather than hidden behind a confident-looking label.

- **Sector profiles encode judgements that will be wrong.** The first profile for a sector
  will reflect a plausible but unvalidated view of its peer multiples. → Profiles are data,
  not code, precisely so they can be corrected without a code change. They ship with a
  `source` and `as_of` field, and the source peer population used to derive each benchmark is
  recorded so a profile can be audited against the data that justified it.

- **The `reason` string loses the exact `"P/E 12 (< 15)"` format that existing tests assert.**
  → Intentional and specified. Numeric evidence moves to structured fields, which is strictly
  more auditable. The affected tests are rewritten rather than preserved, and this is called
  out as a breaking change in the proposal.

- **Deleting `domain/valuation_service.py` and `domain/assessment.py` may break something
  outside a static import scan.** Both are currently unreferenced by production code, but the
  grep should be re-run at implementation time. → Task ordering puts the deletion last, after
  a full reference sweep, so it can be reverted in isolation if a reference is found.

- **Small peer sets make percentiles coarse.** With `min_peers` peers the resolution of the
  percentile is limited, and a stock can jump several percentile points on a single peer
  change. → `min_peers` is a configurable floor below which the signal is unavailable rather
  than reported, and the sample size is published alongside every percentile so a consumer can
  discount a 5-peer comparison.

- **Two valuation assessment aggregates exist today and the change removes one.**
  `domain/valuation_assessment.py` (int confidence, in use) and `domain/assessment.py`
  (`ConfidenceLevel`, in use only by the dead `valuation_service.py`) define incompatible
  confidence contracts. → Both dead files are removed in the same change, so exactly one
  assessment contract remains.

## Migration Plan

This change is internal plus additive to the API; there is no data migration and no stored
state.

1. **Expand the contract first, with no behaviour change.** Add the new value objects, widen
   `FinancialMetrics`, extract `industry`, and promote the `additional` keys. The old
   strategy still runs. Verify no regression in the existing test suite at this point — this
   is the safest checkpoint and it is a separate task.
2. **Add the new domain modules** (`sector_profile`, `peer_group`, `market_environment`,
   `growth`, `weighting`, `intrinsic_value`, `composite`, `valuation_request`) with full unit
   coverage. Nothing production references them yet.
3. **Add the infrastructure adapters** (`peer_group_resolver`,
   `market_environment_provider`, `sector_profile_registry`) and register them in
   `dependencies.py`, still unreferenced by the strategy.
4. **Switch the strategy.** Replace `NormalValuationStrategy` with
   `FundamentalValuationStrategy`, update `ValuationService` to default to it, and update
   `StockQueryService` to assemble the request.
5. **Expand the assessment and the API surface.** New fields are additive, so clients that
   ignore them keep working. Update the frontend types and valuation panel to render them.
6. **Delete the dead duplicates** and the retired `BankingStockValuationStrategy` stub, after
   a final reference sweep.

**Rollback.** Steps 1–3 are additive and individually revertible. Step 4 is the behavioural
breakpoint; reverting `FundamentalValuationStrategy` back to `NormalValuationStrategy` and
`ValuationService` to the old default restores the previous behaviour, and steps 5–6 are
additive so they can stay. No persisted state is written by any step, so no data rollback is
required.

**Verification gate before step 4.** A comparative run over a fixed set of NSE tickers
spanning finance, IT, and consumer sectors, checking that (a) the model produces an assessment
for loss-making tickers, which the current model cannot do, and (b) the composite score's
direction agrees with manual review on the tickers where the two are unambiguous. The second
check is a sanity gate, not a backtest — there is no historical price series in this
codebase to backtest against, and fabricating one would not be evidence.

## Open Questions

- **What is the right risk-free rate and where does it come from?** The market environment
  needs a dated, sourced 10Y government security yield. Options are a configured constant
  with a manual refresh, or Yahoo's bond/treasury data. Yahoo's India 10Y coverage is
  unreliable. Recommendation: a configured constant with a mandatory `as_of` date and a
  staleness flag, and a documented manual refresh procedure, until a dependable source
  exists. Needs a decision before the `market_environment` provider is built.
- **What is the source for forward earnings per share?** `earningsTrend` is requested in the
  `yahoo-finance-acl` delta but is not guaranteed populated for Indian tickers. If it proves
  unreliable, the peer-implied method should fall back to trailing EPS and be re-flagged as
  relative-with-trailing-inputs. Needs empirical checking against live responses.
- **What minimum peer sample size is defensible?** `min_peers` trades percentile stability
  against coverage: a high floor makes small sectors unassessable, a low floor makes
  percentiles nearly meaningless. Recommendation: start at 6, which is the smallest sample for
  a usable interquartile range, and revisit once real peer-group sizes are observed.
- **Should forward growth be projected from the trailing `revenueGrowth` figure?** Yahoo's
  `revenueGrowth` is trailing year-over-year, but a DCF high-growth stage needs a *forward*
  rate. Using trailing as a forward proxy is defensible for a decelerating-growth issuer and
  badly wrong for an accelerating one. Recommendation: use trailing decayed toward the
  sector's expected growth rate, and document the assumption on the assessment so it is not
  read as a forecast.
- **Is `spec.md:3.3` and the MVP threshold table in `REFINEMENT-valuation-strategy.md` being
  formally superseded, or should they be retained as historical design records?** The change
  contradicts both. Recommendation: mark them superseded with a pointer to this change rather
  than deleting them, so the evolution is legible. Needs the user's preference.
