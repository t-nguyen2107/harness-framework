# ADR-001 — The write hook also checks shell commands, best effort

- **Status**: Accepted
- **Date**: 2026-12-24
- **Decision by**: Manager

## Context
The write hook matched only the file tools. An agent could still run `rm app.sqlite` or
`echo x > .env`, which is the usual way to do it, so the safety probe in the README could fail.

## Decision
Send Bash and PowerShell calls to the same hook. `tools/hooks/shell_guard.py` reads the command
and returns the files it writes, moves or deletes; the existing denylist decides. We do not try to
follow scripts, variables, whole directories or SQL, and the README says so.

## Consequences
(+) The common direct commands are blocked by a machine, not by a prompt.
(+) One denylist for every tool.
(-) It is not a sandbox. Real isolation needs OS permissions or a container, and backups.
(-) `cp .env.example .env` is blocked for the agent too: the user creates `.env`.
(-) Existing installs must copy the new matcher from `.claude.template/settings.json`.

## Reference
- `tools/hooks/shell_guard.py`, `tools/tests/test_check_write.py`
