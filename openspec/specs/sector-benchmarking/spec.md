# sector-benchmarking Specification

## Purpose
Defines how per-sector valuation behaviour is expressed as configuration rather than code. An
immutable `SectorValuationProfile` supplies benchmark multiples, growth expectations,
cost-of-equity adjustments, signal weights and method weights, so adding a sector requires no
new strategy class. The same capability resolves a tickers peer group from sector and industry
membership in the bundled catalog, scores every comparable multiple as a percentile and z-score
against the peer distribution, and measures leverage relative to market capitalisation rather
than against an absolute rupee threshold.
## Requirements

### Requirement: SectorValuationProfile is configuration data, not a strategy subclass

The system SHALL represent per-sector valuation behaviour as an immutable
`SectorValuationProfile` value object holding: the sector name, benchmark multiples
(median, lower quartile, upper quartile) for the comparable multiples, the expected growth
rate, the cost-of-equity adjustment, the signal weight vector, the method weights, the
banking-specific flags, and the required-applicable signal list. Adding a sector MUST be
achievable by registering a new profile without writing a new strategy class. The profile
MUST be immutable after construction.

A registry SHALL resolve a ticker to its profile using the stock's sector, falling back to
the `DEFAULT` profile when the sector has no registered profile. Profile resolution MUST be
case-insensitive.

#### Scenario: Registered sector resolves to its own profile

- **WHEN** the registry is queried for sector `"Financial Services"` and a profile is
  registered for that sector
- **THEN** the returned profile is the registered financial services profile and not the
  default profile

#### Scenario: Unregistered sector falls back to the default profile

- **WHEN** the registry is queried for sector `"Agricultural Products"` and no profile is
  registered
- **THEN** the returned profile is the default profile
- **THEN** the default profile's signal weight vector is used

#### Scenario: Sector lookup is case-insensitive

- **WHEN** the registry is queried with `"financial services"` and a profile is registered
  for `"Financial Services"`
- **THEN** the same profile is returned

#### Scenario: Profile mutation is prevented

- **WHEN** code attempts to set an attribute on a `SectorValuationProfile`
- **THEN** an `AttributeError` is raised

#### Scenario: New sector requires no new strategy class

- **WHEN** a profile is registered for a sector that has no dedicated strategy class
- **THEN** the composite strategy assesses a ticker in that sector using the registered
  profile, with no code change to the strategy

---

### Requirement: Peer group is resolved from sector and industry membership

The system SHALL resolve a `PeerGroup` for a ticker from the bundled ticker catalog by
matching the ticker's industry first, then widening to its sector. The resolved peer group
MUST exclude the subject ticker itself. The system MUST apply a configured maximum peer
count, and MUST record whether the group was resolved at industry granularity or degraded
to sector granularity. When no peer can be resolved, the system MUST return an empty peer
group rather than raising.

The peer group MUST be cached per sector and industry for a configurable TTL so that
resolving peers for one ticker does not trigger a fresh catalog scan per request.

#### Scenario: Industry peers are preferred over sector peers

- **WHEN** a ticker belongs to industry `"Banks - Diversified"` and at least
  `min_peers` other tickers share that industry
- **THEN** the peer group has `granularity` equal to `"industry"`
- **THEN** every peer in the group shares the subject's industry

#### Scenario: Narrow industry degrades to sector granularity

- **WHEN** a ticker belongs to an industry with fewer than `min_peers` members
- **THEN** the peer group has `granularity` equal to `"sector"`
- **THEN** the peer group includes tickers from sibling industries within the same sector

#### Scenario: The subject ticker is never its own peer

- **WHEN** a peer group is resolved for `"SBIN"`
- **THEN** `"SBIN"` is not a member of the resolved peer group

#### Scenario: Unknown sector yields an empty peer group

- **WHEN** a peer group is resolved for a ticker whose sector has no catalog members
- **THEN** the peer group is empty with no members
- **THEN** no exception is raised

#### Scenario: Peer group resolution is bounded

- **WHEN** a sector has more members than the configured `max_peers`
- **THEN** the peer group size does not exceed `max_peers`

---

### Requirement: Multiples are scored relatively as percentile and z-score

The system SHALL score each comparable multiple as a `MultipleSignal` carrying the stock's
value alongside the peer distribution statistics (median, lower quartile, upper quartile,
interquartile range, sample size). The relative score MUST be expressed both as a percentile
rank within the peer distribution and as a z-score. For multiples where a *lower* value is
attractive (P/E, P/B, P/CF, price-to-sales), a low percentile MUST indicate undervaluation
and a high percentile MUST indicate overvaluation; this inversion MUST be explicit in the
signal, not implicit in the aggregation.

When the peer sample size is below the configured `min_peers` the signal MUST be reported as
unavailable rather than scored against an unstable distribution. When the interquartile
range is zero (all peers share the same multiple) the z-score MUST be reported as zero
rather than dividing by zero, and the percentile MUST fall back to 50 (neutral).

#### Scenario: Cheap multiple relative to peers scores as undervalued

- **WHEN** the stock's P/E is 10 and the peer median P/E is 20 with a non-zero
  interquartile range
- **THEN** the percentile rank is below 50
- **THEN** the z-score is negative
- **THEN** the signal direction is `UNDERVALUED`

#### Scenario: Expensive multiple relative to peers scores as overvalued

- **WHEN** the stock's P/E is 35 and the peer median P/E is 20
- **THEN** the percentile rank is above 50
- **THEN** the z-score is positive
- **THEN** the signal direction is `OVERVALUED`

#### Scenario: Inversion is explicit for lower-is-better multiples

- **WHEN** a `MultipleSignal` is constructed for P/E with a below-median value
- **THEN** the signal's `higher_is_better` flag is `False`
- **THEN** a below-median value yields a positive cheapness score rather than a penalty

#### Scenario: Thin peer sample yields no relative score

- **WHEN** the peer sample size is below the configured `min_peers`
- **THEN** the `MultipleSignal` is unavailable
- **THEN** no percentile or z-score is computed

#### Scenario: Degenerate peer spread does not divide by zero

- **WHEN** every peer has an identical P/E so the interquartile range is 0
- **THEN** the z-score is `0`
- **THEN** the percentile is `50`

---

### Requirement: Leverage is measured relative to enterprise value, not absolute size

The system SHALL measure financial leverage as `total_debt / market_capitalisation` and MUST
NOT apply an absolute rupee debt threshold. The leverage signal MUST be compared against the
leverage benchmark defined by the active `SectorValuationProfile`, because leverage norms
differ by sector. When `market_capitalisation` is unavailable or non-positive, the leverage
signal MUST be unavailable rather than evaluated against a zero denominator.

This requirement replaces the absolute `DEBT_THRESHOLD = 5000000000` check, under which a
INR 5,000 crore company and a INR 5 lakh crore company with identical leverage received
opposite scores.

#### Scenario: Identical leverage on different sized companies scores identically

- **WHEN** company A has debt 500 and market capitalisation 1000 and company B has debt
  50,000 and market capitalisation 100,000
- **THEN** both produce a leverage ratio of `0.5`
- **THEN** both produce the same leverage signal direction and the same relative score

#### Scenario: Leverage benchmark comes from the sector profile

- **WHEN** a ticker in a sector whose profile sets a leverage benchmark of 0.6 is assessed
  with a leverage ratio of 0.4
- **THEN** the leverage signal is favourable relative to that sector's benchmark
- **THEN** no absolute rupee debt figure was consulted

#### Scenario: Missing market capitalisation yields no leverage signal

- **WHEN** the leverage signal is evaluated and market capitalisation is unavailable
- **THEN** the leverage signal is unavailable

#### Scenario: Debt-free issuer is maximally favourable

- **WHEN** a ticker has total debt of 0 and a positive market capitalisation
- **THEN** the leverage ratio is `0`
- **THEN** the leverage signal is maximally favourable
