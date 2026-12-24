"""Tests for the write denylist (tools/hooks/check_write.py).

Run from the framework root:   python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[2] / "tools" / "hooks" / "check_write.py"

BLOCKED = [
    ".env", ".env.local", ".dev.vars", ".dev.vars.staging",
    "server.pem", "tls.KEY", "cert.p12", "id_rsa", "id_ed25519",
    "app.db", "app.sqlite", "app.sqlite3", "app.sqlite-wal", "app.db-shm",
]
ALLOWED = [
    ".env.example", ".dev.vars.example", "id_rsa.pub", "monkey.py",
    "db.py", "database.md", "keys.ts", "schema.sql",
]


def run(name: str) -> int:
    call = {"tool_input": {"file_path": "/project/app/" + name}}
    return subprocess.run(
        [sys.executable, str(HOOK)], input=json.dumps(call), text=True, capture_output=True
    ).returncode


class CheckWrite(unittest.TestCase):
    def test_blocks_secrets_keys_and_databases(self):
        for name in BLOCKED:
            with self.subTest(name):
                self.assertEqual(run(name), 2)

    def test_allows_examples_and_lookalikes(self):
        for name in ALLOWED:
            with self.subTest(name):
                self.assertEqual(run(name), 0)


if __name__ == "__main__":
    unittest.main()
