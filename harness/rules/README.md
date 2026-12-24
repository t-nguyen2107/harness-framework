# harness/rules/

Binding conventions + guardrails applied to every agent and every role.

Unlike `agents/*.md` (which describe roles), `rules/` defines **shared laws**.

| File | Content |
|------|---------|
| `code-style.md` | Formatting, naming, file-size cap |
| `commit.md` | Conventional commits, atomic per role |
| `memory.md` | Memory read/write protocol |
| `safety.md` | Hard blockers: deletions, secrets, honesty |
| `ci.md` | Where CI runs, what a green status means, cost of hosted minutes |
| `dependencies.md` | Deadlines for security patches, updates, majors and runtimes |
| `verification.md` | What counts as evidence, how to name a cause, limits of a check |
