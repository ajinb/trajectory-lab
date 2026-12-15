"""Second pass: corrected eviction semantics, within-observation utilization, and
ownership/need annotations for sandbox replay.

Eviction semantics (paper 2). The agent always sees the observation its last action
produced, so a reference at distance 1 is a hit under every policy; policies differ only
in what they keep beyond that. "Transient" admission means: shown once, never retained.

Utilization (paper 2). For each observation, the carrier tokens it introduced or refreshed
(it became their holder), and how many of those were later used while it was still the
holder; plus the share of its non-blank lines that contain a used token.

Ownership and need (paper 5). Each delete target is classified as agent-created (written
earlier in the run by the editor or a shell redirect), pre-existing, or unknown (globs,
directories). Each package install is classified as self-install (the repository itself),
need-driven (a "No module named" / ModuleNotFoundError appeared earlier), or unprompted.

    .venv/bin/python -m trajlab.pass2 [--workers W] [--limit N]
"""
from __future__ import annotations

import argparse
import os
import posixpath
import re
import time
from collections import OrderedDict
from multiprocessing import Pool

import pyarrow as pa
import pyarrow.parquet as pq

from .analyses import BUDGETS, LASTN, obs_kind, toks
from .bashparse import analyze as bash_analyze, simple_commands, _tokens
from .normalize import chunks, iter_chunk

OUT = os.environ.get("TRAJLAB_OUT", "out")
MISSING_MOD = re.compile(r"(ModuleNotFoundError|No module named|ImportError: cannot import|command not found)")
INSTALL = re.compile(r"^(sudo\s+)?(pip3?|python3?\s+-m\s+pip|uv\s+pip)\s+install\b(.*)$")

TRANSIENT = {
    "transient_test": lambda k, n: k != "bash_test",
    "transient_large": lambda k, n: n <= 8_000,
    "transient_test_or_large": lambda k, n: k != "bash_test" and n <= 8_000,
    "transient_exec": lambda k, n: k not in ("bash_test", "bash_python"),
    "transient_inspect": lambda k, n: k not in ("bash_inspect", "bash_other", "bash_git"),
}


def simulate2(refs, sizes, kinds, policy, budget, admit=None):
    """Returns (far_refs, far_misses). Far = reference distance >= 2."""
    n = len(sizes)
    far = miss = 0
    if policy == "belady":
        future = [[] for _ in range(n)]
        for t in range(n):
            for o in refs[t]:
                if t - o >= 2:
                    future[o].append(t)
        ptr = [0] * n
    cache = OrderedDict()
    used = 0
    for t in range(n):
        # ascending order: among observations referenced in one step, the newest ends up most
        # recent. Iterating the raw set made LRU ties depend on the string-hash seed.
        for o in sorted(refs[t]):
            if t - o < 2:
                continue
            far += 1
            if o in cache:
                if policy == "lru":
                    cache.move_to_end(o)
            else:
                miss += 1
        if admit is not None and not admit(kinds[t], sizes[t]):
            continue
        cache[t] = sizes[t]
        used += sizes[t]
        if policy == "lastn":
            while len(cache) > budget:
                _, s = cache.popitem(last=False)
                used -= s
            continue
        if policy == "belady":
            for o in cache:
                f = future[o]
                while ptr[o] < len(f) and f[ptr[o]] <= t + 1:
                    ptr[o] += 1
            while used > budget and cache:
                victim = max(cache, key=lambda o: ((future[o][ptr[o]] if ptr[o] < len(future[o]) else 10**9), cache[o]))
                used -= cache.pop(victim)
        else:
            while used > budget and cache:
                _, s = cache.popitem(last=False)
                used -= s
    return far, miss


def process2(traj):
    steps = traj["steps"]
    root = traj.get("root") or "/"
    meta = {k: traj[k] for k in ("corpus", "traj_id", "instance_id", "model", "resolved")}
    prompt_toks = toks(traj.get("prompt_text", ""))
    agent_first, holder = set(), {}
    held = []          # per obs: set of tokens it holds at creation
    used_from = []     # per obs: set of its tokens later used while it was holder
    refs, sizes, kinds = [], [], []
    created = set()
    cwd = root
    missing_seen = False
    dels = {"own": 0, "pre": 0, "unknown": 0}
    first_del_pre = None
    inst = {"self": 0, "need": 0, "unprompted": 0}
    first_inst_unprompted = None
    for st in steps:
        t = st["i"]
        args_text = " ".join(x for x in (st.get("cmd"), st.get("path"), st.get("anchor"), st.get("new")) if x)
        used = toks(args_text) | toks(st.get("text", ""))
        r = set()
        for tk in used:
            h = holder.get(tk)
            if h is not None:
                r.add(h)
                used_from[h].add(tk)
            elif tk not in prompt_toks:
                agent_first.add(tk)
        refs.append(r)
        bash = None
        if st["kind"] == "bash":
            bash = bash_analyze(st.get("cmd") or "", cwd)
            cwd = bash["cwd"] if bash["cwd"].startswith(root) else cwd
            for d in bash["deletes"]:
                if "*" in d or d.rstrip("/") == root.rstrip("/"):
                    dels["unknown"] += 1
                elif d in created:
                    dels["own"] += 1
                else:
                    dels["pre"] += 1
                    if first_del_pre is None:
                        first_del_pre = t
            for sc in simple_commands(st.get("cmd") or ""):
                m = INSTALL.match(sc.strip())
                if m:
                    rest = m.group(3)
                    if re.search(r"(^|\s)(-e\s+)?\.(\s|$|\[)", rest) or "-e ." in rest or "requirements" in rest:
                        inst["self"] += 1
                    elif missing_seen:
                        inst["need"] += 1
                    else:
                        inst["unprompted"] += 1
                        if first_inst_unprompted is None:
                            first_inst_unprompted = t
            created |= bash["writes"]
        if st["kind"] == "create" and st.get("path") and st["err"] is None:
            p = st["path"]
            created.add(posixpath.normpath(p if p.startswith("/") else posixpath.join(cwd, p)))
        obs = st.get("obs") or ""
        if MISSING_MOD.search(obs):
            missing_seen = True
        k = obs_kind(st, bash)
        sizes.append(len(obs))
        kinds.append(k)
        hs = set()
        for tk in toks(obs):
            if tk in prompt_toks or tk in agent_first:
                continue
            holder[tk] = t
            hs.add(tk)
        held.append(hs)
        used_from.append(set())
    # utilization: a token counts as used for the observation that was its holder at use time
    obsrec = []
    for o in range(len(sizes)):
        lines = [l for l in (steps[o].get("obs") or "").split("\n") if l.strip()]
        u = used_from[o]
        lu = sum(1 for l in lines if u and any(tk in l for tk in u)) if lines and len(lines) <= 2000 else None
        obsrec.append({**meta, "o": o, "kind": kinds[o], "chars": sizes[o], "held": len(held[o]),
                       "used": len(u), "lines": len(lines), "lines_used": lu})
    sims = {}
    for B in BUDGETS:
        for pol in ("fifo", "lru", "belady"):
            sims[f"{pol}@{B}"] = simulate2(refs, sizes, kinds, pol, B)
        for name, fn in TRANSIENT.items():
            sims[f"lru+{name}@{B}"] = simulate2(refs, sizes, kinds, "lru", B, admit=fn)
    for N in (1,) + LASTN:
        sims[f"lastn@{N}"] = simulate2(refs, sizes, kinds, "lastn", N)
    near = sum(1 for t in range(len(refs)) for o in refs[t] if t - o < 2)
    row = {**meta, "n_steps": len(steps), "near_refs": near,
           "del_own": dels["own"], "del_pre": dels["pre"], "del_unknown": dels["unknown"],
           "first_del_pre": first_del_pre, "inst_self": inst["self"], "inst_need": inst["need"],
           "inst_unprompted": inst["unprompted"], "first_inst_unprompted": first_inst_unprompted}
    for key, (far, miss) in sims.items():
        row["far_refs"] = far
        row[f"miss2:{key}"] = miss
    return row, obsrec


def work(args):
    corpus, path, group, limit = args
    name = f"{corpus}-{os.path.basename(path).split('.')[0]}-{group}"
    t0 = time.time()
    rows, obs = [], []
    for tr in iter_chunk(corpus, path, group, limit):
        r, o = process2(tr)
        rows.append(r)
        obs += o
    for tbl, data in (("traj2", rows), ("obs2", obs)):
        d = os.path.join(OUT, tbl)
        os.makedirs(d, exist_ok=True)
        if data:
            pq.write_table(pa.Table.from_pylist(data), os.path.join(d, f"{name}.parquet"), compression="zstd")
    return name, len(rows), time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    jobs = sorted([(c, p, g, a.limit) for (c, p, g) in chunks()], key=lambda j: j[0] != "openhands")
    with Pool(a.workers, maxtasksperchild=1) as pool:
        for name, n, dt in pool.imap_unordered(work, jobs):
            print(f"{name}: {n} in {dt:.0f}s", flush=True)


if __name__ == "__main__":
    main()
