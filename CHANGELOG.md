# NSEApp Constitution Changelog

All notable changes to the NSEApp project constitution are documented here.  
**Format**: [semantic versioning](https://semver.org/) for constitution versions (independent of code versions).

---

## [Unreleased]

### Spec Governance Reset (2026-11-14)
- Established version control: baseline commit and `pre-governance-baseline` tag.
- CI now validates specs (`openspec validate --all --strict`), enforces 85%
  backend coverage, and runs frontend tests.
- Archived `deprecation-fix-datetime-utcnow` (with a pytest warning gate) and
  `implement-real-time-integration`; opened `harden-live-data-pipeline` for the
  10 remaining live-data reliability/observability items.
- Retired the four pre-rewrite `valuation-analysis-*` capabilities, added
  `valuation-context-errors`, and filled all `TBD` purposes; 27 capabilities now
  strict-validate.
- Backfilled a reconstructed `implement-news-context` lineage record and set the
  `news-context` status to IMPLEMENTED.
- Moved legacy `nseapp-*.md` specifications and `.github/constitution/` to
  `openspec/legacy/`; `openspec/specs/` is the single source of truth.
- Constitution remains frozen at spec v0.1.0, plan v0.2.1, tasks v0.1.0,
  tests v0.1.0. The governance milestone is tagged `constitution-v0.2.0`.

### Phase 1 Planning Complete (May 30, 2026)
- [x] Detailed Phase 1 epic structure created in tasks.md
- [x] Epic-4: User Authentication & Watchlists (Stories 4.1-4.3)
- [x] Epic-5: Event-Driven Architecture (Stories 5.1-5.3)
- [x] Epic-6: Global Markets Expansion (Stories 6.1-6.3)
- [x] Phase 1 cross-cutting stories (P1.1-P1.3)
- [x] Phase 1 timeline: 16 weeks (Q3 2026)
- [x] spec.md v0.2.0: Added User, Watchlist, Alert aggregates (sections 3.5-3.7)
- [x] plan.md v0.2.0: Added Phase 1 ADRs, microservices architecture, User Management context

### Constitution Updates (May 30, 2026)
- **spec.md v0.2.0**: Added Phase 1 aggregates (User, Watchlist, Alert), expanded roadmap
- **plan.md v0.2.0**: Added Phase 1 ADRs (event-driven, saga), microservices architecture, User Management context
- **tasks.md v0.2.0**: Expanded Phase 1 placeholder epics into detailed stories with acceptance criteria

### Planned for Phase 1 (Q3 2026)
- [ ] ADR-2-Phase1: Event-driven inter-context communication (switch from synchronous)
- [ ] ADR-6: Saga pattern for multi-step distributed workflows
- [ ] plan.md: RabbitMQ/Kafka message broker integration
- [ ] Epic-4: User Authentication & Watchlists implementation
- [ ] Epic-5: Event-Driven Architecture refactor
- [ ] Epic-6: Global Markets Expansion

### Planned for Phase 2 (Q4 2026)
- [ ] ADR-8: CQRS implementation (separate write and read models)
- [ ] ADR-9: Event sourcing (events as source of truth)
- [ ] spec.md: Event sourcing domain model updates
- [ ] plan.md: CQRS read model architecture
- [ ] plan.md: AI-learned valuation thresholds

---

### Epic-3: News Context + Unified API (Stories 3.1-3.7) - 2026-05-30

#### Completed Stories
- **Story-3.1**: News Domain Model + Repository ✅
- **Story-3.2**: Yahoo Finance News Adapter ✅
- **Story-3.3**: News Fetcher Background Job ✅
- **Story-3.4**: Stock Query Service Integration ✅
- **Story-3.5**: REST API Endpoint ✅
- **Story-3.6**: Metrics Polling Job ✅
- **Story-3.7**: Health Check + Degradation Handling ✅

#### Story-3.7 Details
- Added `GET /health` endpoint with dependency status checks
- Health response model with green/yellow/red status levels
- Returns 200 when all dependencies healthy (green)
- Returns 503 when any dependency is down (yellow/red)
- Dependency checks: MongoDB, InfluxDB, Redis, Yahoo Finance API
- Unit tests: 13 tests covering health checks and degradation behavior
- Integration tests updated for new response structure

#### Epic-3 Completion Summary
All 7 stories completed. Epic-3 delivers:
- News domain model with MongoDB repository
- Yahoo Finance news adapter (ACL)
- Background job for news fetching
- Stock query service orchestrating all contexts
- REST API endpoint with unified response
- Metrics polling job for real-time data
- Health check with graceful degradation

---

## [0.1.0] - 2026-05-03

### Added

**Initial MVP Constitution**

#### spec.md (v0.1.0)
- **1**: Problem statement & business context (NSE + global stock markets)
- **2**: Ubiquitous language (11 domain terms: Stock, Valuation, Undervalued, Debt-free, etc.)
- **3**: Core domain model
  - **3.1**: Stock aggregate (ticker, company metadata, market cap)
  - **3.2**: FinancialMetrics aggregate (P/E, P/B, P/CF, Debt, EPS; all immutable value objects)
  - **3.3**: ValuationAssessment aggregate (score, confidence, reasoning)
  - **3.4**: NewsArticle aggregate (headline, summary, source, sentiment)
- **4**: Bounded contexts (3 contexts: Stock Information, Valuation Analysis, News)
- **5**: Domain events (4 events: StockMetricsUpdated, ValuationAssessmentChanged, NewsArticlePublished)
- **6**: Consistency & data freshness (strong within aggregates; eventual across contexts; real-time metrics target)
- **7**: Non-functional requirements (< 500ms latency, 99.5% uptime, < 5 min metric delay)
- **8**: Evolution roadmap (Phase 0 MVP, Phase 1 microservices, Phase 2 CQRS/event sourcing)
- **9**: Constraints & assumptions (Python, MongoDB, InfluxDB, Yahoo Finance, cloud platform)

#### plan.md (v0.1.0)
- **1**: Architectural Decision Records (5 ADRs)
  - **ADR-1**: Monolithic deployment (Phase 0)
  - **ADR-2**: Synchronous inter-context communication
  - **ADR-3**: Database isolation per context
  - **ADR-4**: Time-series database for metrics
  - **ADR-5**: Redis caching strategy
- **2**: Design patterns per context
  - **2.1**: Stock Information (Repository, Factory, Value Objects)
  - **2.2**: Valuation Analysis (Strategy, Repository, ACL, Value Objects)
  - **2.3**: News Context (ACL, Repository, Observer pattern preview)
- **3**: Application services (StockQueryService orchestration)
- **4**: Deployment model (monolithic architecture, data flow, infrastructure)
- **5**: Domain events catalog (event schemas, triggers, consumers)
- **6**: Testing strategy (unit, integration, performance)
- **7**: Evolution path (Phase 1/2 architectural transitions)
- **8**: Monitoring & observability (metrics, alerts)
- **9**: Configuration management (environment variables, configurable parameters)

#### tasks.md (v0.1.0)
- **3 Epics** with **16 Stories** (8-12 week MVP timeline)
  - **Epic-1**: Stock Information Context (4 stories: domain model, repository, data seeding, factory)
  - **Epic-2**: Valuation Analysis Context (6 stories: metrics value objects, InfluxDB, repository, strategy, assessment, caching)
  - **Epic-3**: News + Unified API (7 stories: news model, adapter, fetcher job, query service, API endpoint, metrics polling, health check)
  - **Cross-cutting** (4 stories: logging, project setup, CI/CD, integration tests)
- Effort estimates per story (2-5 days typical)
- Phased rollout schedule (weeks 1-12)
- Dependencies and assumptions
- Phase 1 & 2 future epics outlined

#### tests.md (v0.1.0)
- **Testing philosophy**: Specification-driven testing (unit → integration → BDD)
- **Test pyramid**: 70% unit (TDD), 20% integration (ATDD), 10% E2E
- **2**: Unit tests (TDD)
  - Value object tests (Ticker, PERatio, PBRatio, PriceToCashFlow, MoneyAmount)
  - Aggregate tests (Stock, ValuationAssessment)
  - Domain logic tests (Valuation strategy)
- **3**: Integration tests (ATDD)
  - Repository tests (MongoDB, InfluxDB, Yahoo Finance adapter)
  - Application service tests (full flow: stock query, metrics, valuation, news)
- **4**: BDD scenarios (Gherkin)
  - Feature: Stock query & valuation recommendation
  - Scenario: Undervalued stock detection
  - Scenario: Graceful degradation (stale data fallback)
  - Scenario: Banking stock with lenient thresholds
  - Scenario: Metrics polling freshness
- **5**: Performance & load testing (latency targets, Locust setup)
- **6**: Test data fixtures (stocks, metrics, news)
- **7**: CI/CD pipeline (GitHub Actions with test suites)
- **8**: Coverage goals (> 85% overall, > 90% domain logic)
- **10**: Evolution (Phase 1 ATDD, Phase 2 event sourcing tests)

#### REFINEMENT-valuation-strategy.md (spec-v0.1.1-refinement)
- **Phase 3.1 Deep-Dive** on Valuation Strategy Pattern
- **1**: Strategy interface & NormalValuationStrategy
- **2**: Alignment score computation (0-100 per metric)
  - P/E alignment scoring (100: P/E < 15, 75: 15-20, etc.)
  - P/B alignment scoring (100: P/B < 1, 75: 1-1.5, etc.)
  - P/CF alignment scoring (100: P/CF < 5, 75: 5-10, etc.)
  - Debt alignment scoring (100: debt < 5B, 75: 5-10B, etc.)
- **3**: Special case handling (negative EPS, zero P/E, new IPO, extreme debt, delisted stock)
- **4**: Reasoning generation (human-readable explanations)
- **5**: Strategy factory (Phase 1 extensibility)
- **6**: Phase 1/2 evolution (banking strategy, feature flags, AI learning)
- **7**: Testing implications (unit tests, BDD scenarios)
- **8**: Summary table of MVP decisions vs. Phase 1+ evolution

### Constitutional Structure

Files created in `d:\Jude\Codex\NSEApp\`:
```
.
├── spec.md                             (306 lines, v0.1.0)
├── plan.md                             (450+ lines, v0.1.0)
├── tasks.md                            (550+ lines, v0.1.0)
├── tests.md                            (600+ lines, v0.1.0)
├── REFINEMENT-valuation-strategy.md   (480+ lines, v0.1.1-refinement)
└── PHASE4-VALIDATION-CHECKLIST.md      (Validation document)
```

### Notable Design Decisions

1. **AND-based Valuation Logic**: All 4 metrics must align for UNDERVALUED score
2. **Alignment Scoring**: Each metric scored 0-100; confidence = average alignment - 5% freshness buffer
3. **Edge Case Handling**: Per-strategy (not centralized), allowing flexibility
4. **Monolithic Architecture**: Single process Phase 0; microservices extraction in Phase 1
5. **Database Isolation**: Each context owns MongoDB collections (no shared schema)
6. **Real-time Metrics**: Yahoo Finance polling every 1-5 minutes; Redis cache with 5-min TTL
7. **Graceful Degradation**: Stale metrics served with warning if Yahoo Finance unavailable
8. **Strategy Extensibility**: Factory pattern prepared for Phase 1 sector-specific strategies

### Known Gaps (Intentional - Phase 1+)

- No user authentication/accounts (Phase 1)
- No portfolio tracking (Phase 1)
- No AI-learned thresholds (Phase 2)
- No event sourcing (Phase 2)
- No CQRS (Phase 2)
- No global markets (Phase 1)

### Validation Status

- ✅ Domain completeness: All contexts, aggregates, events covered
- ✅ Traceability: All decisions traceable to requirements
- ✅ Consistency: Terminology consistent across all documents
- ✅ Completeness: API, database, testing strategies defined
- ✅ Extensibility: Phase 1/2 roadmap clear; patterns prepared
- ✅ Baseline ready: Constitution-v0.1.0 ready for commit

---

## Semantic Versioning for Constitution

> **Tag usage note (2026-11-14)**: the `constitution-v0.2.0` tag marks the
> spec-governance reset (OpenSpec validation in CI, coverage gate, single source
> of truth). It does **not** denote a constitution content release, and the
> per-file headers (`spec-v0.1.0`, `plan-v0.2.1`, `tasks-v0.1.0`,
> `tests-v0.1.0`) remain authoritative. The examples below describe the
> intended scheme for future content releases.

### Version Format: `constitution-v{major}.{minor}.{patch}`

**Major (X.0.0)**: Breaking architectural changes
- Fundamentally different design approach
- Incompatible with previous phase (e.g., Phase 1 microservices from monolith)

**Minor (0.X.0)**: New features, new patterns, new contexts
- New bounded context added (e.g., Auth context)
- New aggregate added (e.g., User)
- New ADR established (e.g., event-driven communication)

**Patch (0.0.X)**: Clarifications, refinements, bug fixes
- Refinement documents (e.g., Pattern deep-dives)
- Threshold adjustments (e.g., cache TTL changes)
- Documentation improvements

### Examples

- **Constitution-v0.1.0**: Baseline MVP (this release)
- **Constitution-v0.1.1**: Refinement release (e.g., detailed Valuation Strategy pattern)
- **Constitution-v0.2.0**: Phase 1 release (new contexts, event-driven ADRs)
- **Constitution-v1.0.0**: Phase 2 release (CQRS, event sourcing, major architecture)

---

## How to Version Constitution

1. **Create refinement documents** (e.g., `REFINEMENT-{topic}.md`) during Phase 3
2. **Merge refinements** into main files when ready
3. **Update version** in all 4 main files (spec.md, plan.md, tasks.md, tests.md)
4. **Create Git tag**: `git tag constitution-vX.Y.Z`
5. **Document in CHANGELOG.md**: What changed, why, which code commit implements it

### Example: Phase 1 Release

When Phase 1 begins (Q3 2026):

```markdown
## [0.2.0] - 2026-09-15

### Changed
- ADR-2-Phase1: Switch to event-driven inter-context communication
- spec.md: Add User and Watchlist aggregates
- plan.md: Microservices architecture (separate Stock, Valuation, News services)

### Added
- ADR-6: Saga pattern for distributed transactions
- plan.md: RabbitMQ event bus configuration
- Epic-4: User Authentication & Watchlists (Phase 1)

### Implementation
- Code: d:\Jude\Codex\NSEApp branch `phase-1-microservices`
- Commits: a1b2c3d..f5e6d7c
- Timeline: Q3 2026 (12-16 weeks)
```

---

## Constitution as Living Document

This constitution is **not** a static artifact. It evolves as the system learns:

- ✅ Phase 0: Fixed thresholds, monolithic, synchronous
- ✅ Phase 1: Event-driven, microservices, configurable rules
- ✅ Phase 2: CQRS, event sourcing, AI-learned thresholds

**Each phase updates the constitution** and tags a new version.  
**Code and constitution versions are inseparable**—they evolve together.

---

## Contributing to Constitution

When implementing or discovering new truths:

1. **Propose change** to constitution (PR with refinement document)
2. **Justify** via investigation/spike/code discovery
3. **Review** with team (design review)
4. **Update** constitution file + CHANGELOG
5. **Version** with semantic bump
6. **Commit** with reference to original discovery

Example commit message:
```
spec: add User aggregate (foundation for Phase 1 auth)

Based on investigation: NSEApp-123
Refinement: REFINEMENT-user-aggregate.md
Implements: Phase 1 Epic-4

Constitution bumped v0.1.0 → v0.2.0
```

---

## Next Steps

1. ✅ **Phase 4 Complete**: Constitution validated and ready
2. ⏭️ **Baseline Commit**: Tag as `constitution-v0.1.0`
3. ⏭️ **Implementation**: Begin Sprint 1 (Epic-1 stories)
4. ⏭️ **Ongoing**: Update constitution as Phase 0 reveals truths
5. ⏭️ **Phase 1**: Propose ADR-2-Phase1 and new contexts (early Q3 2026)
