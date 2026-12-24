"""Find the files a shell command would write, move or delete.

Called by check_write.py for Bash / PowerShell tool calls, so that
`rm app.sqlite` or `echo x > .env` meets the same denylist as the Write tool.

This is a best-effort guard against mistakes, not a sandbox. Not covered:
  - scripts and interpreters   python -c "os.remove('app.db')", make clean
  - paths built at run time    f=app.db; rm $f     rm app.{db,log}
  - whole directories          rm -rf db/          rm app.*
  - SQL run by a client        sqlite3 app.db "DROP TABLE users"
  - a script on stdin          bash <<EOF ... EOF
"""

from __future__ import annotations

import bisect
import re

_HEREDOC = re.compile(r"(?<!<)<<(?!<)-?[ \t]*(?:'([^'\n]+)'|\"([^\"\n]+)\"|\\?([\w-]+))")
_HERE_STRING = re.compile(r"@(['\"])[ \t]*\n")
_SUBSHELL = re.compile(r"\$\(([^()]*)\)|`([^`]*)`")
_ASSIGNMENT = re.compile(r"^\w+=")

# Words that come before the real command, with their flags that take a value.
_PREFIXES = {
    "sudo": {"-u", "-g", "-h", "-p", "-C"}, "env": {"-u", "-C"}, "nice": {"-n"},
    "xargs": {"-n", "-I", "-P", "-L", "-d", "-s"}, "timeout": {"-s", "-k"},
    "time": set(), "nohup": set(), "command": set(), "exec": set(), "builtin": set(),
    "then": set(), "do": set(), "else": set(), "if": set(), "while": set(), "!": set(), "{": set(),
}
_SHELLS = {"bash": True, "sh": True, "zsh": True, "dash": True,  # True: \ escapes
           "pwsh": False, "powershell": False, "cmd": False}
_SHELL_RUN_FLAG = re.compile(r"^(-[a-z]*c|-command|//?c)$", re.I)

# Bash: every argument is changed, or only the last one (the destination).
_ALL_ARGS = {"rm", "unlink", "shred", "truncate", "mv", "tee", "rmdir", "touch"}
_LAST_ARG = {"cp", "install", "rsync", "ln"}
_IN_PLACE = {"sed": re.compile(r"^(-[nErsuz]*i.*|--in-place.*)$"),
             "perl": re.compile(r"^-[pnlwe0]*i.*$")}
_DOWNLOAD = {"curl": re.compile(r"^(-[a-zA-Z]*o|--output)$"),
             "wget": re.compile(r"^(-[a-zA-Z]*O|--output-document)$")}

# PowerShell, with the aliases that also exist in cmd.
_PS_ALL = {"remove-item", "rm", "ri", "del", "erase", "rd", "rmdir", "move-item", "mv", "mi",
           "move", "rename-item", "ren", "rni"}
_PS_COPY = {"copy-item", "cp", "cpi", "copy"}
_PS_CONTENT = {"set-content", "sc", "add-content", "ac", "clear-content", "clc", "out-file",
               "new-item", "ni", "tee-object", "tee"}
_PS_WEB = {"invoke-webrequest", "iwr", "invoke-restmethod", "irm", "curl", "wget"}
_PS_PATHS = {"-path", "-literalpath", "-filepath", "-destination", "-newname", "-name", "-outfile"}
_PS_VALUES = {"-value", "-encoding", "-itemtype", "-type", "-erroraction", "-ea",
              "-warningaction", "-filter", "-include", "-exclude", "-inputobject", "-width"}


def _drop_heredocs(command):
    """Remove Bash heredoc bodies: they are data, not commands."""
    if "<<" not in command:
        return command
    lines = command.replace("\r\n", "\n").split("\n")
    ends = {}  # line -> where it occurs; a heredoc ends at a line equal to its delimiter
    for n, line in enumerate(lines):
        # <<- allows leading tabs; `EOF)"` closes the heredoc inside "$(cat <<EOF ...".
        for text in {line, line.lstrip("\t"), line.split(")")[0].rstrip()}:
            ends.setdefault(text, []).append(n)
    out, n = [], 0
    while n < len(lines):
        line = lines[n]
        for m in _HEREDOC.finditer(line):
            closing = ends.get(m.group(1) or m.group(2) or m.group(3), [])
            at = bisect.bisect_right(closing, n)
            if at < len(closing):  # never closed: probably not a heredoc
                n = closing[at]
                _, paren, rest = lines[n].partition(")")
                line += paren + rest
        out.append(_HEREDOC.sub(" ", line))
        n += 1
    return "\n".join(out)


def _open_list(match):
    # Lines of quoted text are list items; anything else is a command to check.
    lines = [line.strip() for line in match.group(1).split("\n") if line.strip()]
    if all(line[0] in "'\"" for line in lines):
        return ", ".join(lines)
    return "\n" + match.group(1) + "\n"


def _simplify_powershell(command):
    """Remove here-strings (data) and backtick escapes, and open up @(...) lists."""
    command = command.replace("\r\n", "\n")
    out, i = [], 0
    for m in _HERE_STRING.finditer(command):
        if m.start() < i:
            continue
        end = command.find("\n" + m.group(1) + "@", m.end() - 1)
        if end < 0:
            break
        out += [command[i:m.start()], "text"]
        i = end + 3
    command = "".join(out) + command[i:]
    command = re.sub(r"`(\n|.)", lambda m: {"\n": " ", '"': ""}.get(m.group(1), m.group(1)), command)
    return re.sub(r"@\(([^()]*)\)", _open_list, command)


def _tokens(command, bash):
    """Yield (kind, text): "op", "word", or "dq" for a word with a "..." part."""
    operators = ";|&()<>\n`" if bash else ";|&(){}<>\n"
    word, kind, i = None, "word", 0
    while i < len(command):
        ch = command[i]
        if ch in "'\"":
            word, i = word or "", i + 1
            if ch == '"' or kind == "dq":
                kind = "dq"
            else:
                kind = "sq"
            while i < len(command) and command[i] != ch:
                # Inside "..." Bash keeps a backslash before any other character.
                if ch == '"' and bash and command[i] == "\\" and command[i + 1:i + 2] in tuple('$`"\\\n'):
                    i += 1
                    # An escaped $ or ` is text: hide it from the subshell search.
                    word += "\0" if command[i] in "$`" else command[i]
                else:
                    word += command[i]
                i += 1
        elif ch == "\\" and bash and i + 1 < len(command):
            i += 1
            if command[i] != "\n":
                word = (word or "") + command[i]
        elif ch == "#" and word is None:
            while i + 1 < len(command) and command[i + 1] != "\n":
                i += 1
        elif ch in operators or ch in " \t\r":
            # The 2 in `2>/dev/null` is a stream number, not an argument.
            if word is not None and not (ch in "<>" and kind == "word" and word.isdigit()):
                yield kind, word
            word, kind = None, "word"
            if ch in operators:
                yield "op", ch
        else:
            word = (word or "") + ch
        i += 1
    if word is not None:
        yield kind, word


def _strip_prefixes(words):
    while words:
        name = words[0].lower()
        if name in _PREFIXES:
            words = words[1:]
            while words and words[0].startswith("-"):  # sudo -u root, xargs -0
                words = words[2:] if words[0] in _PREFIXES[name] else words[1:]
            if name == "timeout":
                words = words[1:]
        elif _ASSIGNMENT.match(words[0]):
            words = words[1:]
        else:
            break
    return words


def _git_targets(args):
    while args and args[0].startswith("-"):  # git -C dir, git -c key=value
        args = args[2:] if args[0] in ("-C", "-c") else args[1:]
    if not args:
        return []
    action, args = args[0], args[1:]
    files = [a for a in args if not a.startswith("-")]
    if action == "rm":
        # `git rm --cached` only untracks: the right fix for a committed secret.
        return [] if "--cached" in args else files
    if action == "restore":
        only_index = {"--staged", "-S"} & set(args) and not {"--worktree", "-W"} & set(args)
        return [] if only_index else files
    if action == "checkout":
        # Without "--" this may be a branch name; a branch called .env is unlikely.
        return args[args.index("--") + 1:] if "--" in args else files
    return files if action == "mv" else []


def _find_targets(args):
    if "-delete" not in args and not {"rm", "unlink", "shred"} & set(args):
        return []
    found = []
    for i, arg in enumerate(args):
        if arg.startswith("-") or arg in "!(":
            break
        found.append(arg)
    for i, arg in enumerate(args[:-1]):
        if arg in ("-name", "-iname", "-path") and args[i - 1] not in ("-not", "!"):
            found.append(args[i + 1])
    return found


def _powershell_targets(name, args):
    joined = []  # `a, b` is one list argument
    for arg in args:
        if joined and joined[-1].endswith(","):
            joined[-1] += arg
        else:
            joined.append(arg)
    args = joined
    named, positional, i = {}, [], 0
    while i < len(args):
        flag, _, inline = args[i].partition(":")
        flag = flag.lower()
        if flag in _PS_PATHS or flag in _PS_VALUES:
            if not inline:
                i += 1
                inline = args[i] if i < len(args) else ""
            named[flag] = inline
        elif not args[i].startswith("-"):
            positional.append(args[i])
        i += 1
    paths = [v for k, v in named.items() if k in _PS_PATHS]
    source = "-path" in named or "-literalpath" in named
    if name in _PS_ALL:
        found = paths + positional
    elif name in _PS_COPY:
        has_destination = source or len(positional) > 1
        found = [named["-destination"]] if "-destination" in named else (
            positional[-1:] if has_destination else [])
    elif name in _PS_CONTENT:
        found = paths or positional[:1]  # the next one is the content
    elif name in _PS_WEB:
        found = [named.get("-outfile", "")]
    else:
        return []
    return [part for path in found for part in path.split(",") if part]


def _command_targets(words, bash):
    """Files changed by one simple command, given as a list of words."""
    words = _strip_prefixes(words)
    if not words:
        return []
    name = re.split(r"[\\/]", words[0])[-1].lower()
    name = name[:-4] if name.endswith(".exe") else name
    args = words[1:]
    files = [a for a in args if a and not a.startswith("-")]

    if name in _SHELLS:
        for i, arg in enumerate(args):
            if _SHELL_RUN_FLAG.match(arg):
                return targets(" ".join(args[i + 1:]), _SHELLS[name])
        return []
    if name == "git":
        return _git_targets(args)
    if not bash:
        return _powershell_targets(name, args)
    if name == "touch" and "-r" in args:  # the file after -r is only read
        at = args.index("-r")
        return [a for a in args[:at] + args[at + 2:] if not a.startswith("-")]
    if name in _ALL_ARGS:
        return files
    if name in _LAST_ARG:
        return files[-1:]
    if name in _IN_PLACE and any(_IN_PLACE[name].match(a) for a in args):
        # The first one is the script, unless it came as --expression=...
        return files if any(a.startswith("--expression=") for a in args) else files[1:]
    if name == "dd":
        return [a[3:] for a in args if a.startswith("of=")]
    if name in _DOWNLOAD:
        return [args[i + 1] for i, a in enumerate(args[:-1]) if _DOWNLOAD[name].match(a)] + [
            a.split("=", 1)[1] for a in args if a.startswith(("--output=", "--output-document="))]
    if name == "find":
        return _find_targets(args)
    return []


def targets(command, bash=True):
    """Paths (or globs) that `command` writes, moves or deletes."""
    command = _drop_heredocs(command) if bash else _simplify_powershell(command)
    found, words = [], []
    redirect = None  # ">" or "<" while waiting for the file name after it
    for kind, text in _tokens(command, bash):
        if kind == "op":
            if text in "<>":
                redirect = text
            elif redirect and text in "|&":  # >| and >&
                pass
            else:
                found += _command_targets(words, bash)
                words, redirect = [], None
            continue
        if kind == "dq":
            for m in _SUBSHELL.finditer(text):
                found += targets(m.group(1) or m.group(2) or "", bash)
        if redirect:
            if redirect == ">":
                found.append(text)
            redirect = None
        else:
            words.append(text)
    return found + _command_targets(words, bash)
