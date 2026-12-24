# Rule — Verification

What counts as knowing. Applies to every role, most of all when debugging or reporting.

## Evidence
1. **"Done" means observed.** Check the result where it lives: the deployed page, the stored record, the delivered mail. A green command is not the result.
2. **Prove a check can fail.** Run a new test against the broken version once. A check that never fails proves nothing.
3. **Verify reported work too.** When the user or another agent says a step is done, check what you can reach and list what you cannot.
4. **Compare counts** after a copy, an import or a bulk change: expected, actual, missing.

## Causes
5. **A guess is labelled a guess** until a test separates it from the alternatives. Say which result would prove it wrong, then run that test.
6. **Measure each layer** before changing one. Time the calls inside a slow request; do not tune the first suspect.
7. **Change one thing, repeat the same test.** If two changes went in together, say so.
8. **Advice is a hypothesis**, whether from a vendor's assistant, a forum or your own earlier message. Test it against the evidence you have.
9. **When you were wrong, say it first**, with the corrected fact. Do not bury it.

## Limits of a check
10. **Name what the check does not cover.** A faked user agent, a mock or a local run shows only part of the real path.
11. **Suspect the tool** when a result is surprising: run the checker on a known good and a known bad case.
12. **A switch's colour or label is not its effect.** After a settings change, test from outside.
