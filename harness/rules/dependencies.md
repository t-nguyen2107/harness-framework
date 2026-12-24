# Rule — Dependencies and runtimes

Patched fast, upgraded on purpose. "Always the newest" is not the goal: a fresh release can break the app or carry a hijacked package.

## Deadlines

| What | When |
|------|------|
| Critical or high vulnerability that reaches the running app | patched and deployed within **48 hours** |
| Any other vulnerability with a fix | within **7 days** |
| Minor and patch updates | one grouped pull request a **month** |
| Major version | its own plan, branch and staging test |
| Release younger than **3 days** | wait, unless it fixes a vulnerability |
| Runtime (Node, Python, database, base image) | a supported LTS; move at least **6 months** before end of life |
| Last **7 days** before a launch | security fixes only |

## How
1. **Audit on a schedule and before every release** (`npm audit --omit=dev`, `pnpm audit --prod`, `pip-audit`, …).
2. **Ask whether it reaches the running app.** Server or browser bundle: use the deadlines above. Build tool or CLI only: note it, take it with the monthly update.
3. **Take the smallest version that clears every advisory.** One fix may name several versions; the highest wins.
4. **Prefer a version already proven** in another project of the team.
5. **Lockfile committed, installs frozen.** Read the lockfile diff: new packages and new install scripts are the risk.
6. **Let the package manager enforce the 3 days** (`minimumReleaseAge` in pnpm, `cooldown` in Dependabot).
7. **Build-only tools go in dev dependencies.** Fewer packages in production, fewer alarms.
8. **All gates pass, then check the running app.** An upgrade is not done because it installs.
9. **Never silence an advisory without a note:** why it does not apply, who decided, when to look again.
