# Workflow — Release

Take a verified build to production, and prove it works there. Covers a routine release and a first launch.

## Trigger
A request to deploy, release, go live, switch a domain, or move to another host.

## Memory touch (start)
- DevOps reads `memory/MEMORY.md` + ADRs about hosting, environments and data.

## Steps

| # | Role | Action | Gate to next |
|---|------|--------|--------------|
| 1 | DevOps | Name the target: environment, account, URL, data store, and what must **not** change. | The user confirms the account and the target. |
| 2 | DevOps | Audit dependencies (`harness/rules/dependencies.md`). List every variable the app reads; check each is passed at build time, at runtime and in CI. | No serious hole open; no variable missing in any place. |
| 3 | User | Enter secrets directly into the secret store. | All names present (names only; values are never shown). |
| 4 | DevOps | Export what a rollback needs: data, DNS records, current version. | A real backup run produced a file with the expected counts. |
| 5 | Manager | Ask for release approval, stating commit, target and side effects (live mail, costs, visibility). | Explicit yes for **this** release. |
| 6 | DevOps | Check that hosted jobs still run (billing, budget). Deploy the exact commit that passed; stop at the first failed step. | Deploy job green. |
| 7 | QA/QC | Verify on the deployed URL (checklist below). | Evidence captured, or rollback. |
| 8 | Manager | Report: works / not verified / left for the user. Update the runbook. | Sign-off recorded. |

## Verify on the deployed URL
- [ ] Every public URL, an unknown URL (real 404), old URLs that redirect.
- [ ] A page rendered on demand, not only cached or prebuilt ones.
- [ ] Each form or integration end to end: accepted, stored **and** delivered.
- [ ] Admin login; the right environment and data store.
- [ ] Error log of the platform while the checks run.
- [ ] Response time from where the users are; slow calls timed one by one.
- [ ] Search and share metadata: canonical host, robots, index rules, share image.

## First launch or domain switch
- Rehearse on a temporary address with production settings. Launch day then has one change: the domain.
- Write the launch steps **and** the way back before that day. Keep the old host until the new one has proved itself.
- Leave unrelated records alone (mail, verification, other subdomains).
- Copy content through a filter: no test submissions, no personal data, no environment URLs. Compare counts after.
- Webhooks and jobs that point at the final address: create them ready, switched off, and check URL and data store.
- Remove temporary services afterwards. Look at what they hold first.

## Rules during the run
- **Approval to merge is not approval to release.** Ask before every production deploy.
- A plan or limit change may only reach **new** deployments. Redeploy, then repeat the exact test that failed.
- A scheduled job that is "skipped" is silent. Run it once by hand and open its output.
- Merging, publishing content and deploying are separate paths. State which one updates what.

## Memory touch (end)
- DevOps records the environments, the release command and the rollback in the runbook.
- Add a learning only for what the runbook, code or git does not show.

## Done when
- The checklist has evidence from the deployed URL, and the user knows what is left and who does it.
