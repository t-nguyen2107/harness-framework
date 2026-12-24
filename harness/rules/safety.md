# Rule — Safety (Guardrails)

These are blockers, not suggestions. Violating any of them stops the work.

1. **Don't delete files you didn't create.** If deletion is needed, surface it and ask first.
2. **Authoring ≠ review.** The role that wrote code cannot sign it off.
3. **Don't skip tests.** If a test fails, fix the cause — never delete or weaken the test.
4. **Don't modify product source to make a test pass.** File a bug instead.
5. **Stay in your lane.** Only touch the paths your role owns.
6. **Secrets never committed, never in chat.** Only `.env.example` is tracked. The user types a secret straight into the secret store; list names, never values.
7. **Irreversible actions need confirmation.** Deletes, force-pushes, deploys, and external publishes ask first. A yes covers that one action: approval to merge is not approval to release.
8. **Report honestly.** If a step was skipped or a test fails, say so plainly.
9. **Check who can read it.** Before writing to a shared or public place, look at its visibility. No client names, addresses, account IDs or personal data in a public repo.
10. **Right account first.** Before creating or changing anything on a hosted service, confirm which account is signed in.
