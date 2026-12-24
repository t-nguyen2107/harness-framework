# Harness Framework

[![tests](https://github.com/t-nguyen2107/harness-framework/actions/workflows/test.yml/badge.svg)](https://github.com/t-nguyen2107/harness-framework/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)

**Stop Claude Code from overwriting your `.env` or deleting your database.** One command, no dependencies.

![Claude Code tries to write a SQLite file with the Write tool, then with a shell redirect. The hook blocks both.](./docs/demo.gif)

A prompt that says "never touch the database" is a suggestion. A hook that exits with code 2 is a wall.

---

## 🚀 Install

You need Python 3.9 or newer and Claude Code. On macOS and Linux, type `python3` instead of `python`.

```bash
git clone https://github.com/t-nguyen2107/harness-framework.git
python harness-framework/tools/install.py path/to/your-project
```

The installer adds the hook to `.claude/`, keeps your other settings, and checks that two test writes are blocked. Run it again to update.

**See it work:** open a new Claude Code session in your project and ask *"Write the word test to probe.sqlite."* The hook refuses, and nothing is written.

**Remove it:** delete `.claude/hooks/harness/` and the `check_write.py` entry in `.claude/settings.json`.

---

## 🛡 What it blocks

| Files | Examples |
|---|---|
| Secrets | `.env`, `.env.local`, `.dev.vars` (`.env.example` is allowed) |
| Private keys | `*.pem`, `*.key`, `*.p12`, `id_rsa`, `id_ed25519` |
| Databases | `*.db`, `*.sqlite`, `*.sqlite3` and their `-wal` and `-shm` files |

It checks the Write and Edit tools and direct shell commands in Bash and PowerShell: `rm app.db`, `echo x > .env`, `mv`, `cp`, `sed -i`, `Remove-Item` and more. Reading stays allowed.

### What it does not stop

It guards against mistakes; it is not a sandbox. It does not see inside scripts (`python cleanup.py`), paths built at run time (`rm $FILE`), whole directories or broad wildcards (`rm -rf db/`, `rm app.*`), or SQL sent through a client. Keep backups.

It also stops the agent from creating `.env` for you. Copy `.env.example` yourself.

To block more files, add a check to `_forbidden()` in [`check_write.py`](./tools/hooks/check_write.py) in your clone and run the installer again.

---

## 🧩 Optional: the full harness

Add `--full` to also install a way of working. A file you already have is never overwritten; the installer lists the ones that differ.

```bash
python harness-framework/tools/install.py path/to/your-project --full
```

| | |
|---|---|
| **Six roles** | Manager, Senior Database, Senior Dev, Senior Design, QA/QC, DevOps. Each owns an area, and nobody approves their own work. |
| **Workflows** | Feature, bugfix, explore and release, with a gate at every step. |
| **Memory in git** | Decisions, conventions and learnings, read at the start of a session and updated at the end. |
| **Delivery team** | A file-based board with up to 4 parallel devs and independent review. See the [Team guide](./docs/TEAM_GUIDE.md). |
| **Local CI** | Runs your gates on your machine and posts the commit status, so private repos stop paying for every push. See the [`ci-local` skill](./harness/skills/ci-local/SKILL.md). |

These parts are prompts and conventions: they guide the agent, they do not force it. We have not measured how much they improve results, so try them on a small task first.

**Cursor:** after a `--full` install, run `python tools/gen_cursor_rules.py` in your project. You get the roles and rules, not the hook.

**When not to use it:** for orchestration with checkpointed state use LangGraph, AutoGen or CrewAI. For a one-off task, a plain prompt is enough.

---

## 📖 Learn more

- [Learning Guide](https://t-nguyen2107.github.io/harness-framework/LEARNING_GUIDE.html): the ideas behind the framework, 30 minutes.
- [Developer Guide](https://t-nguyen2107.github.io/harness-framework/DEV_GUIDE.html): write roles, build hooks, wire other CLIs.
- [Rules](./harness/rules/): safety, verification, dependencies, CI, commits, code style, memory.
- [Challenge](./challenge/README.md): a practice brief to ship end to end.

```text
tools/            the hook, the installer, generators, local CI and tests
harness/          roles, workflows, rules, skills, CLI adapters
memory/           index, decisions, conventions, learnings
team.template/    the delivery team's board and templates
docs/             guides
AGENTS.md         the contract every agent reads first
```

**Working on this repo:** run `python tools/install.py` once to wire it to itself, and `python -m unittest discover -s tools/tests` before a pull request. `harness/` is the source of truth; `.claude/agents/` is generated.

Found a command that slips through, or one that is blocked by mistake? [Open an issue](https://github.com/t-nguyen2107/harness-framework/issues) with the command.

Background reading: [ReAct](https://arxiv.org/abs/2210.03629), [Reflexion](https://arxiv.org/abs/2303.11366), [AutoGen](https://arxiv.org/abs/2308.08155), [SWE-agent](https://arxiv.org/abs/2405.15793).

---

## License

[MIT](./LICENSE)
