"""The monitor must not use anything that happens at or after the edit it judges.

For a sample of runs, cut the run at each edit, blank that edit's result, replay, and compare
the verdict with the one from the full replay. Also checks the maintained view on a toy run.

    TRAJLAB_DATA=... python -m tests.test_no_lookahead [runs per chunk]
"""
import sys

from trajlab.normalize import chunks, iter_chunk
from trajlab.pass4 import monitor_openhands, monitor_sweagent

OH = ("cls", "in_view", "in_dirty_view", "amb_view", "mod_since_view", "side_since_seen", "known_path", "view_age")
SA = ("cls", "other_file", "in_last_window", "known_path", "view_age")


def check(fn, keys, tr):
    full, _ = fn(tr)
    for r in full:
        cut = [dict(s) for s in tr["steps"][: r["i"] + 1]]
        cut[-1].update(obs="", err=None)
        got = [x for x in fn({**tr, "steps": cut})[0] if x["i"] == r["i"]][0]
        assert all(got[k] == r[k] for k in keys), (tr["traj_id"], r["i"], {k: (r[k], got[k]) for k in keys if r[k] != got[k]})
    return len(full)


def step(i, kind, **k):
    base = dict(i=i, kind=kind, tool=kind, path=None, anchor=None, new=None, rng=None, cmd=None, obs="", err=None,
                text="", in_chars=0, out_chars=1, open_file=None)
    return base | k


def toy():
    f = "/w/a.py"
    S = [step(0, "view", path=f, obs="     1\talpha = 1\n     2\tbeta = 2\n     3\tgamma = 3"),
         step(1, "edit", path=f, anchor="beta = 2", new="beta = 20", obs="ok"),
         step(2, "edit", path=f, anchor="alpha = 1\nbeta = 20", new="x = 1\nx = 1", obs="ok"),   # composed: view + own edit
         step(3, "edit", path=f, anchor="x = 1", new="y", obs="ERROR", err="multi"),               # ambiguous
         step(4, "edit", path=f, anchor="delta = 4", new="y", obs="ERROR", err="nomatch"),         # never shown
         step(5, "bash", cmd="sed -i s/gamma/g/ /w/a.py"),
         step(6, "edit", path=f, anchor="gamma = 3", new="y", obs="ERROR", err="nomatch")]         # dirty
    rows, _ = monitor_openhands(dict(corpus="openhands", traj_id="t", instance_id="t", repo="t", model="t", resolved=0, root="/w", steps=S))
    got = {r["i"]: (r["cls"], r["in_view"], r["in_dirty_view"], r["amb_view"]) for r in rows}
    assert got[2] == ("reconstructed", True, False, False), got[2]
    assert got[3][1] and got[3][3], got[3]
    assert got[4] == ("unseen", False, False, False), got[4]
    assert got[6] == ("stale", False, True, False), got[6]


if __name__ == "__main__":
    toy()
    k = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    n = {"openhands": 0, "sweagent": 0}
    for (c, p, g) in chunks():
        for tr in iter_chunk(c, p, g, k):
            n[c] += check(*((monitor_openhands, OH) if c == "openhands" else (monitor_sweagent, SA)), tr)
    print("no look-ahead on", n, "edits; toy run ok")
