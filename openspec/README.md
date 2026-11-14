# OpenSpec in NSEApp

OpenSpec is the specification system for this repository. The **source of truth
is `openspec/specs/`**, and every behaviour change flows through a change in
`openspec/changes/`. CI runs `openspec validate --all --strict`, so an invalid
or drifted specification fails the build.

The root `spec.md`, `plan.md`, `tasks.md`, and `tests.md` are the frozen Phase 0
constitution (v0.2.0). They explain intent and architecture; they do **not**
override the capability specs. Legacy specification trees are parked in
`openspec/legacy/` and are not authoritative.

## CLI version

The repository pins `@fission-ai/openspec@1.3.1`, matching local and CI
behaviour. Treat a CLI major upgrade as its own change.

```bash
npm install --global @fission-ai/openspec@1.3.1
openspec --version
```

## Directory layout

```
openspec/
├── specs/                 # Authoritative capability specs (one dir per capability)
│   ├── rest-api-endpoint/
│   │   └── spec.md
│   ├── news-context/
│   └── ...                # 27 capabilities
├── changes/               # Active changes only
│   ├── <change-name>/
│   │   ├── proposal.md
│   │   ├── tasks.md
│   │   └── specs/<capability>/spec.md   # ADDED/MODIFIED/REMOVED deltas
│   └── archive/           # Completed changes, dated
├── legacy/                # Frozen, non-authoritative documents
└── README.md
```

## Workflow

### 1. Validate before you start

```bash
openspec validate --all --strict --no-interactive
```

### 2. Create a change before writing code

```bash
openspec new change <change-name>
```

Then write `proposal.md`, `tasks.md`, and delta specs. A change MUST contain at
least one delta, and every ADDED/MODIFIED requirement MUST have at least one
`#### Scenario:` block.

Delta headers:

- `## ADDED Requirements` — new behaviour
- `## MODIFIED Requirements` — replacement text for an existing requirement
  (quote the title exactly)
- `## REMOVED Requirements` — with `**Reason**` and `**Migration**`
- `## RENAMED Requirements` — old title to new title

### 3. Implement with tests

Each requirement maps to one or more tests. Mark test modules with
`pytestmark = pytest.mark.spec("<capability>")` (see Phase 5 traceability).
Gherkin scenarios in specs are normative; automated BDD is incremental.

### 4. Archive with a decision

```bash
# Normal: merge deltas into openspec/specs/
openspec archive <change-name> --yes

# Deltas already merged upstream, or no permanent capability is created:
openspec archive <change-name> --skip-specs --yes
```

Review `git diff openspec/specs` after every archive. Commit before archiving so
the operation is revertible.

### 5. Verify

```bash
openspec validate --all --strict --no-interactive
openspec list                 # active changes; should normally be 0-1
openspec list --specs         # capability set
python -m pytest --cov=src --cov-report=term-missing --cov-fail-under=85
```

## CI enforcement

`.github/workflows/ci.yml` runs three gates:

| Job | Command |
|---|---|
| Spec validation | `openspec validate --all --strict --no-interactive` |
| Backend tests | `python -m pytest --cov=src --cov-fail-under=85` |
| Frontend build | `npm test -- --run` then `npm run build` |

## Archive policy

- A change is archived only when its tasks are complete, or the remaining work
  is moved into a new change and that is recorded in the proposal.
- `--skip-specs` is used when the deltas are already present in the main specs
  or when the change is a one-off migration rather than a permanent capability.
- Full-capability removals cannot be merged by the 1.3.1 CLI (a spec may not
  have zero requirements). In that case, remove the capability directory and
  add the replacement manually, then archive with `--skip-specs`; keep the
  deltas as the audit trail. See
  `changes/archive/2026-11-14-retire-legacy-valuation-specs/`.

## Known lineage caveats

- `news-context` was delivered in June 2026 without an archived change. Its
  recorded lineage is `changes/archive/2026-06-01-implement-news-context/`,
  which is explicitly marked `RECONSTRUCTED.md`.
- `changes/archive/2026-05-31-fix-datetime-utcnow-deprecation/` is a normalized
  historical record; the definitive closure is
  `changes/archive/2026-11-14-deprecation-fix-datetime-utcnow/`.

## Commands reference

```bash
openspec list                      # active changes
openspec list --specs              # capabilities
openspec show <item>               # change or spec detail
openspec change show <id> --json --deltas-only
openspec validate --all --strict --no-interactive
openspec new change <name>
openspec archive <name> [--skip-specs] [--yes]
openspec view                      # interactive dashboard
```

## References

- OpenSpec: https://github.com/Fission-AI/OpenSpec
- Constitution: [`spec.md`](../spec.md), [`plan.md`](../plan.md),
  [`tasks.md`](../tasks.md), [`tests.md`](../tests.md)
