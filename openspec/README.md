# NSEApp OpenSpec Integration

This directory contains OpenSpec specifications that provide specification-driven development framework for NSEApp.

## Overview

OpenSpec leverages the existing constitutional documents (spec.md, plan.md, tasks.md, tests.md) as the source of truth for all development decisions. Each specification in this directory references and extends the corresponding constitutional document.

## Specifications

### [Domain Model](specs/nseapp-domain-model.md)
**Spec ID**: `nseapp-domain-model` | **Version**: 1.0.0

Defines the core domain model, bounded contexts, and business rules:
- 3 Bounded Contexts (Stock Information, Valuation Analysis, News)
- Core Aggregates (Stock, FinancialMetrics, NewsArticle)
- Value Objects (Ticker, Exchange, PERatio, etc.)
- Business Invariants and Rules

**Source of Truth**: [`spec.md`](../spec.md) sections 3.1-3.3

---

### [Architecture & Design](specs/nseapp-architecture.md)
**Spec ID**: `nseapp-architecture` | **Version**: 1.0.0

Defines architectural decisions and system design:
- 4 ADRs (Monolithic Phase 0, Sync communication, DB isolation, Time-series DB)
- System architecture diagram
- Package structure (extraction-ready for Phase 1)
- Technology stack (FastAPI, MongoDB, InfluxDB, Redis)

**Source of Truth**: [`plan.md`](../plan.md) sections 1-4

---

### [Phase 0 Work Items](specs/nseapp-phase0-tasks.md)
**Spec ID**: `nseapp-phase0-tasks` | **Version**: 1.0.0

Defines the complete work breakdown for MVP:
- 3 Epics (Stock Context, Valuation Context, News + API)
- 12 Stories with effort estimates (3-7 days each)
- Acceptance criteria for each story
- Definition of Done

**Source of Truth**: [`tasks.md`](../tasks.md) sections 1-3

---

### [Testing Strategy](specs/nseapp-test-strategy.md)
**Spec ID**: `nseapp-test-strategy` | **Version**: 1.0.0

Defines the testing approach and patterns:
- Test pyramid distribution (70% unit, 20% integration, 10% BDD)
- TDD patterns for value objects, aggregates, services
- ATDD patterns for repository and API integration tests
- BDD scenarios in Gherkin for acceptance criteria
- Test file organization and execution commands

**Source of Truth**: [`tests.md`](../tests.md) sections 1-8

---

## Workflow

### 1. Creating a Change

When starting work on a story, create an OpenSpec change:

```bash
# Example: Start Story-1.1 (Stock Domain Model)
openspec new change implement-stock-domain-model
```

This creates a change directory with proposal, specs, design, and tasks artifacts.

### 2. Linking Code to Specifications

In pull request descriptions, reference the specification and story:

```
## Story Reference
Implements `nseapp-domain-model:3.1` (Stock Aggregate)
Addresses story: `nseapp-phase0-tasks` Story-1.1

## Changes
- Implemented Stock aggregate root
- Implemented Ticker and Exchange value objects
- Added unit tests for validation
```

### 3. Validating Against Specifications

Before submitting code:

1. **Run unit tests** (70% of effort should be here):
   ```bash
   pytest tests/unit/stock_context/ -v
   ```

2. **Run integration tests** (20% of effort):
   ```bash
   pytest tests/integration/stock_context/ -v
   ```

3. **Run BDD scenarios** (10% of effort):
   ```bash
   behave features/stock_context.feature
   ```

4. **Validate specification compliance**:
   - All acceptance criteria in the story met?
   - Code follows domain-driven design principles?
   - Package structure maintained (no cross-context imports)?

### 4. Archiving Completed Changes

When a story is completed:

```bash
openspec archive implement-stock-domain-model
```

This moves the change to the archive and updates the main specification with lessons learned.

## Directory Structure

```
openspec/
├── specs/                          # Active specifications
│   ├── nseapp-domain-model.md      # Domain model spec
│   ├── nseapp-architecture.md      # Architecture spec
│   ├── nseapp-phase0-tasks.md      # Work items spec
│   └── nseapp-test-strategy.md     # Testing spec
├── changes/                        # Active change proposals
│   └── archive/                    # Completed changes
├── NSEAPP-OPENSPEC-INIT.md        # Project initialization proposal
└── README.md                       # This file
```

## Spec-to-Code Traceability

Each specification is linked to constitutional documents:

| Spec File | Constitution | Section | Purpose |
|-----------|--------------|---------|---------|
| `nseapp-domain-model.md` | spec.md | 3.1-3.3 | Domain model definition |
| `nseapp-architecture.md` | plan.md | 1-4 | Architectural decisions |
| `nseapp-phase0-tasks.md` | tasks.md | 1-3 | Work breakdown structure |
| `nseapp-test-strategy.md` | tests.md | 1-8 | Testing approach |

## Key Principles

### 1. Specifications Drive Development
All code changes must satisfy a specification. No feature is implemented that doesn't have:
- Business rule in domain spec
- Architecture decision in architecture spec
- Story/acceptance criteria in tasks spec
- Test scenarios in test strategy spec

### 2. Tests Validate Specifications
Tests (unit, integration, BDD) verify that code implements specifications correctly:
- Unit tests validate domain business rules
- Integration tests validate architecture decisions
- BDD scenarios validate acceptance criteria

### 3. Specifications Evolve with Code
As you discover new requirements:
- Add new business rules to `nseapp-domain-model.md`
- Create ADRs for architecture changes in `nseapp-architecture.md`
- Add stories to `nseapp-phase0-tasks.md`
- Add test scenarios to `nseapp-test-strategy.md`

### 4. Constitution Documents Are Immutable (Per Version)
The constitutional documents (spec.md, plan.md, tasks.md, tests.md) are versioned snapshots. Changes are tracked in OpenSpec specifications.

## Running the Full Workflow

```bash
# 1. Start a new story
openspec new change implement-stock-domain-model

# 2. Write tests first (TDD)
pytest tests/unit/stock_context/domain/test_stock.py -v

# 3. Implement domain model
# ... write code ...

# 4. Run all tests
pytest tests/unit/stock_context/ -v
pytest tests/integration/stock_context/ -v
behave features/stock_context.feature

# 5. Verify specification compliance
# ... review against spec document ...

# 6. Submit PR with spec references
# ... git commit and create PR ...

# 7. Archive completed change
openspec archive implement-stock-domain-model
```

## Getting Started

1. **Read the specifications** (in order):
   - [Domain Model](specs/nseapp-domain-model.md)
   - [Architecture](specs/nseapp-architecture.md)
   - [Work Items](specs/nseapp-phase0-tasks.md)
   - [Testing Strategy](specs/nseapp-test-strategy.md)

2. **Pick the first story** (Story-1.1 from Phase 0 Tasks spec)

3. **Create a change**:
   ```bash
   openspec new change implement-stock-domain-model
   ```

4. **Follow TDD** using test patterns from Test Strategy spec

5. **Validate against spec** acceptance criteria

6. **Submit PR** with spec references

## Commands Reference

```bash
# View all specifications
openspec list --specs

# View a specific specification
openspec show nseapp-domain-model

# View all active changes
openspec list --changes

# Create a new change
openspec new change <change-name>

# Archive a completed change
openspec archive <change-name>

# Validate a specification
openspec validate nseapp-domain-model

# Interactive dashboard
openspec view

# Get enriched instructions for a story
openspec instructions artifact <artifact-name>
```

## Support

For questions about:
- **Domain model**: See `spec.md` and `nseapp-domain-model.md`
- **Architecture**: See `plan.md` and `nseapp-architecture.md`
- **Work items**: See `tasks.md` and `nseapp-phase0-tasks.md`
- **Testing**: See `tests.md` and `nseapp-test-strategy.md`

## References

- OpenSpec Documentation: https://github.com/Fission-AI/OpenSpec
- Constitutional Documents:
  - [spec.md](../spec.md) - Domain model & business rules
  - [plan.md](../plan.md) - Architecture & design decisions
  - [tasks.md](../tasks.md) - Epics, stories, acceptance criteria
  - [tests.md](../tests.md) - Testing strategy & scenarios
