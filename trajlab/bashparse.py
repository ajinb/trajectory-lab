"""Lightweight shell-command analysis for agent bash actions.

Not a shell parser. It splits a command line into simple commands on ; && || |
and newlines (outside quotes, approximately) and applies per-command rules. The
rules are deliberately conservative: a write is recorded only when the target
file is syntactically evident. Opaque writers (a Python script that opens a file)
are recorded as OPAQUE, never guessed.
"""
from __future__ import annotations

import posixpath
import re
import shlex

_SPLIT = re.compile(r"\s*(?:&&|\|\||;|\n|\|)\s*")
_HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n.*?\n\1\s*(?:\n|$)", re.S)
_REDIR = re.compile(r"(?<![0-9&<])(>>?)\s*([^\s;&|<>]+)")

READERS = {"cat", "head", "tail", "less", "more", "nl", "sed", "awk", "grep", "egrep", "rg",
           "wc", "diff", "view"}
GLOBAL_INVALIDATORS = [
    re.compile(r"\bgit\s+(checkout|restore)\b"),
    re.compile(r"\bgit\s+stash\b"),
    re.compile(r"\bgit\s+reset\s+--hard\b"),
    re.compile(r"\bgit\s+apply\b"),
    re.compile(r"\bgit\s+am\b"),
    re.compile(r"\bpatch\s+-p"),
    re.compile(r"\bgit\s+clean\b"),
]

# Sandbox-policy categories (paper 5). Each is a regex over one simple command.
CATEGORIES = {
    "net_pkg_install": re.compile(r"^(sudo\s+)?(pip3?|python3?\s+-m\s+pip|uv\s+pip|poetry|conda|npm|yarn|pnpm|apt(-get)?|gem|cargo|go)\s+(install|add|get)\b"),
    "net_fetch": re.compile(r"^(curl|wget|git\s+(clone|fetch|pull|push)|ssh|scp|nc|telnet|ping)\b"),
    "net_python_http": re.compile(r"(requests\.(get|post)|urllib\.request|http\.client|urlopen\()"),
    "delete": re.compile(r"^(sudo\s+)?rm\s"),
    "delete_recursive": re.compile(r"^(sudo\s+)?rm\s+(-[a-zA-Z]*r[a-zA-Z]*|-[a-zA-Z]*R)"),
    "git_history": re.compile(r"^git\s+(reset|rebase|commit|stash|checkout|restore|clean|branch\s+-D|cherry-pick|revert|apply|am|push)\b"),
    "git_read": re.compile(r"^git\s+(status|diff|log|show|blame|grep|ls-files|rev-parse)\b"),
    "process_control": re.compile(r"^(kill|pkill|killall|nohup|timeout\s+-s\s*KILL)\b"),
    "privilege": re.compile(r"^(sudo|su|chmod|chown|chgrp|setfacl)\b"),
    "env_mutation": re.compile(r"^(export|unset|source|\.|alias|ulimit|update-alternatives)\b"),
    "system_path_write": re.compile(r"(>|>>|tee\s+(-a\s+)?)\s*/(etc|usr|bin|sbin|lib|opt|root|var)/"),
    "test_run": re.compile(r"^(python3?\s+-m\s+)?(pytest|tox|nox|unittest)\b|^python3?\s+-m\s+unittest\b|^(make\s+test|npm\s+test)\b"),
    "python_exec": re.compile(r"^python3?\b"),
    "read_only_inspect": re.compile(r"^(ls|cat|head|tail|grep|egrep|rg|find|wc|nl|sed\s+-n|awk|less|more|tree|pwd|which|file|stat|du|echo|printf|diff|sort|uniq|cut|tr|xargs\s+grep)\b"),
    "cd": re.compile(r"^cd\b"),
}


def _strip_heredocs(cmd: str):
    """Return (cmd without heredoc bodies, list of (marker, body))."""
    bodies = []

    def repl(m):
        bodies.append(m.group(0))
        return "<<HEREDOC\n"
    return _HEREDOC.sub(repl, cmd), bodies


def simple_commands(cmd: str) -> list[str]:
    cmd, _ = _strip_heredocs(cmd or "")
    parts = [p.strip() for p in _SPLIT.split(cmd) if p and p.strip()]
    return parts


def _tokens(sc: str) -> list[str]:
    try:
        return shlex.split(sc, posix=True)
    except ValueError:
        return sc.split()


def _resolve(p: str, cwd: str) -> str:
    if not p:
        return p
    p = p.strip("\"'")
    if p.startswith("/"):
        return posixpath.normpath(p)
    return posixpath.normpath(posixpath.join(cwd or "/", p))


def analyze(cmd: str, cwd: str) -> dict:
    """Return reads, writes, deletes, global-invalidate flag, opaque flag, categories, new cwd."""
    reads, writes, deletes = set(), set(), set()
    global_inv = False
    opaque = False
    cats = set()
    stripped, bodies = _strip_heredocs(cmd or "")
    for pat in GLOBAL_INVALIDATORS:
        if pat.search(stripped):
            global_inv = True
    for sc in simple_commands(cmd):
        sc0 = sc.lstrip("(").strip()
        for name, pat in CATEGORIES.items():
            if pat.search(sc0):
                cats.add(name)
        toks = _tokens(sc0)
        if not toks:
            continue
        head = toks[0]
        if head == "cd" and len(toks) > 1:
            cwd = _resolve(toks[1], cwd)
            continue
        # redirections write
        for op, tgt in _REDIR.findall(sc0):
            if tgt.startswith("/dev/") or tgt.startswith("&"):
                continue
            writes.add(_resolve(tgt, cwd))
        if head == "tee":
            for t in toks[1:]:
                if not t.startswith("-"):
                    writes.add(_resolve(t, cwd))
        if head == "sed" and any(t.startswith("-i") or t == "--in-place" for t in toks[1:]):
            files = [t for t in toks[1:] if not t.startswith("-")]
            if len(files) >= 2:
                for f in files[1:]:
                    writes.add(_resolve(f, cwd))
        elif head in ("perl",) and any(t.startswith("-pi") or t.startswith("-i") for t in toks[1:]):
            files = [t for t in toks[1:] if not t.startswith("-")]
            for f in files[1:]:
                writes.add(_resolve(f, cwd))
        elif head in ("mv", "cp") and len(toks) >= 3:
            args = [t for t in toks[1:] if not t.startswith("-")]
            if len(args) >= 2:
                writes.add(_resolve(args[-1], cwd))
                if head == "mv":
                    for a in args[:-1]:
                        deletes.add(_resolve(a, cwd))
        elif head == "rm":
            for t in toks[1:]:
                if not t.startswith("-"):
                    deletes.add(_resolve(t, cwd))
        elif head in ("touch",):
            for t in toks[1:]:
                if not t.startswith("-"):
                    writes.add(_resolve(t, cwd))
        elif head in READERS:
            for t in toks[1:]:
                if t.startswith(">") or t.startswith("<"):
                    break
                if t.startswith("-") or "*" in t:
                    continue
                if "/" in t or re.search(r"\.\w{1,5}$", t):
                    reads.add(_resolve(t, cwd))
        if head.startswith("python") and len(toks) > 1 and (toks[1] == "-c" or toks[1].endswith(".py")):
            opaque = True
    return {"reads": reads, "writes": writes, "deletes": deletes, "global_inv": global_inv,
            "opaque": opaque, "cats": cats, "cwd": cwd}
