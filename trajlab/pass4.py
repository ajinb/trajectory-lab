"""Fourth pass: replay a provenance monitor over every recorded edit.

The monitor sees only what an agent runtime already holds when an edit arrives: the
observations so far, the text the agent wrote, and the log of writes. It never reads the
file system and never sees the outcome. Each edit gets the class of analyses.process plus
the inputs that simpler refresh policies would use, so policies can be compared on the
same edits.

The strongest freshness policy compared is a *maintained view*: every fragment of a file the
agent has read or written is kept and the agent's own accepted edits are applied to it, as in
incremental view maintenance. Writes that cannot be applied (shell commands, undo, branch
switches) mark the fragments dirty. An edit is supported if its anchor occurs in a clean
fragment of the file it addresses.

Tables (one parquet per chunk under $TRAJLAB_OUT/<table>/):

  mon_oh   one row per OpenHands content-anchored edit
  mon_sa   one row per SWE-agent line-numbered edit
  mon_run  one row per run: time spent maintaining and querying the monitor, state size

`judged` marks edits whose precondition or lint check was actually evaluated. Calls rejected
earlier (old text equal to new text, bad path, unreadable file, timeout) are kept but not judged.

Columns that describe what happened *after* an edit (nx_*, cascade, rework, dup_after) are
outcomes. No policy uses them.

    .venv/bin/python -m trajlab.pass4 [--workers W] [--limit N]
"""
from __future__ import annotations

import argparse
import os
import posixpath
import time
from multiprocessing import Pool

import pyarrow as pa
import pyarrow.parquet as pq

from .analyses import _SA_FILEHDR, _SA_LINE, _is_test_path, norm_anchor, norm_obs
from .bashparse import analyze as bash_analyze
from .normalize import chunks, iter_chunk
from .pass3 import _NUMLINE, _misaligned, _orig_lines

OUT = os.environ.get("TRAJLAB_OUT", "out")
now = time.perf_counter_ns
MINLEN = 12


def _rs(text):
    return "\n".join(l.rstrip() for l in (text or "").split("\n"))


def _edge_overlap(frag, old):
    """True if `old` runs over the edge of `frag`: the fragment shows part of what was replaced."""
    f, o = frag.split("\n"), old.split("\n")
    for k in range(min(len(f), len(o)) - 1, 0, -1):
        if (f[-k:] == o[:k] or f[:k] == o[-k:]) and any(len(l.strip()) >= MINLEN for l in (o[:k] if f[-k:] == o[:k] else o[-k:])):
            return True
    return False


def _apply(frags, old, new):
    """Propagate one accepted replacement into every clean fragment of the file."""
    for fr in frags:
        if not fr[1]:
            continue
        if old and old in fr[0]:
            fr[0] = fr[0].replace(old, new, 1)
        elif old and _edge_overlap(fr[0], old):
            fr[1] = False


def _why(a, frags):
    """How an unsupported anchor differs from what the agent was shown of that file. Lines are
    compared without indentation and blank lines are ignored. First match wins."""
    al = [l.strip() for l in a.split("\n") if l.strip()]
    if not al:
        return "blank"
    if not frags:
        return "file never shown"
    fl = [[l.strip() for l in txt.split("\n") if l.strip()] for (txt, _) in frags]
    j = "\n" + "\n".join(al) + "\n"
    if any(j in "\n" + "\n".join(f) + "\n" for f in fl):
        return "spacing only"
    for f in fl:
        it = iter(f)
        if all(l in it for l in al):
            return "skips lines"
    known = set().union(*map(set, fl))
    k = sum(l in known for l in al) / len(al)
    return "lines from several places" if k == 1 else "some lines not shown" if k >= 0.5 else "most lines not shown"


def _meta(traj):
    return {k: traj[k] for k in ("corpus", "traj_id", "instance_id", "repo", "model", "resolved")}


def _follow(rows, steps, reads, root):
    """For each edit row: the next edit attempt on the same file, whether the agent read that
    file in between, and the length and size of the failure run that starts here."""
    by_path = {}
    for r in rows:
        by_path.setdefault(r["_path"], []).append(r)
    for p, rs in by_path.items():
        rd = reads.get(p, [])
        for k, r in enumerate(rs):
            nx = rs[k + 1] if k + 1 < len(rs) else None
            r["nx_exists"] = nx is not None
            if nx is not None:
                r["nx_fail"] = nx["fail"]
                r["nx_gap"] = nx["i"] - r["i"]
                r["nx_read"] = any(r["i"] < s < nx["i"] for s in rd)
            n, ch, j = 0, 0, k
            while j < len(rs) and rs[j]["fail"]:
                n += 1
                ch += rs[j]["_out"]
                j += 1
            r["cascade"], r["cascade_chars"] = n, ch
            r["cascade_recovered"] = bool(n) and j < len(rs)
            if n and j < len(rs):      # everything spent from this failure to the next accepted edit
                a, b = r["i"], rs[j]["i"]
                r["recover_steps"] = b - a
                r["recover_chars"] = sum(len(s["obs"] or "") + s["out_chars"] for s in steps[a:b])
    for r in rows:
        del r["_path"], r["_out"]


# -------------------------------------------------------------------- OpenHands

def monitor_openhands(traj):
    steps, root, meta = traj["steps"], traj.get("root") or "/", _meta(traj)
    cwd, gver = root, 0
    obs_store, self_text, writes_by, seen_lines = [], [], {}, set()
    reads, last_seen, last_view, last_view_chars, last_view_g, last_seen_g = {}, {}, {}, {}, {}, {}
    authored_paths = set()
    frags = {}                       # path -> [[text, clean], ...]
    rows, last_failed = [], False
    maint = query = view_ns = 0
    stored = 0

    for st in steps:
        t = st["i"]
        bash = None
        if st["kind"] == "bash":
            bash = bash_analyze(st.get("cmd") or "", cwd)
            cwd = bash["cwd"] if bash["cwd"].startswith(root) else cwd
        path = posixpath.normpath(st["path"]) if st.get("path") else None

        if st["kind"] == "edit" and st.get("anchor"):
            # ---- the monitor: classification only, timed
            t0 = now()
            a = norm_anchor(st["anchor"])
            src, cls, cov, dup = None, None, None, False
            for (j, txt, gs) in reversed(obs_store):
                if a and a in txt:
                    src = (j, gs)
                    dup = txt.count(a) > 1
                    break
            auth = None
            for (j, txt, p) in reversed(self_text):
                if a and a in txt:
                    auth = (j, p)
                    if not dup:
                        dup = p == path and txt.count(a) > 1
                    break
            if src is not None:
                later = any(s2 > src[0] for (s2, _) in writes_by.get(path, ()))
                cls = "fresh" if (not later and src[1] == gver) else "stale"
            elif auth is not None:
                cls = "self_authored"
            else:
                al = [l.strip() for l in a.split("\n") if l.strip()]
                cov = sum(1 for l in al if l in seen_lines) / len(al) if al else 0.0
                cls = "reconstructed" if cov >= 0.9 else "unseen"
            q = now() - t0
            query += q

            t0 = now()
            fs = frags.get(path, ())
            in_clean = any(ok and a in txt for (txt, ok) in fs) if a else False
            in_dirty = any(not ok and a in txt for (txt, ok) in fs) if a else False
            amb_view = any(ok and txt.count(a) > 1 for (txt, ok) in fs) if in_clean else False
            view_ns += now() - t0

            # ---- inputs of the simpler policies
            ls, lv = last_seen.get(path), last_view.get(path)
            w = writes_by.get(path, ())
            rows.append({**meta, "i": t, "cls": cls, "cov": cov, "ambiguous": dup, "retry": last_failed,
                         "fail": st["err"] in ("nomatch", "multi"), "err": st["err"],
                         "judged": st["err"] in (None, "nomatch", "multi"),
                         "anchor_lines": a.count("\n") + 1 if a else 0, "anchor_chars": len(a),
                         "path_is_test": _is_test_path(path),
                         "known_path": ls is not None or path in authored_paths,
                         "in_view": in_clean, "in_dirty_view": in_dirty,
                         "amb_view": amb_view, "view_frags": len(fs),
                         "why": None if in_clean or in_dirty else _why(a, fs),
                         "seen_age": t - ls if ls is not None else None,
                         "view_age": t - lv if lv is not None else None,
                         "src_age": t - src[0] if src else None,
                         "mod_since_view": (lv is None) or any(s2 > lv for (s2, _) in w) or last_view_g[path] != gver,
                         "side_since_seen": (ls is not None) and (any(s2 > ls and v == "bash" for (s2, v) in w)
                                                                  or last_seen_g[path] != gver),
                         "view_chars": last_view_chars.get(path),
                         "state_chars": stored, "query_ns": q,
                         "_path": path, "_out": st["out_chars"]})

        # ---- effects
        if st["err"] is None and path and st["kind"] in ("edit", "create", "undo"):
            t0 = now()
            if st["kind"] == "create":
                frags[path] = [[_rs(st.get("new")), True]]
            elif st["kind"] == "edit":
                _apply(frags.get(path, ()), _rs(st.get("anchor")), _rs(st.get("new")))
            else:
                for fr in frags.get(path, ()):
                    fr[1] = False
            view_ns += now() - t0
        if st["kind"] in ("edit", "create", "insert", "undo") and st["err"] is None and path:
            writes_by.setdefault(path, []).append((t, "editor"))
            if st["kind"] != "undo" and st.get("new"):
                t0 = now()
                txt = norm_anchor(st["new"])
                self_text.append((t, txt, path))
                stored += len(txt)
                maint += now() - t0
                authored_paths.add(path)
        if bash is not None:
            for p in bash["writes"] | bash["deletes"]:
                writes_by.setdefault(p, []).append((t, "bash"))
                for fr in frags.get(p, ()):
                    fr[1] = False
            if bash["global_inv"]:
                gver += 1
                for fl in frags.values():
                    for fr in fl:
                        fr[1] = False
        if st["kind"] == "edit":
            last_failed = st["err"] is not None
        if st.get("new") and st["err"] is None:
            t0 = now()
            seen_lines.update(l.strip() for l in st["new"].split("\n") if l.strip())
            maint += now() - t0

        obs = st.get("obs") or ""
        opath = path if st["kind"] in ("view", "edit", "create", "insert") else None
        if bash is not None and len(bash["reads"]) == 1:
            opath = next(iter(bash["reads"]))
        if st["err"] is None and obs:
            t0 = now()
            no = norm_obs(obs)
            obs_store.append((t, no, gver))
            seen_lines.update(l.strip() for l in no.split("\n") if l.strip())
            stored += len(no)
            maint += now() - t0
            if opath:
                t0 = now()
                frags.setdefault(opath, []).append([no, True])
                view_ns += now() - t0
                last_seen[opath], last_seen_g[opath] = t, gver
                if st["kind"] == "view" or bash is not None:
                    last_view[opath], last_view_g[opath], last_view_chars[opath] = t, gver, len(obs)
                    reads.setdefault(opath, []).append(t)
    _follow(rows, steps, reads, root)
    run = {**meta, "n_steps": len(steps), "n_edits": len(rows), "maint_ns": maint, "query_ns": query,
           "view_ns": view_ns, "state_chars": stored,
           "view_chars": sum(len(fr[0]) for fl in frags.values() for fr in fl), "state_lines": len(seen_lines)}
    return rows, run


# -------------------------------------------------------------------- SWE-agent

def _window(obs):
    return {int(n): txt for n, txt in _NUMLINE.findall(obs)}


def _dup_after(obs, new, lo, reach):
    """After an accepted edit the viewer prints the result. True if a substantive line of the
    replacement also appears within `reach` lines outside the replaced region."""
    win = _window(obs)
    if not win or not new:
        return None
    n = new.count("\n") + 1
    out = {win[k].strip() for k in list(range(lo - reach, lo)) + list(range(lo + n, lo + n + reach)) if k in win}
    return any(len(l.strip()) >= MINLEN and l.strip() in out for l in new.split("\n"))


def monitor_sweagent(traj):
    steps, root, meta = traj["steps"], traj.get("root") or "/", _meta(traj)
    cwd = root
    version, windows, total_lines, shifts, reads = {}, {}, {}, {}, {}
    seen_names, rows, last_failed = set(), [], False
    query = maint = 0

    for st in steps:
        t = st["i"]
        bash = None
        if st["kind"] == "bash":
            bash = bash_analyze(st.get("cmd") or "", cwd)
            cwd = bash["cwd"] if bash["cwd"].startswith(root) else cwd
        path = posixpath.normpath(st["path"]) if st.get("path") else None
        if path:
            seen_names.add(posixpath.basename(path))

        if st["kind"] == "edit" and st.get("rng") and path:
            t0 = now()
            lo, hi = st["rng"]
            v = version.get(path, 0)
            wins = windows.get(path, [])
            cover, partial = None, False
            for (j, wlo, whi, wv) in reversed(wins):
                if wlo <= lo and hi <= whi:
                    cover = (j, wv)
                    break
                if wlo <= lo <= whi:
                    partial = True
            if cover is None:
                cls = "partial" if partial else "blind"
            elif cover[1] == v:
                cls = "fresh"
            else:
                sh = any(s2 > cover[0] and start <= hi and d != 0 for (s2, start, d) in shifts.get(path, []))
                cls = "stale_shifted" if sh else "stale_unshifted"
            text = st.get("text", "")
            mism = posixpath.basename(path) not in text and any(n and n in text for n in seen_names)
            last = wins[-1] if wins else None
            in_last = bool(last) and last[1] <= lo and hi <= last[2]
            q = now() - t0
            query += q
            ok = st["err"] is None
            rows.append({**meta, "i": t, "cls": cls, "other_file": mism, "in_last_window": in_last,
                         "retry": last_failed, "fail": st["err"] == "lint", "err": st["err"],
                         "judged": st["err"] in (None, "lint"),
                         "accepted": ok, "path_is_test": _is_test_path(path),
                         "known_path": bool(wins), "src_age": t - cover[0] if cover else None,
                         "view_age": t - last[0] if last else None,
                         "misaligned": _misaligned(st.get("new"), _orig_lines(st["obs"]), lo, hi) if st["err"] == "lint" else None,
                         "dup_after3": _dup_after(st["obs"], st.get("new"), lo, 3) if ok else None,
                         "dup_after15": _dup_after(st["obs"], st.get("new"), lo, 15) if ok else None,
                         "lo": lo, "hi": hi, "new_lines": (st.get("new") or "").count("\n") + 1,
                         "query_ns": q, "_path": path, "_out": st["out_chars"]})

        if st["kind"] == "edit" and st["err"] is None and path:
            hdr = _SA_FILEHDR.search(st["obs"][:400])
            if hdr and st.get("rng"):
                nt, old = int(hdr.group(2)), total_lines.get(path)
                if old is not None:
                    shifts.setdefault(path, []).append((t, st["rng"][0], nt - old))
                total_lines[path] = nt
            version[path] = version.get(path, 0) + 1
        if st["kind"] == "create" and path:
            version[path] = version.get(path, 0) + 1
        if bash is not None:
            for w in bash["writes"] | bash["deletes"]:
                version[w] = version.get(w, 0) + 1
        if st["kind"] == "edit":
            last_failed = st["err"] is not None

        obs = st.get("obs") or ""
        hdr = _SA_FILEHDR.search(obs[:400])
        if hdr and st["err"] is None:
            t0 = now()
            p = posixpath.normpath(hdr.group(1))
            nums = [int(x) for x in _SA_LINE.findall(obs)]
            total_lines[p] = int(hdr.group(2))
            if nums:
                windows.setdefault(p, []).append((t, min(nums), max(nums), version.get(p, 0)))
            maint += now() - t0
            if st["kind"] == "view":
                reads.setdefault(p, []).append(t)

    # rework: the next accepted edit to the same file touches the lines just written
    for k, r in enumerate(rows):
        r["rework"] = None
        if r["accepted"]:
            r["rework"] = False
            end = r["lo"] + r["new_lines"] - 1
            for s in rows[k + 1:]:
                if s["i"] - r["i"] > 5:
                    break
                if s["_path"] == r["_path"]:
                    r["rework"] = s["lo"] <= end and s["hi"] >= r["lo"]
                    break
    _follow(rows, steps, reads, root)
    run = {**meta, "n_steps": len(steps), "n_edits": len(rows), "maint_ns": maint, "query_ns": query,
           "state_chars": None, "state_lines": sum(len(w) for w in windows.values())}
    return rows, run


# -------------------------------------------------------------------- driver

def work(args):
    corpus, path, group, limit = args
    name = f"{corpus}-{os.path.basename(path).split('.')[0]}-{group}"
    t0, rows, runs = time.time(), [], []
    fn = monitor_openhands if corpus == "openhands" else monitor_sweagent
    for tr in iter_chunk(corpus, path, group, limit):
        r, run = fn(tr)
        rows += r
        runs.append(run)
    for tbl, data in (("mon_oh" if corpus == "openhands" else "mon_sa", rows), ("mon_run", runs)):
        if data:
            keys = list(dict.fromkeys(k for row in data for k in row))
            d = os.path.join(OUT, tbl)
            os.makedirs(d, exist_ok=True)
            pq.write_table(pa.Table.from_pylist([{k: r.get(k) for k in keys} for r in data]),
                           os.path.join(d, f"{name}.parquet"), compression="zstd")
    return name, len(runs), time.time() - t0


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
