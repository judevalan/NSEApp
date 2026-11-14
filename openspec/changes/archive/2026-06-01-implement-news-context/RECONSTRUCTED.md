# Reconstructed Archive Notice

**This record was reconstructed on 2026-11-14. It is not contemporaneous.**

The `news-context` capability was implemented in May-June 2026, but no change
directory was archived at the time. It was later referenced only through the
specification's own metadata:

```yaml
changes:
  - id: implement-news-context
    status: completed
    created: 2026-05-31
    completed: 2026-06-01
```

This archive exists so the capability has an audit trail consistent with every
other capability in `openspec/specs/`. The content was rebuilt from:

1. The metadata above (change id and dates).
2. The delivered source: `src/news_context/` (domain, repository contract,
   Mongo and fake repositories, Yahoo Finance adapters, service, background job).
3. The delivered tests: `tests/unit/news_context/` (74 passing tests on
   2026-11-14).
4. The current `openspec/specs/news-context/spec.md`.

The `proposal.md` and `tasks.md` in this directory are a faithful
reconstruction of intent and delivered scope, not recovered originals. Where a
detail could not be verified it was omitted rather than invented. The
authoritative behavioural contract remains `openspec/specs/news-context/spec.md`.
