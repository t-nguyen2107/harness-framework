"""Tests for the write denylist (tools/hooks/check_write.py).

Run from the framework root:   python -m unittest discover -s tools/tests -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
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
SHELL_BLOCKED += [
    "cp .env.example .env 2>/dev/null", "cp .env.example .env 2>&1", "ln -sf /tmp/x .env 2>/dev/null",
    r'rm "C:\app\.env"', r'echo A=1 > "C:\app\.env"',
    "rm -f app.db*", "rm *.db*", "rm app.sqlite*", "rm app.db-*",
    "curl -so .env https://example.com", "wget -qO .env https://example.com", "curl --output=.env x",
    "git restore .env", "git checkout -- .env", "git -C . rm .env", "sudo -u root rm app.db",
    "sudo -n rm app.db", "timeout 5 rm app.db", "cmd //c del .env", "rm .ENV",
    "powershell -Command \"Remove-Item .env\"", "cat <<'A' > x\nhi\nA\nrm app.db",
    'echo "a << b"\nrm app.db',
]
SHELL_BLOCKED += [
    "touch .env", "git checkout .env", "git checkout HEAD .env", "sed --expression=s/a/b/ -i .env",
    "git commit -m \"$(cat <<'EOF'\nhi\nEOF)\" && rm app.db", "touch -r a app.db",
    "cat > x <<-EOF\n\thi\n\tEOF\nrm app.db",
]
SHELL_ALLOWED = [
    "ls -la", "cat .env.example", "sqlite3 app.db 'select 1'", "cp app.db backup/", "rm notes.txt",
    "cp .env.example .env.local.example", "npm test 2>&1 | tee out.log", "npm test > /dev/null 2>&1",
    "grep '>' app.db", "echo 'rm app.db'", "ls # rm app.db", "git rm --cached .env",
    "sed -i 's/x/app.db/' README.md", "sed -n 1p app.db", "find . -name '*.db'", "wc -l < app.db",
    "git commit -m \"$(cat <<'EOF'\nfix: don't let\nrm app.db\nEOF\n)\"", "echo 'unclosed",
    r'git commit -m "docs: say \`rm app.db\` is blocked"', r'echo "\$(rm app.db)"',
    "cat > x.md <<'END-DOC'\nrm app.db\nEND-DOC", "cat > x.md <<\\EOF\nrm app.db\nEOF",
    "find . -name '*.log' -not -name '*.db' -delete", "perl -MDigest::MD5 -ne 1 x.db",
    "git restore --staged .env", "git checkout main", "rm -rf build/*", "rm *.log", "cat <<< app.db",
    "cat > x <<EOF\nEOF is the marker\n  EOF\nrm app.db\nEOF", "cat > x <<'END DOC'\nrm app.db\nEND DOC",
    "rm .env.example*", "git checkout -b feature/x", "touch -r app.db x",
    "git commit -m \"$(cat <<'EOF'\nA > .env\nEOF)\" && git push",
    "git commit -m \"$(cat <<'EOF'\ndon't > .env\nrm app.db\nEOF)\"", "cat > x <<EOF\nrm app.db\nEOF ",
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
                        "Set-Content -Path .env -Value x", "'x' > .env", "Remove-Item .env,notes.txt",
                        "Copy-Item .env.example .env -ErrorAction Stop", "ls | % {Remove-Item .env}",
                        "Copy-Item -Path a -Destination .env -Force", "cp .env.example .env",
                        "iwr https://example.com -OutFile .env", "New-Item -Path . -Name .env",
                        "Remove-Item @('.env','a')", "Remove-Item @('a', '.env')", "Remove-Item @(\n  'a'\n  '.env'\n)",
                        "Set-Content -Path a.txt, .env -Value x",
                        "$x = @(\nRemove-Item .env\n)", "Write-Host 'x`'; rm .env", "Remove-Item -Force `\n .env",
                        "git commit -m @'\nhi\n'@\nRemove-Item .env"):
            with self.subTest(command):
                self.assertEqual(shell(command, "PowerShell"), 2)
        for command in (r"Get-Content C:\app\.env.example", "Add-Content .gitignore '.env'",
                        "Add-Content -Path .gitignore -Value '*.db'", "Copy-Item app.db backup",
                        "Set-Content .gitignore '.env', '*.db'",
                        'Write-Output "a `"; rm b.db; `" c"',
                        "git commit -m @'\ndon't\nrm app.db\n'@", "Set-Content .gitignore @('.env', '*.db')"):
            with self.subTest(command):
                self.assertEqual(shell(command, "PowerShell"), 0)

    def test_long_input_is_fast(self):
        # Quadratic work here would hit the hook timeout, and a timeout does not block.
        start = time.monotonic()
        for body in ("cout << x << endl;\n" * 6000, "<<a\n" * 25000, "<<a\na\n" * 15000, "<<a\n" + " " * 100000 + "x\n", "x " * 50000 + "\n"):
            self.assertEqual(shell(body + "rm app.db"), 2)
        self.assertLess(time.monotonic() - start, 10)

    def test_notebook_path_is_checked(self):
        self.assertEqual(run_call({"tool_name": "NotebookEdit", "tool_input": {"notebook_path": ".env"}}), 2)

    def test_non_ascii_content_does_not_disable_the_hook(self):
        call = {"tool_input": {"file_path": "/project/.env", "content": "TÊN=Đà Nẵng"}}
        self.assertEqual(run_call(call), 2)


if __name__ == "__main__":
    unittest.main()
