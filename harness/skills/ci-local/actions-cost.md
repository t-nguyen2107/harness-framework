# GitHub Actions: cost and how to spend less

Prices read from docs.github.com in December 2026. Check them again before you decide on numbers:
[runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing) ·
[Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions).

## What you pay for

| Runner | USD per minute | Against Linux x64 |
|--------|----------------|-------------------|
| Linux 2-core arm64 | 0.005 | 0.8× |
| Linux 2-core x64 (`ubuntu-latest`) | 0.006 | 1× |
| Windows 2-core | 0.010 | 1.7× |
| macOS | 0.062 | 10× |

- **Included per month:** 12 USD on Free (about 2,000 Linux minutes), 18 USD on Pro and Team, 300 USD on Enterprise Cloud.
- **Each job is rounded up to a whole minute.** Six jobs of 10 seconds cost six minutes; one job with six steps costs one.
- **Free:** standard runners in public repos, and self-hosted runners.
- **Storage** counts too: artifacts share 500 MB (Free) with Packages, then 0.25 USD per GB-month. Caches: 10 GB per repo, then 0.07 USD.

## Where minutes go

Read before you cut. Runs per workflow in the last month:

```bash
gh run list --limit 1000 --created ">=$(date -v-30d +%F 2>/dev/null || date -d '30 days ago' +%F)" \
  --json workflowName --jq 'group_by(.workflowName)[] | "\(length)\t\(.[0].workflowName)"' | sort -rn
```

Minutes and cost per repo: organization or account **Settings → Billing → Usage**.

## Cut in this order

1. **Pull request gates → local CI.** Usually the largest share: they run on every push.
2. **Do not test the same commit twice.** After a merge the PR run already covered it; drop the `push: main` CI run.
3. **Run a workflow only when its inputs change:**

   ```yaml
   on:
     pull_request:
       paths: [Dockerfile, docker-compose*.yml, package.json, .github/workflows/docker.yml]
   ```

   A required check must not use `paths`: when it is filtered out, the PR waits forever.
4. **Cancel outdated runs:**

   ```yaml
   concurrency:
     group: ${{ github.workflow }}-${{ github.ref }}
     cancel-in-progress: true   # false for deploys
   ```
5. **Set `timeout-minutes` on every job.** The default is 6 hours; one hung job can eat a month's allowance.
6. **Merge small jobs.** Split only when the parallel time is worth a full minute per job.
7. **Linux by default,** arm64 when the toolchain allows. macOS only for what needs it.
8. **Cache dependencies** (`cache:` in the setup actions). Keep artifacts short: `retention-days: 7`.
9. **Schedules:** weekly instead of nightly unless someone reads the result each day.
10. **Bots:** group dependency updates (`groups:` in `dependabot.yml`) and run them weekly.

## Keep on hosted runners

Production deploys and rollbacks (clean machine, protected secrets, a record of who released), scheduled
backups, pull requests from forks, and platforms nobody on the team has. They are few and short.

## When Actions stops

A failed payment or a reached budget blocks **every** hosted job: deploy, rollback and backup too, not only CI.

- Symptom: jobs end in seconds with no log. `gh run view RUN_ID` shows "recent account payments have failed or your spending limit needs to be increased".
- Set a budget **with alerts** below the limit, and have more than one person receive the billing mail.
- Before a launch, check that a hosted job still runs.
- Keep a documented way to deploy and to back up from a developer's machine.
- Do not raise the limit or change payment for the user. Report it and ask the account owner.
