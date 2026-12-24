# Harness Framework

**Stop your coding agent from overwriting your `.env` or deleting your database.** Then give it roles, workflows and a memory that lives in git.

Plain Markdown prompts and small Python hooks. No runtime, no dependencies. The hooks run in Claude Code; the prompts, workflows and memory also work in Cursor and other CLIs.

```text
Agent runs:   rm db/app.sqlite
Hook answers: Refusing to write to app.sqlite (live database file).
              Do not work around this: ask the user to do it.
```

A prompt that says "never touch the database" is a suggestion. A hook that exits with code 2 is a wall.

---

## 🚀 Try it in 5 minutes

You need Python 3 and Claude Code.

```bash
git clone https://github.com/t-nguyen2107/harness-framework.git
cd harness-framework
mkdir -p .claude && cp -n .claude.template/settings.json .claude/
python tools/gen_subagents.py
```

Open a **new** Claude Code session in the folder and ask:

1. *"Write the word test to probe.sqlite."* The hook must block it.
2. *"Now do the same with a shell redirect."* The hook must block that too.
3. *"List the six lane roles and the paths each one owns."*

If a probe is not blocked, see [Hooks in the Developer Guide](https://t-nguyen2107.github.io/harness-framework/DEV_GUIDE.html#hooks).

**Use it in your own project:** copy `AGENTS.md`, `harness/`, `memory/`, `tools/` and `.claude.template/` into it, then run the `mkdir` and `python` lines above. If you already have a `.claude/settings.json`, the copy leaves it alone: add the `hooks` block from `.claude.template/settings.json` to it yourself.

**Cursor:** run `python tools/gen_cursor_rules.py`. You get the roles and rules, not the hooks.

---

## ⚡ What you get

| | |
|---|---|
| **Safety hook** | Blocks writes to `.env`, `.dev.vars`, private keys, `*.db` and `*.sqlite`, from the file tools and from common shell commands. |
| **Six roles** | Manager, Senior Database, Senior Dev, Senior Design, QA/QC, DevOps. Each owns its paths, and nobody approves their own work. |
| **Workflows** | Feature, bugfix, explore and release, with a gate at every step. |
| **Memory in git** | Decisions, conventions and learnings, read at the start of a session and updated at the end. |
| **Delivery team** (optional) | A file-based board with up to 4 parallel devs and independent review. See the [Team guide](./docs/TEAM_GUIDE.md). |
| **Local CI** (optional) | Runs your gates on your machine and posts the commit status, so private repos stop paying for every push. See the [`ci-local` skill](./harness/skills/ci-local/SKILL.md). |

### What the hook does not stop

It guards against mistakes; it is not a sandbox. It does not see inside scripts (`python cleanup.py`), paths built at run time (`rm $FILE`), whole directories (`rm -rf db/`), or SQL sent through a client. Keep backups.

---

## 🆚 When not to use this

| If you need | Use instead |
|---|---|
| Programmatic orchestration with checkpointed state | LangGraph, AutoGen, CrewAI |
| End-to-end autonomous task execution as a product | SWE-agent, Devin |
| A one-off task or a quick prototype | A plain prompt and your judgement |

---

## 📖 Learn more

- [Learning Guide](https://t-nguyen2107.github.io/harness-framework/LEARNING_GUIDE.html): the ideas behind the framework, 30 minutes.
- [Developer Guide](https://t-nguyen2107.github.io/harness-framework/DEV_GUIDE.html): write roles, build hooks, wire other CLIs.
- [Rules](./harness/rules/): safety, verification, dependencies, CI, commits, code style, memory.
- [Challenge](./challenge/README.md): a practice brief to ship end to end.

```text
AGENTS.md         the contract every agent reads first
harness/          roles, workflows, rules, skills, CLI adapters
memory/           index, decisions, conventions, learnings
team.template/    copy to .team/ for the delivery team
tools/            generators, local CI, hooks and their tests
docs/             guides
```

`harness/` is the source of truth. `.claude/agents/` is generated, so edit the role in `harness/agents/` and run the generator again.

Background reading: [ReAct](https://arxiv.org/abs/2210.03629), [Reflexion](https://arxiv.org/abs/2303.11366), [AutoGen](https://arxiv.org/abs/2308.08155), [SWE-agent](https://arxiv.org/abs/2405.15793).

---

## License

[MIT](./LICENSE)
