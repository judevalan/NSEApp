# NSEApp Rewrite Constitution

Version: `rewrite-v0.1.0`
Status: Approved discovery baseline
Date: 2026-09-05

This constitution governs the complete rewrite of NSEApp. It is versioned with the repository and is the source of truth for domain behavior, architecture, implementation tasks, and tests.

## Documents

- [spec.md](./spec.md): NSE stock-analysis domain and business rules
- [plan.md](./plan.md): intentional architecture and evolutionary boundaries
- [tasks.md](./tasks.md): implementation sequence and acceptance criteria
- [tests.md](./tests.md): TDD, ATDD, BDD, and provider verification

## Operating Rules

1. Establish or revise the constitution before introducing a behavior change.
2. Link every implementation task and test to a section in this constitution.
3. Treat the existing application as a behavioral reference, not as an architectural constraint.
4. Prefer the simplest design that satisfies current evidence.
5. Record discoveries as constitution amendments before relying on them in later work.
6. The application provides analytical classifications, not financial advice.

## Versioning

- Patch: clarification with no behavior change
- Minor: new capability or bounded-context evolution
- Major: changed valuation semantics, data contract, or incompatible architecture
