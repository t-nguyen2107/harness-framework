"""Install the harness into a project, for Claude Code.

  python tools/install.py ../my-app          the safety hook only
  python tools/install.py ../my-app --full   the hook, roles, workflows and memory
  python tools/install.py                    wire this repo itself

Safe to run again: it updates the hook and keeps your other settings. In --full
mode a file that already exists is never overwritten. The last step sends two
test calls to the installed hook and fails if either is not blocked.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK_FILES = ("check_write.py", "shell_guard.py", "team_scope.py")
FULL = ("AGENTS.md", "harness", "memory", "tools", "team.template")
MATCHER = "Write|Edit|NotebookEdit|Bash|PowerShell"


class InstallError(Exception):
    pass


def find_python():
    """The command that starts Python 3 here. macOS often has only `python3`;
    on Windows `python3` can be a stub that opens the Store."""
    for name in ("python", "python3") if os.name == "nt" else ("python3", "python"):
        try:
            check = [name, "-c", "import sys; sys.exit(sys.version_info < (3, 8))"]
            if subprocess.run(check, capture_output=True, timeout=20).returncode == 0:
                return name
        except (OSError, subprocess.TimeoutExpired):
            continue
    raise InstallError("Python 3.8 or newer is not on PATH, so the hook could not run.")


def load_settings(path):
    if not path.exists():
        return {}
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
        groups = settings.get("hooks", {}).get("PreToolUse", [])
        if all(isinstance(g, dict) and isinstance(g.get("hooks", []), list) for g in groups):
            return settings
    except (ValueError, AttributeError, TypeError):
        pass
    raise InstallError(str(path) + " is not valid Claude Code settings JSON. Fix it and run this again.")


def add_hook(settings, command):
    """Add our hook, or replace the one from an earlier install."""
    groups = settings.setdefault("hooks", {}).setdefault("PreToolUse", [])
    for group in groups:
        group["hooks"] = [h for h in group.get("hooks", []) if "check_write.py" not in str(h.get("command"))]
    groups[:] = [g for g in groups if g["hooks"]]
    groups.append({"matcher": MATCHER, "hooks": [{"type": "command", "command": command}]})
    return settings


def copy_full(target):
    """Copy the framework. Returns the files left alone because they exist."""
    kept = []
    for top in FULL:
        source = ROOT / top
        for src in [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file()):
            rel = src.relative_to(ROOT)
            if "__pycache__" in rel.parts or rel.parts[:2] == ("tools", "tests"):
                continue
            # The decisions of this repo are not the decisions of yours.
            if re.match(r"memory/decisions/(?!000)\d", rel.as_posix()):
                continue
            dst = target / rel
            if rel.parts[:2] != ("tools", "hooks") and dst.exists():
                kept.append(rel.as_posix())
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            if rel.as_posix() == "memory/MEMORY.md":
                text = re.sub(r"(?:^- \[ADR-.*\n)+", "- (none yet)\n", src.read_text(encoding="utf-8"), flags=re.M)
                dst.write_text(text, encoding="utf-8")
            else:
                shutil.copy2(src, dst)
    return kept


def self_test(python, hook, target):
    calls = (
        {"tool_name": "Write", "tool_input": {"file_path": "probe.sqlite"}},
        {"tool_name": "Bash", "tool_input": {"command": "echo test > probe.sqlite"}},
    )
    for call in calls:
        done = subprocess.run([python, str(hook)], input=json.dumps(call).encode(), capture_output=True, cwd=target)
        if done.returncode != 2:
            raise InstallError("Self-test failed: the hook did not block " + call["tool_name"] + ".\n"
                               + done.stderr.decode("utf-8", "replace"))


def install(target, full):
    if not target.is_dir():
        raise InstallError("No such folder: " + str(target))
    python = find_python()
    settings_path = target / ".claude" / "settings.json"
    settings = load_settings(settings_path)  # before anything is written
    itself = target == ROOT
    if itself or full:
        kept = [] if itself else copy_full(target)
        hook_dir = "tools/hooks"
        if kept:
            print("Kept your existing files: " + ", ".join(kept))
            if "AGENTS.md" in kept:
                print("Add the contents of " + str(ROOT / "AGENTS.md") + " to your AGENTS.md yourself.")
        subprocess.run([sys.executable, str(target / "tools" / "gen_subagents.py")], check=True)
    else:
        hook_dir = ".claude/hooks/harness"
        (target / hook_dir).mkdir(parents=True, exist_ok=True)
        for name in HOOK_FILES:
            shutil.copy2(ROOT / "tools" / "hooks" / name, target / hook_dir / name)

    command = python + ' "${CLAUDE_PROJECT_DIR}/' + hook_dir + '/check_write.py"'
    settings_path.parent.mkdir(exist_ok=True)
    text = json.dumps(add_hook(settings, command), indent=2, ensure_ascii=False) + "\n"
    settings_path.write_text(text, encoding="utf-8")
    self_test(python, target / hook_dir / "check_write.py", target)
    print("Hook installed in " + str(settings_path) + " and tested: both test writes were blocked.")
    print("Open a new Claude Code session in " + str(target) + " to use it.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", nargs="?", default=str(ROOT), help="project folder (default: this repo)")
    parser.add_argument("--full", action="store_true", help="also install roles, workflows and memory")
    args = parser.parse_args()
    try:
        install(Path(args.target).resolve(), args.full)
    except InstallError as error:
        print("Not installed. " + str(error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
