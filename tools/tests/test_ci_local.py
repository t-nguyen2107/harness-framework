"""Tests for the local CI runner (tools/ci_local.sh).

Each test builds a throwaway repo with a local bare remote and a fake `gh`
that writes the statuses it is asked to post to a file.

Run from the framework root:   python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "tools" / "ci_local.sh"
# Full path: on Windows a bare "bash" starts WSL, not the Git Bash on PATH.
BASH = shutil.which("bash")
FAKE_GH = """#!/usr/bin/env bash
if [ "$1" = repo ]; then echo owner/repo; exit 0; fi
if [ "$1" = api ]; then
  for a in "$@"; do case "$a" in state=* | context=* | description=*) printf '%s;' "$a" ;; esac; done >> "$GH_LOG"
  echo >> "$GH_LOG"
fi
"""


@unittest.skipUnless(BASH and shutil.which("git"), "needs bash and git")
class CiLocal(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        tmp = Path(self._tmp.name)
        self.repo, self.log = tmp / "repo", tmp / "gh.log"
        (tmp / "bin").mkdir()
        gh = tmp / "bin" / "gh"
        gh.write_text(FAKE_GH, newline="\n")
        gh.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": str(tmp / "bin") + os.pathsep + os.environ["PATH"],
            "GH_LOG": str(self.log),
            "GIT_CONFIG_GLOBAL": os.devnull,
        }
        subprocess.run(["git", "init", "-q", "--bare", str(tmp / "remote")], check=True)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.git("checkout", "-q", "-b", "work")
        self.git("remote", "add", "origin", str(tmp / "remote"))

    def git(self, *args):
        who = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *who, *args], cwd=self.repo, env=self.env, check=True, capture_output=True)

    def commit(self, gates, push=True):
        (self.repo / ".ci-local").write_text(gates, newline="\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "gates")
        if push:
            self.git("push", "-q", "origin", "work")

    def ci(self, *flags):
        return subprocess.run(
            [BASH, str(SCRIPT), *flags], cwd=self.repo, env=self.env, encoding="utf-8", capture_output=True
        )

    def states(self):
        if not self.log.exists():
            return []
        return [line.split(";")[0].split("=")[1] for line in self.log.read_text().splitlines()]

    def test_green_run_posts_success(self):
        self.commit("# comment\n\na: true\nb: test \"$CI\" = true\n")
        self.assertEqual(self.ci().returncode, 0)
        self.assertEqual(self.states(), ["pending", "success"])

    def test_red_gate_stops_and_posts_failure(self):
        self.commit("a: true\nb: false\nc: touch reached\n")
        self.assertEqual(self.ci().returncode, 1)
        self.assertEqual(self.states(), ["pending", "failure"])
        self.assertIn("b failed", self.log.read_text())
        self.assertFalse((self.repo / "reached").exists())

    def test_uncommitted_generated_files_are_a_failure(self):
        self.commit("gen: echo x > generated.txt\n")
        self.assertEqual(self.ci().returncode, 1)
        self.assertEqual(self.states(), ["pending", "failure"])

    def test_dirty_tree_is_refused_unless_allowed(self):
        self.commit("a: true\n")
        (self.repo / "new.txt").write_text("x")
        self.assertEqual(self.ci().returncode, 2)
        self.assertEqual(self.ci("--allow-dirty").returncode, 0)
        self.assertEqual(self.states(), [])

    def test_unpushed_commit_posts_nothing(self):
        self.commit("a: true\n", push=False)
        self.assertEqual(self.ci().returncode, 0)
        self.assertEqual(self.states(), [])

    def test_fast_skips_slow_gates_and_never_posts(self):
        self.commit("a: true\nbuild [slow]: false\n")
        done = self.ci("--fast")
        self.assertEqual(done.returncode, 0)
        self.assertIn("skipped (--fast): build", done.stdout)
        self.assertEqual(self.states(), [])
        self.assertEqual(self.ci().returncode, 1)

    def test_nothing_to_check_is_not_green(self):
        self.commit("# no gates\n")
        self.assertNotEqual(self.ci().returncode, 0)
        self.commit("only [slow]: true\n")
        self.assertNotEqual(self.ci("--fast").returncode, 0)
        self.commit("not a gate\n")
        self.assertEqual(self.ci().returncode, 2)
        self.assertEqual(self.states(), [])

    def test_interrupted_run_does_not_stay_pending(self):
        self.commit("a: kill -TERM $PPID; sleep 0.3\n")
        self.assertNotEqual(self.ci().returncode, 0)
        self.assertEqual(self.states(), ["pending", "error"])

    def test_context_and_list(self):
        self.commit("a: echo one: two\nb [slow]: true\n")
        self.assertEqual(self.ci("--list").stdout, "a: echo one: two\nb [slow]: true\n")
        self.ci("--context", "gate")
        self.assertIn("context=gate", self.log.read_text())


if __name__ == "__main__":
    unittest.main()
