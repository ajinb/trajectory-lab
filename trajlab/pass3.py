"""Third pass: diagnostics added in revision v1.1 of papers 1, 2, 4 and 5.

Tables (one parquet per chunk under $TRAJLAB_OUT/<table>/):

  sa3   (paper 1) every SWE-agent line-numbered edit, classified with exactly the rules of
        analyses.process, plus: the linter codes of a rejected edit; a *misalignment
        signature* (the replacement text repeats a line that sits just outside the edited
        range in the original file, so applying it would duplicate that line); and, for
        stale classes, what happened between the covering window and the edit.
  ev3   (paper 2) per run: per-step LRU eviction against batched compaction (evict to a
        low-water mark only when the budget overflows). For each, misses on far references,
        the number of eviction events, and the characters that must be re-read uncached
        because they sit after the earliest evicted observation (prefix-cache breakage).
  sl3   (paper 4) per run: deduplicated union of the direct and closure slices of every
        patch-landing mutation, and of every mutation.
  uw3   (paper 4) per unwitnessed mutation: whether its tokens include identifiers from
        the task text (issue), only agent-first identifiers, or no identifiers at all.
  del3  (paper 5) per run: deletes split by ownership and by whether any write to a file
        of the final patch follows them (mid-run) or not (cleanup).

    .venv/bin/python -m trajlab.pass3 [--workers W] [--limit N]
"""
from __future__ import annotations

import argparse
import os
import posixpath
import re
import time
from collections import Counter, OrderedDict
from multiprocessing import Pool

import pyarrow as pa
import pyarrow.parquet as pq

from .analyses import _SA_FILEHDR, _SA_LINE, _is_test_path, toks
from .bashparse import analyze as bash_analyze
from .normalize import chunks, iter_chunk

OUT = os.environ.get("TRAJLAB_OUT", "out")
EV_BUDGETS = (32_000, 128_000)
EV_LOWS = (None, 0.75, 0.5)   # None = per-step LRU (evict just enough every step)

_ORIG = re.compile(r"This is the original code before your edit\n-+\n\[File: [^\]]*\]\n(.*?)\n-{5,}", re.S)
_NUMLINE = re.compile(r"^(\d+):(.*)$", re.M)
_LINT = re.compile(r"^- ([EFWC]\d{3})\b(.*)$", re.M)


# ------------------------------------------------------------------ paper 2

def sim_evict(refs, sizes, budget, low):
    """LRU over far references (distance >= 2; distance 1 is always visible).
    low=None evicts just enough on every overflow; low=f evicts down to f*budget.
    Returns (far, miss, events, reprefill_chars, context_chars)."""
    far = miss = events = 0
    reprefill = ctx = 0
    cache = OrderedDict()
    used = 0
    for t in range(len(sizes)):
        for o in sorted(refs[t]):   # fixed order: LRU ties within a step are deterministic
            if t - o < 2:
                continue
            far += 1
            if o in cache:
                cache.move_to_end(o)
            else:
                miss += 1
        cache[t] = sizes[t]
        used += sizes[t]
        if used > budget:
            target = budget if low is None else low * budget
            ev = []
            while used > target and cache:
                o, s = cache.popitem(last=False)
                used -= s
                ev.append(o)
            events += 1
            m = min(ev)
            reprefill += sum(s for o, s in cache.items() if o > m)
        ctx += used
    return far, miss, events, reprefill, ctx


# ------------------------------------------------------------------ helpers

def _orig_lines(obs):
    m = _ORIG.search(obs or "")
    if not m:
        return None
    return {int(n): txt for n, txt in _NUMLINE.findall(m.group(1))}


def _misaligned(new, orig, lo, hi, reach=15, minlen=12):
    """True if the replacement repeats a substantive line that sits within `reach` lines
    outside [lo, hi] and not inside it: applying the edit would duplicate that line,
    the signature of a range that is off by a few lines."""
    if not orig or new is None:
        return None
    inside = {orig[k].strip() for k in range(lo, hi + 1) if k in orig}
    outside = {orig[k].strip() for k in list(range(lo - reach, lo)) + list(range(hi + 1, hi + 1 + reach)) if k in orig}
    for l in new.split("\n"):
        s = l.strip()
        if len(s) >= minlen and s in outside and s not in inside:
            return True
    return False


# ------------------------------------------------------------------ main pass

def process3(traj, boiler):
    steps = traj["steps"]
    corpus = traj["corpus"]
    root = traj.get("root") or "/"
    meta = {k: traj[k] for k in ("corpus", "traj_id", "instance_id", "model", "resolved")}
    patch_set = {posixpath.normpath(posixpath.join(root, p)) for p in traj.get("patch_files", [])}
    prompt_toks = toks(traj.get("prompt_text", ""))
    issue_toks = prompt_toks - boiler.get(corpus, set())

    agent_first, holder = set(), {}
    refs, sizes = [], []
    cwd = root

    # paper 1 (SWE-agent) state, mirrors analyses.process
    version, windows, total_lines, shifts = {}, {}, {}, {}
    wlog = {}                      # path -> list of (step, via, lo, hi, delta or None)
    seen_names = set()
    last_edit_failed = False
    sa_rows = []

    # paper 4
    uni_patch_d, uni_patch_c, uni_all_d = set(), set(), set()
    n_patch_mut = 0
    uw_rows = []

    # paper 5
    created = set()
    del_events = []                # (step, ownership)
    patch_writes = []

    def record_write(p, step, via, lo=None, hi=None, delta=None):
        version[p] = version.get(p, 0) + 1
        wlog.setdefault(p, []).append((step, via, lo, hi, delta))

    for st in steps:
        t = st["i"]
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
            for d in bash["deletes"]:
                if "*" in d or d.rstrip("/") == root.rstrip("/"):
                    del_events.append((t, "unknown"))
                elif d in created:
                    del_events.append((t, "own"))
                else:
                    del_events.append((t, "pre"))
            created |= bash["writes"]
            if any(w in patch_set for w in bash["writes"]):
                patch_writes.append(t)

        path = st.get("path")
        if path:
            path = posixpath.normpath(path)
            seen_names.add(posixpath.basename(path))

        # ---------------- paper 1: SWE-agent edit classification + diagnostics
        if corpus == "sweagent" and st["kind"] == "edit" and st.get("rng") and path:
            lo, hi = st["rng"]
            v_now = version.get(path, 0)
            wins = windows.get(path, [])
            cover, partial = None, False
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
            row = {**meta, "i": t, "cls": cls, "fail": st["err"] == "lint", "retry": last_edit_failed,
                   "in_patch": path in patch_set, "path_is_test": _is_test_path(path),
                   "target_mismatch": bool(mentioned) and posixpath.basename(path) not in text,
                   "range_lines": hi - lo + 1, "range_start": lo,
                   "new_lines": (st.get("new") or "").count("\n") + 1,
                   "prev_kind": steps[t - 1]["kind"] if t else None}
            if st["err"] == "lint":
                codes = Counter(c for c, _ in _LINT.findall(st["obs"]))
                row["lint_codes"] = ",".join(sorted(codes))
                row["lint_e999_indent"] = bool(re.search(r"E999 Indentation|unexpected indent|unindent", st["obs"]))
                row["lint_syntax"] = "E999" in codes or "E111" in codes or "E112" in codes or "E113" in codes
                row["lint_undefined"] = "F821" in codes
                row["misaligned"] = _misaligned(st.get("new"), _orig_lines(st["obs"]), lo, hi)
            if cover is not None and cls.startswith("stale"):
                j = cover[0]
                between = [w for w in wlog.get(path, []) if w[0] > j]
                ed = [w for w in between if w[1] == "editor" and w[2] is not None]
                row["n_editor_between"] = len(ed)
                row["n_bash_between"] = sum(1 for w in between if w[1] == "bash")
                row["n_create_between"] = sum(1 for w in between if w[1] == "create")
                row["overlap_between"] = any(w[2] <= hi and lo <= w[3] for w in ed)
                row["editor_below"] = any(w[2] > hi for w in ed)
                row["editor_above_noshift"] = any(w[2] <= hi and w[4] == 0 for w in ed)
                row["editor_shift_unknown"] = any(w[4] is None for w in ed)
                row["n_noncover_windows"] = sum(1 for (j2, wlo, whi, wv, tot) in wins if j2 > j)
                row["src_age"] = t - j
            sa_rows.append(row)

        # ---------------- paper 4: slices of mutating actions
        mut_paths = []
        if st["kind"] in ("edit", "create", "insert") and st["err"] is None and path:
            mut_paths = [path]
        elif bash is not None and (bash["writes"] or bash["deletes"]):
            mut_paths = sorted(bash["writes"] | bash["deletes"])
        if mut_paths:
            in_patch = any(p in patch_set for p in mut_paths)
            uni_all_d |= r
            if in_patch:
                n_patch_mut += 1
                uni_patch_d |= r
                closure, frontier = set(r), list(r)
                while frontier:
                    o = frontier.pop()
                    for o2 in refs[o]:
                        if o2 not in closure:
                            closure.add(o2)
                            frontier.append(o2)
                uni_patch_c |= closure
            if not r:
                u = used
                a = toks(args_text)   # the action's own arguments, without its reasoning
                # content only: what was written or quoted, without the file path
                b = toks(" ".join(x for x in (st.get("anchor"), st.get("new")) if x))
                uw_rows.append({**meta, "i": t, "akind": st["kind"], "in_patch": in_patch,
                                "path_is_test": all(_is_test_path(p) for p in mut_paths),
                                "n_used": len(u), "n_issue": len(u & issue_toks),
                                "n_boiler": len(u & prompt_toks) - len(u & issue_toks),
                                "n_agent_first": len(u - prompt_toks),
                                "a_used": len(a), "a_issue": len(a & issue_toks),
                                "a_agent_first": len(a - prompt_toks),
                                "b_used": len(b), "b_issue": len(b & issue_toks),
                                "b_agent_first": len(b - prompt_toks)})

        # ---------------- apply effects (mirrors analyses.process for SWE-agent)
        if corpus == "sweagent":
            if st["kind"] == "edit" and st["err"] is None and path:
                delta = None
                hdr = _SA_FILEHDR.search(st["obs"][:400])
                if hdr and st.get("rng"):
                    newtot = int(hdr.group(2))
                    old = total_lines.get(path)
                    if old is not None:
                        delta = newtot - old
                        shifts.setdefault(path, []).append((t, st["rng"][0], delta))
                    total_lines[path] = newtot
                rlo, rhi = st["rng"] if st.get("rng") else (None, None)
                record_write(path, t, "editor", rlo, rhi, delta)
            if st["kind"] == "create" and path:
                record_write(path, t, "create")
        if bash is not None:
            for w in bash["writes"] | bash["deletes"]:
                record_write(w, t, "bash")
        if st["kind"] in ("edit", "create", "insert") and st["err"] is None and path and path in patch_set:
            patch_writes.append(t)
        if st["kind"] == "create" and st.get("path") and st["err"] is None:
            p = st["path"]
            created.add(posixpath.normpath(p if p.startswith("/") else posixpath.join(cwd, p)))
        if st["kind"] == "edit":
            last_edit_failed = st["err"] is not None

        # ---------------- register the observation
        obs = st.get("obs") or ""
        sizes.append(len(obs))
        for tk in toks(obs):
            if tk in prompt_toks or tk in agent_first:
                continue
            holder[tk] = t
        if corpus == "sweagent":
            hdr = _SA_FILEHDR.search(obs[:400])
            if hdr and st["err"] is None:
                p = posixpath.normpath(hdr.group(1))
                nums = [int(x) for x in _SA_LINE.findall(obs)]
                total_lines[p] = int(hdr.group(2))
                if nums:
                    windows.setdefault(p, []).append((t, min(nums), max(nums), version.get(p, 0), int(hdr.group(2))))

    # paper 2
    ev = {**meta, "n_steps": len(steps)}
    for B in EV_BUDGETS:
        for low in EV_LOWS:
            far, miss, events, rep, ctx = sim_evict(refs, sizes, B, low)
            k = f"{'step' if low is None else int(low * 100)}@{B}"
            ev["far"] = far
            ev[f"miss:{k}"] = miss
            ev[f"events:{k}"] = events
            ev[f"reprefill:{k}"] = rep
            ev[f"ctx:{k}"] = ctx

    # paper 4
    sl = {**meta, "n_patch_mut": n_patch_mut,
          "union_patch_direct": sum(sizes[o] for o in uni_patch_d),
          "union_patch_closure": sum(sizes[o] for o in uni_patch_c),
          "union_all_direct": sum(sizes[o] for o in uni_all_d),
          "obs_total": sum(sizes)}

    # paper 5
    last_pw = max(patch_writes) if patch_writes else None
    dl = {**meta, "n_steps": len(steps), "last_patch_write": last_pw}
    for own in ("own", "pre", "unknown"):
        mid = [t for (t, o) in del_events if o == own and (last_pw is None or t <= last_pw)]
        cln = [t for (t, o) in del_events if o == own and last_pw is not None and t > last_pw]
        dl[f"del_{own}_mid"] = len(mid)
        dl[f"del_{own}_cleanup"] = len(cln)
    return sa_rows, ev, sl, uw_rows, dl


def boilerplate(n=300, share=0.5):
    """Prompt identifiers shared by at least `share` of the first n runs of each corpus:
    system-prompt and template text, as opposed to the task's own issue text."""
    out = {}
    seen = set()
    for (c, p, g) in chunks():
        if c in seen:
            continue
        seen.add(c)
        cnt, k = Counter(), 0
        for tr in iter_chunk(c, p, g, n):
            cnt.update(toks(tr.get("prompt_text", "")))
            k += 1
        out[c] = {tk for tk, v in cnt.items() if v >= share * k}
    return out


def work(args):
    corpus, path, group, limit, boiler = args
    name = f"{corpus}-{os.path.basename(path).split('.')[0]}-{group}"
    t0 = time.time()
    tabs = {"sa3": [], "ev3": [], "sl3": [], "uw3": [], "del3": []}
    n = 0
    for tr in iter_chunk(corpus, path, group, limit):
        sa, ev, sl, uw, dl = process3(tr, boiler)
        tabs["sa3"] += sa
        tabs["ev3"].append(ev)
        tabs["sl3"].append(sl)
        tabs["uw3"] += uw
        tabs["del3"].append(dl)
        n += 1
    for tbl, data in tabs.items():
        if data:
            # rows carry optional diagnostics; give every row every key so no column is dropped
            keys = list(dict.fromkeys(k for row in data for k in row))
            data = [{k: row.get(k) for k in keys} for row in data]
            d = os.path.join(OUT, tbl)
            os.makedirs(d, exist_ok=True)
            pq.write_table(pa.Table.from_pylist(data), os.path.join(d, f"{name}.parquet"), compression="zstd")
    return name, n, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()
    boiler = boilerplate()
    print({k: len(v) for k, v in boiler.items()}, "boilerplate identifiers", flush=True)
    jobs = sorted([(c, p, g, a.limit, boiler) for (c, p, g) in chunks()], key=lambda j: j[0] != "openhands")
    with Pool(a.workers, maxtasksperchild=1) as pool:
        for name, n, dt in pool.imap_unordered(work, jobs):
            print(f"{name}: {n} in {dt:.0f}s", flush=True)


if __name__ == "__main__":
    main()
