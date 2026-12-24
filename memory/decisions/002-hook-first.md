# ADR-002 — The safety hook is the product, the rest is optional

- **Status**: Accepted
- **Date**: 2026-12-24
- **Decision by**: Manager

## Context
The README offered roles, workflows, memory, a delivery team and local CI at once. Only the hook
has a result anyone can check in a minute. Installing it meant copying files and merging JSON by
hand, and the template called `python`, which many Macs do not have: the hook would fail to start,
and a hook that fails does not block.

## Decision
Lead with the hook. `tools/install.py` installs it alone by default and the rest with `--full`. It
picks a Python that works, merges settings, and tests the installed hook before it reports success.

## Consequences
(+) One command, and a failed install is visible.
(+) A project can use the hook without adopting our way of working.
(-) The hook command names one Python. A team on mixed systems that commits `.claude/settings.json`
    needs that name on every machine.
(-) The value of roles and workflows is still unmeasured, and the README says so.

## Reference
- `tools/install.py`, `tools/tests/test_install.py`
