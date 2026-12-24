# harness/skills/

Procedures an agent loads only when the task calls for them. A rule says what must hold; a skill says how to do it.

| Skill | Use it to |
|-------|-----------|
| `ci-local/` | Run CI gates on this machine, post the required status, cut GitHub Actions cost |

One folder per skill: `SKILL.md` with `name` and `description` in the frontmatter, plus reference files it links to.
`tools/gen_subagents.py` copies them to `.claude/skills/`; `tools/gen_cursor_rules.py` writes one Cursor rule each.
Any other CLI: read `SKILL.md` directly.
