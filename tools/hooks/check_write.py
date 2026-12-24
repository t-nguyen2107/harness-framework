"""PreToolUse hook (Claude Code): block writes to forbidden paths.

Covers the file tools (Write / Edit / NotebookEdit) and, best effort, shell
commands that write, move or delete such a file — see shell_guard.py for what
the shell check does not cover.

Reads the tool-call JSON from stdin. Exits 0 to allow, 2 to block
(stderr is shown to the agent).

Forbidden (safety rule + DB integrity):
  - .env / .dev.vars files      secrets, except *.example
  - *.pem, *.key, *.p12, id_*   private keys
  - *.db, *.sqlite, *.sqlite3   the live database, with its -wal / -shm files

Delivery-team scope (harness/workflows/team.md): when the call comes from a
sub-agent whose type is a team role (product, lead, pm, qalead, dev, qa), the
write must also be inside what that role owns — see team_scope.py. Set
HARNESS_TEAM_SCOPE=off to disable that check only.

This is the first tooth of the harness. Extend the denylist here.

Wire it in .claude/settings.json with matcher Write|Edit|NotebookEdit|Bash|PowerShell and
command:  python "${CLAUDE_PROJECT_DIR}/tools/hooks/check_write.py"
"""

from __future__ import annotations

import fnmatch
import json
import os
import re
import sys
from pathlib import Path

import shell_guard
import team_scope


PRIVATE_KEY = re.compile(r"\.(pem|key|p12|pfx)$|^id_(rsa|dsa|ecdsa|ed25519)$", re.IGNORECASE)
DATABASE = re.compile(r"\.(db|sqlite3?)(-(wal|shm|journal))?$", re.IGNORECASE)


def _forbidden(path_str):
    name = Path(path_str).name.lower()  # .ENV is .env on Windows and macOS
    if name == ".env":
        return "Refusing to write to .env (secrets). Use .env.example."
    if name.startswith(".env.") and not name.endswith(".example"):
        return "Refusing to write to " + name + " (possible secret)."
    if name == ".dev.vars" or (name.startswith(".dev.vars.") and not name.endswith(".example")):
        return "Refusing to write to " + name + " (secrets). Use .dev.vars.example."
    if PRIVATE_KEY.search(name):
        return "Refusing to write to " + name + " (private key)."
    if DATABASE.search(name):
        return "Refusing to write to " + name + " (live database file)."
    return None


def _forbidden_in_shell(command, tool_name):
    # In PowerShell a backslash separates folders; in Bash it escapes.
    for target in shell_guard.targets(command, bash=tool_name != "PowerShell"):
        name = re.split(r"[\\/]", target)[-1]
        names = [name]
        if any(c in name for c in "*?["):
            # `rm .env*` and `rm app.db*` would take .env, app.db and app.db-wal along.
            names += [name.replace("*", ""), name.replace("*", "wal")]
            if name.startswith("."):
                names += [n for n in (".env", ".dev.vars") if fnmatch.fnmatch(n, name)]
        for candidate in names:
            reason = _forbidden(candidate)
            if reason:
                return reason + " Do not work around this: ask the user to do it."
    return None


def main() -> int:
    # Windows defaults to a legacy code page. Reading the call with it fails on
    # some non-English text, and a call we cannot read is a call we let through.
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace"))
    except Exception:
        return 0
    tool_input = data.get("tool_input") or {}
    if tool_input.get("command"):
        reason = _forbidden_in_shell(tool_input["command"], data.get("tool_name"))
        if reason:
            print(reason, file=sys.stderr)
            return 2
        return 0
    file_path = tool_input.get("file_path") or tool_input.get("notebook_path") or ""
    if not file_path:
        return 0
    reason = _forbidden(file_path)
    if reason:
        print(reason, file=sys.stderr)
        return 2
    # agent_id is present only inside a sub-agent; the main session (the
    # coordinator, or any ordinary session) is never team-scoped.
    if data.get("agent_id") and os.environ.get("HARNESS_TEAM_SCOPE", "").lower() != "off":
        project_dir = os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or os.getcwd()
        reason = team_scope.check(data.get("agent_type"), file_path, project_dir)
        if reason:
            print(reason, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
