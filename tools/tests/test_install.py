"""Tests for the installer (tools/install.py).

Run from the framework root:   python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

INSTALL = Path(__file__).resolve().parents[1] / "install.py"


class Install(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.app = Path(self._tmp.name).resolve() / "my app"  # a space, as in many Windows paths
        self.app.mkdir()
        self.settings = self.app / ".claude" / "settings.json"

    def run_install(self, *flags):
        return subprocess.run([sys.executable, str(INSTALL), str(self.app), *flags], capture_output=True)

    def write_settings(self, text):
        self.settings.parent.mkdir(exist_ok=True)
        self.settings.write_text(text, encoding="utf-8")

    def hook_groups(self):
        return json.loads(self.settings.read_text(encoding="utf-8"))["hooks"]["PreToolUse"]

    def test_hook_only_adds_nothing_outside_dot_claude(self):
        done = self.run_install()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual([p.name for p in self.app.iterdir()], [".claude"])
        self.assertIn("Bash", self.hook_groups()[0]["matcher"])

    def test_keeps_other_settings_and_replaces_an_old_hook(self):
        mine = {"matcher": "Bash", "hooks": [{"type": "command", "command": "mine.sh"}]}
        old = {"matcher": "Write|Edit", "hooks": [{"type": "command", "command": "python tools/hooks/check_write.py"}]}
        self.write_settings(json.dumps({"model": "đặc biệt", "hooks": {"PreToolUse": [old, mine]}}, ensure_ascii=False))
        self.assertEqual(self.run_install().returncode, 0)
        self.assertEqual(self.run_install().returncode, 0)
        groups = self.hook_groups()
        self.assertEqual(groups[0], mine)
        self.assertEqual(len(groups), 2)
        self.assertEqual(json.loads(self.settings.read_text(encoding="utf-8"))["model"], "đặc biệt")

    def test_broken_settings_are_left_alone(self):
        self.write_settings("{ // comment\n}")
        self.assertEqual(self.run_install("--full").returncode, 1)
        self.assertEqual(self.settings.read_text(encoding="utf-8"), "{ // comment\n}")
        self.assertEqual([p.name for p in self.app.iterdir()], [".claude"])

    def test_full_never_overwrites_and_starts_with_empty_memory(self):
        (self.app / "AGENTS.md").write_text("mine", encoding="utf-8")
        done = self.run_install("--full")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((self.app / "AGENTS.md").read_text(encoding="utf-8"), "mine")
        self.assertIn(b"Kept your version of: AGENTS.md", done.stdout)
        self.assertTrue((self.app / ".claude" / "agents" / "qa-qc.md").exists())
        self.assertNotIn("ADR-0", (self.app / "memory" / "MEMORY.md").read_text(encoding="utf-8"))
        self.assertEqual([p.name for p in (self.app / "memory" / "decisions").glob("0*")], ["000-template.md"])

    def test_full_keeps_changed_generated_and_hook_files(self):
        mine = [".claude/agents/dev.md", ".claude/skills/ci-local/SKILL.md", ".claude/skills/ci-local/extra.md",
                "memory/MEMORY.md"]
        for rel in mine:
            (self.app / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.app / rel).write_text("raise SystemExit('mine')", encoding="utf-8")
        done = self.run_install("--full")
        self.assertEqual(done.returncode, 0, done.stderr)
        for rel in mine:
            self.assertEqual((self.app / rel).read_text(encoding="utf-8"), "raise SystemExit('mine')", rel)
        self.assertTrue((self.app / ".claude" / "agents" / "qa-qc.md").exists())
        # The guides' next step, run inside the project, keeps them too.
        done = subprocess.run([sys.executable, str(self.app / "tools" / "install.py")], capture_output=True)
        self.assertNotEqual(done.stdout.find(b"dev.md"), -1, done.stderr)
        for rel in mine[:3]:
            self.assertEqual((self.app / rel).read_text(encoding="utf-8"), "raise SystemExit('mine')", rel)

    def test_full_twice_reports_nothing_kept(self):
        self.run_install("--full")
        self.assertNotIn(b"Kept", self.run_install("--full").stdout)

    def test_foreign_hook_script_at_our_path_is_not_a_success(self):
        (self.app / "tools" / "hooks").mkdir(parents=True)
        (self.app / "tools" / "hooks" / "check_write.py").write_text("", encoding="utf-8")
        self.assertEqual(self.run_install("--full").returncode, 1)
        self.assertFalse(self.settings.exists())

    def test_file_in_the_way_stops_before_writing(self):
        (self.app / "tools").write_text("a file", encoding="utf-8")
        self.assertEqual(self.run_install("--full").returncode, 1)
        self.assertEqual([p.name for p in self.app.iterdir()], ["tools"])

    def test_dot_claude_or_agents_as_a_file(self):
        self.settings.parent.mkdir()
        (self.settings.parent / "agents").write_text("a file", encoding="utf-8")
        self.assertEqual(self.run_install("--full").returncode, 1)
        self.assertEqual([p.name for p in self.app.iterdir()], [".claude"])
        (self.settings.parent / "agents").unlink()
        self.settings.parent.rmdir()
        self.settings.parent.write_text("a file", encoding="utf-8")
        done = self.run_install()
        self.assertEqual(done.returncode, 1)
        self.assertNotIn(b"Traceback", done.stderr)

    def test_target_generator_is_not_run(self):
        (self.app / "tools").mkdir()
        (self.app / "tools" / "gen_subagents.py").write_text("raise SystemExit('mine')", encoding="utf-8")
        self.assertEqual(self.run_install("--full").returncode, 0)
        self.assertTrue((self.app / ".claude" / "agents" / "dev.md").exists())

    def test_non_ascii_path(self):
        self.app = self.app.rename(self.app.with_name("dự án"))
        done = self.run_install()
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("dự án", done.stdout.decode("utf-8"))

    def test_disabled_hooks_are_not_a_success(self):
        self.write_settings('{"disableAllHooks": true}')
        self.assertEqual(self.run_install().returncode, 1)

    def test_similar_script_names_are_kept(self):
        self.write_settings(json.dumps({"hooks": {"PreToolUse": [
            {"matcher": "Write", "hooks": [{"type": "command", "command": "python my/precheck_write.py"}]}]}}))
        self.assertEqual(self.run_install().returncode, 0)
        self.assertEqual(len(self.hook_groups()), 2)

    def test_missing_folder_fails(self):
        self.app.rmdir()
        self.assertEqual(self.run_install().returncode, 1)


if __name__ == "__main__":
    unittest.main()
