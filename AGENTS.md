# Agent and Contributor Rules

These rules are non-negotiable. They exist because the project previously drifted
away from its specifications.

## 1. Validate first

```bash
openspec validate --all --strict --no-interactive
```

## 2. No behaviour change without a change

Create a change before writing code:

```bash
openspec new change <change-name>
```

A change must contain `proposal.md`, `tasks.md`, and at least one delta under
`specs/<capability>/spec.md` with a `#### Scenario:` per requirement.

## 3. Never edit `openspec/specs/` directly

Main specs are updated only by archiving a validated change. The only exception
is a documented full-capability removal (see `openspec/README.md`).

## 4. Keep the ledger honest

- Check a task box only when the behaviour is implemented and tested.
- If work is dropped or deferred, move it to a new change and say so in the
  proposal.
- Do not hand-write completion percentages; the checkboxes are the source.

## 5. Archive with a recorded decision

```bash
openspec archive <change-name> --yes

# Deltas already merged, or a one-off migration:
openspec archive <change-name> --skip-specs --yes
```

Review `git diff openspec/specs` after archiving.

## 6. Tests and coverage

```bash
python -m pytest --cov=src --cov-report=term-missing --cov-fail-under=85
cd workspace/frontend && npm test -- --run
```

## 7. Frozen documents

`spec.md`, `plan.md`, `tasks.md`, `tests.md` are the frozen Phase 0
constitution. `openspec/legacy/` is historical. Neither is authoritative for
current behaviour; `openspec/specs/` is.
