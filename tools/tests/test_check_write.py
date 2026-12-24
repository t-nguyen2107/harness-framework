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


SHELL_BLOCKED = [
    "rm db/app.sqlite", "rm -f -- ./app.db", "sudo rm -rf app.db-wal", "rm *.sqlite", "rm .env*",
    "cd db && rm app.db", "ls; rm app.db", "ls\nrm app.db", 'rm "my dir/app.db"',
    "echo A=1 > .env", "echo A=1 >> app/.env", "echo A=1 >.env", ": >| app.db", "cmd &> app.db",
    "cat > .env <<'EOF'\nA=1\nEOF", "echo A=1 | tee -a .env", "cp .env.example .env",
    "mv app.db old", "sed -i 's/a/b/' .env", "sed -i '' 's/a/b/' .env", "truncate -s 0 app.db",
    "dd if=/dev/zero of=app.db", "find . -name '*.db' -delete", "find . -name '*.db' -exec rm {} \\;",
    "bash -c 'rm app.db'", 'echo "$(rm app.db)"', "FOO=1 rm app.db", "git rm .env",
    "curl -o .env https://example.com/x", "if true; then rm app.db; fi", "echo 'Đã xoá'; rm app.db",
]
SHELL_ALLOWED = [
    "ls -la", "cat .env.example", "sqlite3 app.db 'select 1'", "cp app.db backup/", "rm notes.txt",
    "cp .env.example .env.local.example", "npm test 2>&1 | tee out.log", "npm test > /dev/null 2>&1",
    "grep '>' app.db", "echo 'rm app.db'", "ls # rm app.db", "git rm --cached .env",
    "sed -i 's/x/app.db/' README.md", "sed -n 1p app.db", "find . -name '*.db'", "wc -l < app.db",
    "git commit -m \"$(cat <<'EOF'\nfix: don't let\nrm app.db\nEOF\n)\"", "echo 'unclosed",
]


def run_call(call: dict) -> int:
    # Raw UTF-8, as Claude Code sends it.
    return subprocess.run(
        [sys.executable, str(HOOK)],
        input=json.dumps(call, ensure_ascii=False).encode("utf-8"), capture_output=True,
    ).returncode


def run(name: str) -> int:
    return run_call({"tool_input": {"file_path": "/project/app/" + name}})


def shell(command: str, tool: str = "Bash") -> int:
    return run_call({"tool_name": tool, "tool_input": {"command": command}})


class CheckWrite(unittest.TestCase):
    def test_blocks_secrets_keys_and_databases(self):
        for name in BLOCKED:
            with self.subTest(name):
                self.assertEqual(run(name), 2)

    def test_allows_examples_and_lookalikes(self):
        for name in ALLOWED:
            with self.subTest(name):
                self.assertEqual(run(name), 0)

    def test_blocks_shell_commands_that_change_protected_files(self):
        for command in SHELL_BLOCKED:
            with self.subTest(command):
                self.assertEqual(shell(command), 2)

    def test_allows_other_shell_commands(self):
        for command in SHELL_ALLOWED:
            with self.subTest(command):
                self.assertEqual(shell(command), 0)

    def test_powershell(self):
        for command in (r"Remove-Item C:\app\.env", r"del .\app.db", "'x' | Out-File .env",
                        "Set-Content -Path .env -Value x", "'x' > .env"):
            with self.subTest(command):
                self.assertEqual(shell(command, "PowerShell"), 2)
        self.assertEqual(shell(r"Get-Content C:\app\.env.example", "PowerShell"), 0)

    def test_non_ascii_content_does_not_disable_the_hook(self):
        call = {"tool_input": {"file_path": "/project/.env", "content": "TÊN=Đà Nẵng"}}
        self.assertEqual(run_call(call), 2)


if __name__ == "__main__":
    unittest.main()
