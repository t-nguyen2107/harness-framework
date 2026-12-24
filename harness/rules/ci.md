# Rule — CI

1. **One list of gates per repo**, in `.ci-local`. Local runs and the hosted fallback check the same things.
2. **Private repos: pull request gates run locally** with `tools/ci_local.sh` (skill `harness/skills/ci-local/`). Public repos keep hosted runners: they are free there.
3. **A green status is earned.** It is posted only by the runner, for a clean, pushed commit. Never by hand.
4. **Every push needs its own run** before merge.
5. **Hosted minutes are for** deploys, rollbacks, scheduled backups, forks and platforms the team does not have.
6. **Every hosted job has** `timeout-minutes`; every workflow has a `concurrency` group and the narrowest trigger that still does its work.
7. **A new or changed workflow states its cost:** how often it runs and how many jobs. See `harness/skills/ci-local/actions-cost.md`.
8. **Changing branch protection or billing needs the owner's yes.**
