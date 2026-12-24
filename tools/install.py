"""Install the harness into a project, for Claude Code.

  python tools/install.py ../my-app          the safety hook only
  python tools/install.py ../my-app --full   the hook, roles, workflows and memory
  python tools/install.py                    wire this repo itself

Safe to run again: it keeps your other settings and updates the hook in
.claude/hooks/harness. With --full, or inside a project, a file that already
exists is never overwritten: the ones that differ are listed. The last step sends two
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
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK_FILES = ("check_write.py", "shell_guard.py", "team_scope.py")
FULL = ("AGENTS.md", "harness", "memory", "tools", "team.template")
OUR_HOOK = re.compile(r"hooks[\\/](harness[\\/])?check_write\.py")
MATCHER = "Write|Edit|NotebookEdit|Bash|PowerShell"


class InstallError(Exception):
    pass


def find_python():
    """The command that starts Python 3 here. macOS often has only `python3`;
    on Windows `python3` can be a stub that opens the Store."""
    for name in ("python", "python3") if os.name == "nt" else ("python3", "python"):
        try:
            check = [name, "-c", "import sys; sys.exit(sys.version_info < (3, 9))"]
            if subprocess.run(check, capture_output=True, timeout=20).returncode == 0:
                return name
        except (OSError, subprocess.TimeoutExpired):
            continue
    raise InstallError("Python 3.9 or newer is not on PATH, so the hook could not run.")


def load_settings(path):
    if path.parent.is_file() or path.is_dir():
        raise InstallError(str(path) + " cannot be written: check what .claude is in your project.")
    if not path.exists():
        return {}
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
        groups = settings.get("hooks", {}).get("PreToolUse", [])
        if isinstance(groups, list) and all(isinstance(h, dict) for g in groups for h in g.get("hooks", [])):
            return settings
    except (ValueError, AttributeError, TypeError):
        pass
    raise InstallError(str(path) + " is not valid Claude Code settings JSON. Fix it and run this again.")


def check_hooks_enabled(target, settings):
    local = target / ".claude" / "settings.local.json"
    try:
        disabled = json.loads(local.read_text(encoding="utf-8-sig")).get("disableAllHooks")
    except (OSError, ValueError, AttributeError):
        disabled = False
    if disabled or settings.get("disableAllHooks"):
        raise InstallError('"disableAllHooks" is on in .claude, so no hook would run. Turn it off first.')


def add_hook(settings, command):
    """Add our hook, or replace the one from an earlier install."""
    groups = settings.setdefault("hooks", {}).setdefault("PreToolUse", [])
    for group in groups:
        group["hooks"] = [h for h in group.get("hooks", []) if not OUR_HOOK.search(str(h.get("command")))]
    groups[:] = [g for g in groups if g["hooks"]]
    groups.append({"matcher": MATCHER, "hooks": [{"type": "command", "command": command}]})
    return settings


def full_files():
    """Yield (path in the project, content) for every file of a --full install."""
    for top in FULL:
        source = ROOT / top
        for src in [source] if source.is_file() else sorted(p for p in source.rglob("*") if p.is_file()):
            rel = src.relative_to(ROOT).as_posix()
            if "__pycache__" in rel or rel.startswith("tools/tests/"):
                continue
            # The decisions of this repo are not the decisions of yours.
            if re.match(r"memory/decisions/(?!000)\d", rel):
                continue
            content = src.read_bytes()
            if rel == "memory/MEMORY.md":
                content = re.sub(rb"(?m)(?:^- \[ADR-.*\n)+", b"- (none yet)\n", content)
            yield rel, content


def check_free(target, paths):
    for rel in paths:
        dst = target / rel
        if dst.is_dir() or any(p.is_file() for p in dst.parents):
            raise InstallError("A file or folder in your project is in the way of " + rel + ".")


def add_files(target, files):
    """Write the files that do not exist yet. Returns those that exist and differ."""
    kept = []
    for rel, content in files:
        dst = target / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(content)
        elif dst.read_bytes() != content:
            kept.append(rel)
    return kept


def generated_files(target):
    """Subagents, rule and skills made from the project's harness/, built in a
    temporary folder so that nothing in the project is replaced."""
    with tempfile.TemporaryDirectory() as tmp:
        build = Path(tmp)
        shutil.copytree(target / "harness", build / "harness")
        (build / "tools").mkdir()
        shutil.copy2(ROOT / "tools" / "gen_subagents.py", build / "tools")
        subprocess.run([sys.executable, str(build / "tools" / "gen_subagents.py")], check=True, capture_output=True)
        return [(p.relative_to(build).as_posix(), p.read_bytes())
                for p in sorted((build / ".claude").rglob("*")) if p.is_file()]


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
    check_hooks_enabled(target, settings)
    if target == ROOT or full:
        hook_dir = "tools/hooks"
        files = [] if target == ROOT else list(full_files())
        check_free(target, [rel for rel, _ in files] + [".claude/" + d + "/x" for d in ("agents", "rules", "skills")])
        kept = add_files(target, files)
        generated = generated_files(target)
        check_free(target, [rel for rel, _ in generated])
        kept += add_files(target, generated)
        if kept:
            print("Kept your version of: " + ", ".join(kept))
        if any(rel.startswith("tools/hooks/") for rel in kept):
            print("Your hook files differ from this version. To update one, delete it and run this again.")
        if any(rel.startswith(".claude/") for rel in kept):
            print("To replace the kept .claude files, run tools/gen_subagents.py in the project.")
        if "AGENTS.md" in kept:
            print("Add what you need from " + str(ROOT / "AGENTS.md") + " to your AGENTS.md yourself.")
    else:
        hook_dir = ".claude/hooks/harness"
        (target / hook_dir).mkdir(parents=True, exist_ok=True)
        for name in HOOK_FILES:
            shutil.copy2(ROOT / "tools" / "hooks" / name, target / hook_dir / name)

    command = python + ' "${CLAUDE_PROJECT_DIR}/' + hook_dir + '/check_write.py"'
    self_test(python, target / hook_dir / "check_write.py", target)
    settings_path.parent.mkdir(exist_ok=True)
    text = json.dumps(add_hook(settings, command), indent=2, ensure_ascii=False) + "\n"
    settings_path.write_text(text, encoding="utf-8")
    print("Hook installed in " + str(settings_path) + " and tested: both test writes were blocked.")
    print("Open a new Claude Code session in " + str(target) + " to use it.")


def main():
    for stream in (sys.stdout, sys.stderr):  # paths may not fit the Windows code page
        stream.reconfigure(encoding="utf-8")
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
