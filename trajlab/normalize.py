"""Normalize OpenHands and SWE-agent trajectories into one step schema.

A trajectory becomes a list of Step dicts, one per agent action, in order:

    i          action index (0-based)
    kind       view | edit | create | insert | undo | bash | search | nav | think | finish | other
    tool       raw tool or command name
    path       absolute file path the action addresses (None if none)
    anchor     content anchor of an edit (OpenHands str_replace old_str)
    new        replacement / created text
    rng        (start, end) line range for SWE-agent edits or view ranges
    cmd        raw shell command (bash kind) or command line (SWE-agent)
    obs        observation text returned to the agent
    err        None, or a short error class from the observation
    text       the agent's own message text for this turn (reasoning)
    in_chars   characters of context the model read to produce this action
    out_chars  characters the model generated for this action
    open_file  SWE-agent only: the file the editor had open when the action ran

Characters, not tokens, are the accounting unit. Analyses convert with a stated
chars-per-token ratio; no tokenizer is downloaded.
"""
from __future__ import annotations

import os

import json
import re

OH_ERR_PATTERNS = [
    ("nomatch", re.compile(r"No replacement was performed, old_str .* did not appear verbatim", re.S)),
    ("multi", re.compile(r"No replacement was performed\. Multiple occurrences")),
    ("range", re.compile(r"Invalid `view_range` parameter")),
    ("nopath", re.compile(r"The path \S+ does not exist")),
    ("exists", re.compile(r"File already exists at")),
    ("sameval", re.compile(r"Invalid `new_str` parameter")),
]


def _oh_err(obs: str) -> str | None:
    if not obs.startswith("ERROR") and not obs.startswith("No replacement"):
        return None
    for name, pat in OH_ERR_PATTERNS:
        # search the whole message: the diagnosis follows the quoted old_str, which can be long
        if pat.search(obs):
            return name
    return "other"


def normalize_openhands(row: dict) -> dict:
    traj = row["trajectory"]
    steps = []
    prompt_chars = 0
    prompt_parts = []
    ctx = 0  # running context characters
    pending = {}  # tool_call_id -> step
    for m in traj:
        role = m["role"]
        content = m.get("content") or ""
        if role in ("system", "user") and not steps and not pending:
            prompt_parts.append(content)
            prompt_chars += len(content)
            ctx += len(content)
            continue
        if role == "assistant":
            calls = m.get("tool_calls") or []
            args_chars = sum(len(c["function"]["arguments"] or "") for c in calls)
            out = len(content) + args_chars
            first = True
            for c in calls:
                name = c["function"]["name"]
                try:
                    a = json.loads(c["function"]["arguments"] or "{}")
                except Exception:
                    a = {}
                st = {"i": len(steps), "tool": name, "path": None, "anchor": None, "new": None,
                      "rng": None, "cmd": None, "obs": "", "err": None,
                      "text": content if first else "", "in_chars": ctx,
                      "out_chars": out if first else 0, "open_file": None}
                first = False
                if name == "str_replace_editor":
                    cmd = a.get("command")
                    st["path"] = a.get("path")
                    if cmd == "view":
                        st["kind"] = "view"
                        vr = a.get("view_range")
                        if isinstance(vr, list) and len(vr) == 2:
                            st["rng"] = (vr[0], vr[1])
                    elif cmd == "str_replace":
                        st["kind"] = "edit"
                        st["anchor"] = a.get("old_str")
                        st["new"] = a.get("new_str")
                    elif cmd == "create":
                        st["kind"] = "create"
                        st["new"] = a.get("file_text")
                    elif cmd == "insert":
                        st["kind"] = "insert"
                        st["new"] = a.get("new_str")
                        st["rng"] = (a.get("insert_line"), a.get("insert_line"))
                    elif cmd == "undo_edit":
                        st["kind"] = "undo"
                    else:
                        st["kind"] = "other"
                elif name == "execute_bash":
                    st["kind"] = "bash"
                    st["cmd"] = a.get("command") or ""
                elif name == "think":
                    st["kind"] = "think"
                    st["text"] = (st["text"] + "\n" + (a.get("thought") or "")).strip()
                elif name == "finish":
                    st["kind"] = "finish"
                else:
                    st["kind"] = "other"
                steps.append(st)
                pending[c["id"]] = st
            ctx += out
            if not calls:
                ctx += 0
            continue
        if role == "tool":
            st = pending.pop(m.get("tool_call_id"), None)
            if st is not None:
                st["obs"] = content
                if st["tool"] == "str_replace_editor":
                    st["err"] = _oh_err(content)
            ctx += len(content)
            continue
        # later user messages (rare): count as context
        ctx += len(content)
    return {
        "corpus": "openhands",
        "prompt_text": "\n".join(prompt_parts),
        "root": (re.findall(r"/workspace/[^/\s<]+", "\n".join(prompt_parts)) or ["/workspace"])[0],
        "traj_id": row["trajectory_id"],
        "instance_id": row["instance_id"],
        "repo": row["repo"],
        "model": "qwen3-coder-480b",
        "resolved": int(row["resolved"] or 0),
        "exit_status": row["exit_status"],
        "prompt_chars": prompt_chars,
        "steps": steps,
    }


# ---------------------------------------------------------------- SWE-agent

_SA_BLOCK = re.compile(r"```[a-z]*\n?(.*?)```", re.S)
_SA_EDIT = re.compile(r"^edit\s+(\d+)\s*:\s*(\d+)\s*\n(.*?)\n?end_of_edit", re.S)
_SA_OPENFILE = re.compile(r"\(Open file: ([^)]*)\)")
_SA_FILEHDR = re.compile(r"\[File: (\S+) \((\d+) lines total\)\]")


def _sa_command(text: str) -> str:
    blocks = _SA_BLOCK.findall(text or "")
    return blocks[-1].strip() if blocks else ""


def _sa_err(cmd0: str, obs: str) -> str | None:
    if obs.startswith("Your proposed edit has introduced new syntax error"):
        return "lint"
    if obs.startswith("Usage:"):
        return "usage"
    if "command not found" in obs[:300]:
        return "notfound"
    if cmd0 == "edit" and not obs.startswith("[File:"):
        return "other"
    return None


def normalize_sweagent(row: dict, traj_id: str) -> dict:
    traj = row["trajectory"]
    steps = []
    prompt_chars = len(traj[0].get("system_prompt") or "") if traj else 0
    prompt_parts = [traj[0].get("system_prompt") or ""] if traj else []
    ctx = prompt_chars
    open_file = None
    started = False
    for k, m in enumerate(traj):
        role = m["role"]
        text = m.get("text") or ""
        if role in ("system", "user") and not started:
            if role == "user":
                prompt_chars += len(text)
                prompt_parts.append(text)
            ctx += len(text)
            if role == "user" and k + 1 < len(traj) and traj[k + 1]["role"] == "ai":
                started = True
            continue
        if role == "ai":
            cmd = _sa_command(text)
            cmd0 = cmd.split()[0] if cmd.split() else ""
            st = {"i": len(steps), "tool": cmd0, "path": None, "anchor": None, "new": None,
                  "rng": None, "cmd": cmd, "obs": "", "err": None, "text": text,
                  "in_chars": ctx, "out_chars": len(text), "open_file": open_file}
            em = _SA_EDIT.match(cmd)
            if cmd0 == "edit":
                st["kind"] = "edit"
                st["path"] = open_file
                if em:
                    st["rng"] = (int(em.group(1)), int(em.group(2)))
                    st["new"] = em.group(3)
            elif cmd0 in ("open", "goto", "scroll_up", "scroll_down"):
                st["kind"] = "view"
                parts = cmd.split()
                if cmd0 == "open" and len(parts) > 1:
                    st["path"] = parts[1].strip("\"'")
                else:
                    st["path"] = open_file
            elif cmd0 == "create":
                st["kind"] = "create"
                parts = cmd.split()
                st["path"] = parts[1] if len(parts) > 1 else None
                st["new"] = ""
            elif cmd0 in ("search_dir", "search_file", "find_file"):
                st["kind"] = "search"
            elif cmd0 == "submit":
                st["kind"] = "finish"
            elif cmd0 == "":
                st["kind"] = "other"
            else:
                st["kind"] = "bash"
            steps.append(st)
            ctx += len(text)
            continue
        if role == "user" and steps:
            st = steps[-1]
            st["obs"] = text
            st["err"] = _sa_err(st["tool"], text)
            mo = _SA_OPENFILE.findall(text[-400:])
            if mo:
                of = mo[-1].strip()
                open_file = None if of in ("n/a", "") else of
            hdr = _SA_FILEHDR.search(text[:400])
            if hdr and st["kind"] in ("view", "create") and not st["path"]:
                st["path"] = hdr.group(1)
            if st["kind"] == "view" and hdr:
                st["path"] = hdr.group(1)
            ctx += len(text)
    status = row.get("exit_status") or ""
    return {
        "corpus": "sweagent",
        "prompt_text": "\n".join(prompt_parts),
        "root": (re.findall(r"\(Current directory: (/[^)]*)\)", "\n".join(prompt_parts) + "".join((x["obs"] or "")[-200:] for x in steps[:3])) or ["/"])[0],
        "traj_id": traj_id,
        "instance_id": row["instance_id"],
        "repo": row["instance_id"].rsplit("-", 1)[0],
        "model": row.get("model_name"),
        "resolved": int(bool(row.get("target"))),
        "exit_status": status,
        "prompt_chars": prompt_chars,
        "steps": steps,
    }


# ---------------------------------------------------------------- loading

DATA = os.environ.get("TRAJLAB_DATA", "data")
OH_PATH = os.path.join(DATA, "openhands", "trajectories.parquet")
SA_GLOB = os.path.join(DATA, "sweagent", "train-{:05d}-of-00012.parquet")


def chunks():
    """Work units: (corpus, file, row_group). 17 OpenHands groups, SWE-agent groups per shard."""
    import pyarrow.parquet as pq
    out = []
    pf = pq.ParquetFile(OH_PATH)
    out += [("openhands", OH_PATH, g) for g in range(pf.num_row_groups)]
    for s in range(12):
        f = SA_GLOB.format(s)
        pf = pq.ParquetFile(f)
        out += [("sweagent", f, g) for g in range(pf.num_row_groups)]
    return out


def iter_chunk(corpus: str, path: str, group: int, limit: int | None = None):
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(path)
    if corpus == "openhands":
        cols = ["trajectory_id", "instance_id", "repo", "trajectory", "exit_status", "resolved", "model_patch"]
        tbl = pf.read_row_group(group, columns=cols)
        n = tbl.num_rows if limit is None else min(limit, tbl.num_rows)
        for j in range(n):
            row = tbl.slice(j, 1).to_pylist()[0]
            t = normalize_openhands(row)
            t["patch_files"] = patch_files(row.get("model_patch"))
            yield t
    else:
        cols = ["instance_id", "model_name", "target", "trajectory", "exit_status", "generated_patch"]
        tbl = pf.read_row_group(group, columns=cols)
        n = tbl.num_rows if limit is None else min(limit, tbl.num_rows)
        shard = path.rsplit("train-", 1)[1][:5]
        for j in range(n):
            row = tbl.slice(j, 1).to_pylist()[0]
            t = normalize_sweagent(row, f"sa-{shard}-{group}-{j}")
            t["patch_files"] = patch_files(row.get("generated_patch"))
            yield t


_DIFF_FILE = re.compile(r"^diff --git a/(\S+) b/", re.M)


def patch_files(patch: str | None) -> list[str]:
    """Repo-relative paths a unified diff touches."""
    return sorted(set(_DIFF_FILE.findall(patch or "")))
