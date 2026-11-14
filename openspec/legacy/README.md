# Legacy Documents (Frozen)

These files are retained for historical reference only. **They are not the
active specification.**

The active, authoritative specification set is `openspec/specs/*/spec.md`,
managed through `openspec/changes/`. If this directory disagrees with
`openspec/specs/`, `openspec/specs/` wins.

## Contents

| Path | Origin | Status |
|---|---|---|
| `nseapp-domain-model.md` | 2026-05-10 OpenSpec baseline, derived from root `spec.md` | Superseded by `openspec/specs/stock-aggregate`, `valuation-*`, `news-context` |
| `nseapp-architecture.md` | 2026-05-10 OpenSpec baseline, derived from root `plan.md` | Superseded by the capability specs and `ARCHITECTURE-DIAGRAM.md` |
| `nseapp-phase0-tasks.md` | 2026-05-10 OpenSpec baseline, derived from root `tasks.md` | Superseded by `openspec/changes/` history |
| `nseapp-test-strategy.md` | 2026-05-10 OpenSpec baseline, derived from root `tests.md` | Superseded by `tests.md` plus the pytest suite |
| `github-constitution/` | Older 2026-05-09 copies of the four constitution documents | Superseded by the root `spec.md`, `plan.md`, `tasks.md`, `tests.md` |

## Why they were retired

Two parallel "source of truth" trees existed: the constitution-derived
`nseapp-*.md` files and the capability-based `openspec/specs/*/spec.md` tree.
They drifted, so a reader could not tell which was authoritative. The
capability tree is the one the CLI validates and CI enforces, so the legacy
files were moved here on 2026-11-14 with no content changes.

The `github-constitution/` directory was also moved here because nothing
references it and its copies were older than the root constitution documents.
