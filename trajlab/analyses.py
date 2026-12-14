"""One pass over a normalized trajectory, producing records for all five studies.

Studies
  coh    context coherence: provenance and freshness of every edit's addressing
  reuse  observation reuse streams and trace-driven context-eviction simulation
  econ   per-step context and generation accounting
  slice  evidence slices behind every mutating action
  sbx    shell-command categories for sandbox-policy replay

Provenance model. An observation is the text a tool returned. A *carrier token*
is an identifier (>= 4 chars) whose first appearance in the trajectory is inside
an observation, i.e. not in the system/issue prompt and not first produced by the
agent. When an action uses a carrier token, the action *references* the most
recent observation that contained it (its holder). This is a lexical proxy for
information flow; `anchor_agreement` in the coh records measures it against the
exact provenance of OpenHands edit anchors.
"""
from __future__ import annotations

import posixpath
import re
from collections import OrderedDict, deque

from .bashparse import analyze as bash_analyze

IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")
STOP = set("""self None True False return import from print this that with have will
should would could there their which when what where while then than they them into
make made need needs only also just like first last next file files line lines code
value values test tests error errors using used each other some more most such data
true false none args kwargs class init main name type self_ path paths""".split())

LINE_PREFIX = re.compile(r"^(?:\s*\d+\t|\d+:|[^\s:]+:\d+[:-])", re.M)
_SA_FILEHDR = re.compile(r"\[File: (\S+) \((\d+) lines total\)\]")
_SA_LINE = re.compile(r"^(\d+):", re.M)

BUDGETS = (32_000, 128_000, 512_000)          # characters (~8k/32k/128k tokens at 4 c/t)
LASTN = (3, 10)
ADMISSION = {
    "none": lambda k, n: True,
    "no_test": lambda k, n: k != "bash_test",
    "no_large": lambda k, n: n <= 8_000,
    "no_test_or_large": lambda k, n: k != "bash_test" and n <= 8_000,
    "no_exec": lambda k, n: k not in ("bash_test", "bash_python"),
}


def toks(text: str) -> set:
    return {t for t in IDENT.findall(text or "") if t not in STOP and (not t.isupper() or len(t) > 6)}


def norm_obs(text: str) -> str:
    return "\n".join(l.rstrip() for l in LINE_PREFIX.sub("", text or "").split("\n"))


def norm_anchor(text: str) -> str:
    lines = [l.rstrip() for l in (text or "").split("\n")]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return "\n".join(lines)


def obs_kind(st: dict, bash: dict | None) -> str:
    k = st["kind"]
    if k == "bash":
        cats = bash["cats"] if bash else set()
        if "test_run" in cats:
            return "bash_test"
        if "python_exec" in cats:
            return "bash_python"
        if cats & {"git_history", "git_read"}:
            return "bash_git"
        if "read_only_inspect" in cats:
            return "bash_inspect"
        return "bash_other"
    if k == "edit":
        return "edit_result"
    return k


def _is_test_path(p: str | None) -> bool:
    if not p:
        return False
    b = posixpath.basename(p).lower()
    return ("test" in b or b.startswith(("reproduce", "debug", "repro", "verify", "check_", "demo"))
            or "/tests/" in p)


# --------------------------------------------------------------------- cache sim

def simulate(refs: list, sizes: list, kinds: list, policy: str, budget: int, admit=None) -> tuple:
    """Trace-driven simulation. refs[t] = set of observation ids referenced by action t
    (ids < t). Observation t (size sizes[t]) is produced by action t. Returns
    (references, misses, steps_with_miss, mean_retained_chars)."""
    n = len(sizes)
    total_refs = misses = miss_steps = 0
    retained_sum = 0
    if policy == "belady":
        future = [[] for _ in range(n)]
        for t in range(n):
            for o in refs[t]:
                future[o].append(t)
        ptr = [0] * n
    cache = OrderedDict()  # id -> size, order = recency (lru) or insertion (fifo)
    used = 0
    for t in range(n):
        r = refs[t]
        if r:
            m = 0
            for o in r:
                total_refs += 1
                if o in cache:
                    if policy == "lru" or policy.startswith("lru"):
                        cache.move_to_end(o)
                else:
                    m += 1
            misses += m
            miss_steps += m > 0
        # admit observation t
        sz = sizes[t]
        if admit is not None and not admit(kinds[t], sz):
            retained_sum += used
            continue
        if policy == "lastn":
            cache[t] = sz
            used += sz
            while len(cache) > budget:
                _, s = cache.popitem(last=False)
                used -= s
        else:
            cache[t] = sz
            used += sz
            if policy == "belady":
                for o in list(cache):
                    f = future[o]
                    while ptr[o] < len(f) and f[ptr[o]] <= t:
                        ptr[o] += 1
                while used > budget and cache:
                    victim = max(cache, key=lambda o: ((future[o][ptr[o]] if ptr[o] < len(future[o]) else 10**9), cache[o]))
                    used -= cache.pop(victim)
            else:
                while used > budget and cache:
                    _, s = cache.popitem(last=False)
                    used -= s
        retained_sum += used
    return total_refs, misses, miss_steps, retained_sum / max(n, 1)


# --------------------------------------------------------------------- main pass

def process(traj: dict) -> dict:
    steps = traj["steps"]
    corpus = traj["corpus"]
    root = traj.get("root") or "/"
    meta = {k: traj[k] for k in ("corpus", "traj_id", "instance_id", "repo", "model", "resolved", "exit_status")}
    patch_set = {posixpath.normpath(posixpath.join(root, p)) for p in traj.get("patch_files", [])}

    prompt_toks = toks(traj.get("prompt_text", ""))
    agent_first: set = set()
    holder: dict = {}
    refs: list = []
    sizes: list = []
    kinds: list = []

    # coherence state
    version: dict = {}        # path -> int
    gver = 0                  # global invalidations
    obs_store: list = []      # (step, norm_text, path or None, ver_snapshot_of_path, gver)
    self_text: list = []      # (step, norm_text, path) agent-authored file content
    writes_by: dict = {}      # path -> list of (step, via)
    windows: dict = {}        # sweagent: path -> list of (step, lo, hi, ver, total)
    total_lines: dict = {}    # sweagent: path -> last known total
    shifts: dict = {}         # sweagent: path -> list of (step, start, delta)
    seen_names: set = set()
    seen_lines: set = set()   # stripped non-blank lines from every prior observation and agent-authored text
    last_edit_failed = False

    coh, slices, sbx = [], [], []
    cwd = root
    sbx_cats: dict = {}
    outside_writes = 0
    in_chars, out_chars = [], []

    def ver(p):
        return (version.get(p, 0), gver)

    def record_write(p, step, via):
        if not p:
            return
        version[p] = version.get(p, 0) + 1
        writes_by.setdefault(p, []).append((step, via))

    for st in steps:
        t = st["i"]
        in_chars.append(st["in_chars"])
        out_chars.append(st["out_chars"])
        args_text = " ".join(x for x in (st.get("cmd"), st.get("path"), st.get("anchor"), st.get("new")) if x)
        used = toks(args_text) | toks(st.get("text", ""))
        r = set()
        for tk in used:
            h = holder.get(tk)
            if h is not None:
                r.add(h)
            elif tk not in prompt_toks:
                agent_first.add(tk)
        refs.append(r)

        bash = None
        if st["kind"] == "bash":
            bash = bash_analyze(st.get("cmd") or "", cwd)
            cwd = bash["cwd"] if bash["cwd"].startswith(root) else cwd
            for c in bash["cats"]:
                if c not in sbx_cats:
                    sbx_cats[c] = [t, 0]
                sbx_cats[c][1] += 1
            for w in bash["writes"] | bash["deletes"]:
                if not (w.startswith(root) or w.startswith("/tmp")):
                    outside_writes += 1

        path = st.get("path")
        if path:
            path = posixpath.normpath(path)
            seen_names.add(posixpath.basename(path))

        # ---------------- coherence: classify the edit's addressing BEFORE applying it
        if corpus == "openhands" and st["kind"] == "edit" and st.get("anchor"):
            a = norm_anchor(st["anchor"])
            src = None
            cls = "unwitnessed"
            for (j, txt, p, vsnap, gs) in reversed(obs_store):
                if a and a in txt:
                    src = (j, p, vsnap, gs)
                    break
            authored = any(a and a in txt for (_, txt, _) in self_text)
            if src is not None:
                j, p, vsnap, gs = src
                later = [v for (s2, v) in writes_by.get(path, []) if s2 > j]
                cls = "fresh" if (not later and gs == gver) else "stale"
            elif authored:
                cls = "self_authored"
            cov = None
            if cls == "unwitnessed":
                al = [l.strip() for l in a.split("\n") if l.strip()]
                cov = sum(1 for l in al if l in seen_lines) / len(al) if al else 0.0
                cls = "reconstructed" if cov >= 0.9 else "unseen"
            stale_via = None
            if cls == "stale":
                vias = [v for (s2, v) in writes_by.get(path, []) if s2 > src[0]]
                stale_via = "bash" if "bash" in vias else ("editor" if vias else "global")
            n_writes_between = len([1 for (s2, v) in writes_by.get(path, []) if s2 > src[0]]) if src else None
            coh.append({**meta, "i": t, "mode": "anchor", "cls": cls, "stale_via": stale_via,
                        "src_age": (t - src[0]) if src else None, "err": st["err"],
                        "fail": st["err"] in ("nomatch", "multi"),
                        "anchor_lines": a.count("\n") + 1 if a else 0,
                        "anchor_agree": (src[0] in r) if src else None,
                        "n_writes_between": n_writes_between, "src_is_self_echo": bool(src) and src[1] == path,
                        "coverage": cov, "retry": last_edit_failed,
                        "src_kind": kinds[src[0]] if src else None,
                        "path_is_test": _is_test_path(path), "in_patch": path in patch_set})

        if corpus == "sweagent" and st["kind"] == "edit" and st.get("rng") and path:
            lo, hi = st["rng"]
            v_now = version.get(path, 0)
            wins = windows.get(path, [])
            cover = None
            partial = False
            for (j, wlo, whi, wv, tot) in reversed(wins):
                if wlo <= lo and hi <= whi:
                    cover = (j, wv)
                    break
                if wlo <= lo <= whi:
                    partial = True
            if cover is None:
                cls = "partial" if partial else "blind"
            elif cover[1] == v_now:
                cls = "fresh"
            else:
                shifted = any(s2 > cover[0] and start <= hi and d != 0 for (s2, start, d) in shifts.get(path, []))
                cls = "stale_shifted" if shifted else "stale_unshifted"
            text = st.get("text", "")
            mentioned = {n for n in seen_names if n and n in text}
            target_mismatch = bool(mentioned) and posixpath.basename(path) not in text
            coh.append({**meta, "i": t, "mode": "position", "cls": cls, "stale_via": None,
                        "src_age": (t - cover[0]) if cover else None, "err": st["err"],
                        "fail": st["err"] == "lint", "anchor_lines": hi - lo + 1,
                        "anchor_agree": None, "target_mismatch": target_mismatch, "retry": last_edit_failed,
                        "src_kind": kinds[cover[0]] if cover else None,
                        "path_is_test": _is_test_path(path), "in_patch": path in patch_set})

        # ---------------- evidence slice for mutating actions (paper 4)
        mut_paths = []
        if st["kind"] in ("edit", "create", "insert") and st["err"] is None and path:
            mut_paths = [path]
        elif bash is not None and (bash["writes"] or bash["deletes"]):
            mut_paths = sorted(bash["writes"] | bash["deletes"])
        if mut_paths:
            closure = set(r)
            frontier = list(r)
            while frontier:
                o = frontier.pop()
                for o2 in refs[o]:
                    if o2 not in closure:
                        closure.add(o2)
                        frontier.append(o2)
            prefix = sum(sizes)
            slices.append({**meta, "i": t, "akind": st["kind"], "n_paths": len(mut_paths),
                           "path_is_test": all(_is_test_path(p) for p in mut_paths),
                           "in_patch": any(p in patch_set for p in mut_paths),
                           "n_direct": len(r), "chars_direct": sum(sizes[o] for o in r),
                           "n_closure": len(closure), "chars_closure": sum(sizes[o] for o in closure),
                           "n_prefix": len(sizes), "chars_prefix": prefix,
                           "age_min": (t - max(r)) if r else None, "age_max": (t - min(r)) if r else None,
                           "unwitnessed": len(r) == 0})

        # ---------------- apply the action's effects on file versions
        if corpus == "openhands":
            if st["kind"] in ("edit", "create", "insert", "undo") and st["err"] is None and path:
                record_write(path, t, "editor")
                if st["kind"] in ("create",) and st.get("new"):
                    self_text.append((t, norm_anchor(st["new"]), path))
                if st["kind"] in ("edit", "insert") and st.get("new"):
                    self_text.append((t, norm_anchor(st["new"]), path))
        else:
            if st["kind"] == "edit" and st["err"] is None and path:
                record_write(path, t, "editor")
                hdr = _SA_FILEHDR.search(st["obs"][:400])
                if hdr and st.get("rng"):
                    newtot = int(hdr.group(2))
                    old = total_lines.get(path)
                    if old is not None:
                        shifts.setdefault(path, []).append((t, st["rng"][0], newtot - old))
                    total_lines[path] = newtot
            if st["kind"] == "create" and path:
                record_write(path, t, "editor")
        if bash is not None:
            for w in bash["writes"] | bash["deletes"]:
                record_write(w, t, "bash")
            if bash["global_inv"]:
                gver += 1

        if st["kind"] == "edit":
            last_edit_failed = st["err"] is not None
        if corpus == "openhands":
            for txt in (st.get("new"),):
                if txt and st["err"] is None:
                    seen_lines.update(l.strip() for l in txt.split("\n") if l.strip())

        # ---------------- register the observation
        obs = st.get("obs") or ""
        k = obs_kind(st, bash)
        sizes.append(len(obs))
        kinds.append(k)
        ot = toks(obs)
        for tk in ot:
            if tk in prompt_toks or tk in agent_first:
                continue
            holder[tk] = t
        if corpus == "openhands":
            opath = path if st["kind"] in ("view", "edit", "create", "insert") else None
            if bash is not None and len(bash["reads"]) == 1:
                opath = next(iter(bash["reads"]))
            if st["err"] is None and obs:
                no = norm_obs(obs)
                obs_store.append((t, no, opath, ver(opath) if opath else None, gver))
                seen_lines.update(l.strip() for l in no.split("\n") if l.strip())
        else:
            hdr = _SA_FILEHDR.search(obs[:400])
            if hdr and st["err"] is None:
                p = posixpath.normpath(hdr.group(1))
                nums = [int(x) for x in _SA_LINE.findall(obs)]
                total_lines[p] = int(hdr.group(2))
                if nums:
                    windows.setdefault(p, []).append((t, min(nums), max(nums), version.get(p, 0), int(hdr.group(2))))

    # ---------------- reuse stats and simulations (paper 2)
    n = len(sizes)
    nrefs = [0] * n
    first_dist = [None] * n
    last_ref = [None] * n
    for t in range(n):
        for o in refs[t]:
            nrefs[o] += 1
            if first_dist[o] is None:
                first_dist[o] = t - o
            last_ref[o] = t
    obsrec = [{"corpus": corpus, "traj_id": traj["traj_id"], "instance_id": traj["instance_id"],
               "resolved": traj["resolved"], "o": o, "kind": kinds[o], "chars": sizes[o],
               "nrefs": nrefs[o], "first_dist": first_dist[o],
               "span": (last_ref[o] - o) if last_ref[o] is not None else None} for o in range(n)]
    sims = {}
    if n:
        for B in BUDGETS:
            for pol in ("fifo", "lru", "belady"):
                sims[f"{pol}@{B}"] = simulate(refs, sizes, kinds, pol, B)
            for name, fn in ADMISSION.items():
                if name == "none":
                    continue
                sims[f"lru+{name}@{B}"] = simulate(refs, sizes, kinds, "lru", B, admit=fn)
        for N in LASTN:
            sims[f"lastn@{N}"] = simulate(refs, sizes, kinds, "lastn", N)

    submitted = ("submit" in (traj["exit_status"] or "")) and traj["exit_status"] != "submitted_no_patch"
    trow = {**meta, "n_steps": n, "prompt_chars": traj.get("prompt_chars", 0),
            "submitted": submitted, "in_chars": in_chars, "out_chars": out_chars,
            "obs_chars": sizes, "n_edits": sum(1 for s in steps if s["kind"] == "edit"),
            "n_patch_files": len(patch_set), "outside_writes": outside_writes,
            "sbx_first": {c: v[0] for c, v in sbx_cats.items()},
            "sbx_count": {c: v[1] for c, v in sbx_cats.items()},
            "total_refs": sum(nrefs)}
    for key, (tr, m, ms, ret) in sims.items():
        trow[f"sim_refs"] = tr
        trow[f"miss:{key}"] = m
        trow[f"missstep:{key}"] = ms
        trow[f"ret:{key}"] = ret
    return {"traj": trow, "coh": coh, "obs": obsrec, "slice": slices}


def _ver_at(writes_by, path, step):
    return sum(1 for (s, _) in writes_by.get(path, []) if s < step)


def _g_at(gs):
    return gs
