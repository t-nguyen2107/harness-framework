# .claude.template/

The hook settings for Claude Code, for reference. Do not copy them by hand: the installer picks a
Python that works on your machine, keeps your other settings and tests the hook.

```bash
python tools/install.py          # hook + .claude/agents/*.md from harness/agents/*.md
```

What it contains:
- `settings.json` — a `PreToolUse` hook that calls `tools/hooks/check_write.py` to block writes to `.env`, private keys and database files (file tools and common shell commands), and to hold each delivery-team role to the files it owns (`tools/hooks/team_scope.py`).

What the generator adds:
- `.claude/agents/*.md` — one subagent per role: the six lane roles (manager, senior-database, senior-dev, senior-design, qa-qc, devops) and the six delivery-team roles (product, lead, pm, qalead, dev, qa).
- `.claude/rules/team-coordinator.md` — the team workflow, loaded only when a session touches `.team/`.
- `.claude/skills/` — copies of `harness/skills/`.

Re-run `gen_subagents.py` whenever you edit a role prompt in `harness/agents/` `harness/workflows/team.md` or a skill in `harness/skills/`.
