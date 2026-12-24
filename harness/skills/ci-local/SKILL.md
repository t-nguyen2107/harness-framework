---
name: ci-local
description: Run a repo's CI gates on this machine and post the required commit status, instead of paying for GitHub Actions minutes. Use after pushing a PR branch, when a PR waits on a required check, when Actions is out of budget or blocked by billing, or when asked to run CI locally, set up local CI, or cut Actions cost.
---

# Local CI

The standard for private repos: pull request gates run on the developer's machine with
`tools/ci_local.sh`; hosted runners keep only what needs them. Rule: `harness/rules/ci.md`.
Prices, budgets and workflow recipes: [actions-cost.md](actions-cost.md).

## 1. For every pull request

1. Commit, push the branch, open the PR.
2. Run `tools/ci_local.sh` from that checkout, in the background when it is long.
3. Green: the status `ci` is posted on the head commit and the PR can merge.
   Red: the failing gate is named in the status. Fix, commit, push, run again.

| Command | Does | Posts |
|---------|------|-------|
| `tools/ci_local.sh` | every gate | yes |
| `tools/ci_local.sh --fast` | skips `[slow]` gates, for quick feedback | no |
| `tools/ci_local.sh --no-post` | every gate, report only | no |
| `tools/ci_local.sh --allow-dirty` | uncommitted work | no |
| `tools/ci_local.sh --list` | shows the gates | no |

A status belongs to one commit: every push, and every branch update, needs a new run.

## 2. Set up a repo (once)

1. **Gates.** Write `.ci-local` in the repo root, one gate per line, cheapest first:

   ```
   install: npm ci
   lint: npm run lint
   test: npm test
   build [slow]: npm run build
   ```

   Copy the commands from the CI workflow, all of them. Without the file, a Node project runs the
   package scripts it has. Break one gate on purpose and see the run fail.
2. **Workflow.** Remove the `pull_request` trigger from the CI workflow and keep `workflow_dispatch`
   as the fallback. Give the fallback job the same check name, `ci`.
3. **Branch protection.** Require the check `ci` from any source, not only from GitHub Actions
   (`app_id: -1`). **Ask the owner first:** anyone with push access can then post that status.

   ```bash
   gh api -X PATCH repos/OWNER/REPO/branches/main/protection/required_status_checks \
     --input - <<< '{"strict":true,"checks":[{"context":"ci","app_id":-1}]}'
   ```

## 3. Rules

- Never post the status by hand to get past a red gate. That is merging untested code.
- Say what was not covered: another operating system, a service only the hosted run has, a skipped gate.
- Docker image builds, end-to-end tests and anything slow are gates too. Mark them `[slow]`; do not drop them.
- No machine available: run the fallback, `gh workflow run ci.yml --ref BRANCH`.

## 4. When not to use it

- **Public repos:** standard hosted runners are free, and pull requests from forks must run in isolation.
- Contributors you do not trust with a status, or an audit that demands a neutral runner.
- Platforms the machine cannot build for.

## 5. Report

Command, duration, result per gate, whether `ci` was posted and on which commit, and what was not covered.
