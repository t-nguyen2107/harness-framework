"""Find the files a shell command would write, move or delete.

Called by check_write.py for Bash / PowerShell tool calls, so that
`rm app.sqlite` or `echo x > .env` meets the same denylist as the Write tool.

This is a best-effort guard against mistakes, not a sandbox. Not covered:
  - scripts and interpreters   python -c "os.remove('app.db')", make clean
  - paths built at run time    f=app.db; rm $f
  - whole directories          rm -rf db/
  - SQL run by a client        sqlite3 app.db "DROP TABLE users"
"""

from __future__ import annotations

import re

# A heredoc body is data, not commands: keep the first line, drop the body.
_HEREDOC = re.compile(
    r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n(?:.*?\n)??[ \t]*\2(?=[\s)]|$)", re.S
)
_SUBSHELL = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
_OPERATORS = ";|&()<>\n`"
_ASSIGNMENT = re.compile(r"^\w+=")

# Words that come before the real command.
_PREFIXES = {
    "sudo", "env", "command", "time", "nohup", "xargs", "exec", "builtin",
    "then", "do", "else", "if", "while", "!", "{",
}
_SHELLS = {"bash", "sh", "zsh", "dash", "pwsh", "powershell", "cmd"}
_SHELL_RUN_FLAG = re.compile(r"^(-[a-z]*c|-command|/c)$", re.I)

# Every argument is changed or removed.
_ALL_ARGS = {
    "rm", "unlink", "shred", "truncate", "mv", "tee", "rmdir", "del", "erase", "rd", "ri",
    "remove-item", "move-item", "rename-item", "set-content", "add-content",
    "clear-content", "out-file", "new-item", "mi", "sc", "ac", "clc", "ni", "move", "ren",
}
# Only the destination is changed; reading from a protected file is allowed.
_LAST_ARG = {"cp", "install", "rsync", "ln", "copy-item", "copy", "cpi"}
_IN_PLACE = re.compile(r"^(-[a-zA-Z]*i.*|--in-place.*)$")


def _tokens(command, backslash_escapes):
    """Yield (kind, text): "op", "word", or "dq" for a word with a "..." part."""
    word, kind, i = None, "word", 0
    while i < len(command):
        ch = command[i]
        if ch in "'\"":
            word, i = word or "", i + 1
            if ch == '"':
                kind = "dq"
            while i < len(command) and command[i] != ch:
                if ch == '"' and backslash_escapes and command[i] == "\\" and i + 1 < len(command):
                    i += 1
                word += command[i]
                i += 1
        elif ch == "\\" and backslash_escapes and i + 1 < len(command):
            i += 1
            if command[i] != "\n":
                word = (word or "") + command[i]
        elif ch == "#" and word is None:
            while i + 1 < len(command) and command[i + 1] != "\n":
                i += 1
        elif ch in _OPERATORS or ch in " \t\r":
            if word is not None:
                yield kind, word
            word, kind = None, "word"
            if ch in _OPERATORS:
                yield "op", ch
        else:
            word = (word or "") + ch
        i += 1
    if word is not None:
        yield kind, word


def _command_targets(words, backslash_escapes):
    """Files changed by one simple command, given as a list of words."""
    while words and (words[0].lower() in _PREFIXES or _ASSIGNMENT.match(words[0])):
        words = words[1:]
        while words and words[0].startswith("-"):  # sudo -E, xargs -0
            words = words[1:]
    if not words:
        return []
    name = re.split(r"[\\/]", words[0])[-1].lower()
    name = name[:-4] if name.endswith(".exe") else name
    args = words[1:]
    files = [a for a in args if a and not a.startswith("-")]

    if name in _SHELLS:
        for i, arg in enumerate(args):
            if _SHELL_RUN_FLAG.match(arg):
                return targets(" ".join(args[i + 1:]), backslash_escapes)
        return []
    if name == "git" and args[:1] in (["rm"], ["mv"]):
        # `git rm --cached` only untracks: the right fix for a committed secret.
        return [] if "--cached" in args else files[1:]
    if name in _ALL_ARGS:
        return files
    if name in _LAST_ARG:
        return files[-1:]
    if name in ("sed", "perl") and any(_IN_PLACE.match(a) for a in args):
        return files[1:]  # the first one is the script
    if name == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if name in ("curl", "wget"):
        flags = ("-o", "--output") if name == "curl" else ("-O", "--output-document")
        return [args[i + 1] for i, a in enumerate(args[:-1]) if a in flags]
    if name == "find" and ("-delete" in args or {"rm", "unlink", "shred"} & set(args)):
        return files
    return []


def targets(command, backslash_escapes=True):
    """Paths (or globs) that `command` writes, moves or deletes."""
    command = _HEREDOC.sub(lambda m: m.group(3), command)
    found, words = [], []
    redirect = None  # ">" or "<" while waiting for the file name after it
    for kind, text in _tokens(command, backslash_escapes):
        if kind == "op":
            if text in "<>":
                redirect = text
            elif redirect and text in "|&":  # >| and >&
                pass
            else:
                found += _command_targets(words, backslash_escapes)
                words, redirect = [], None
            continue
        if kind == "dq":
            for m in _SUBSHELL.finditer(text):
                found += targets(m.group(1) or m.group(2) or "", backslash_escapes)
        if redirect:
            if redirect == ">":
                found.append(text)
            redirect = None
        else:
            words.append(text)
    return found + _command_targets(words, backslash_escapes)
