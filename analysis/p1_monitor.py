"""Paper 1: what a runtime monitor could warn about, and at what cost.

Reads the pass-4 tables (trajlab.pass4). Writes results/p1_monitor.json.

  oh / sa        policy table: share flagged, precision, recall, false-positive rate, lift,
                 95% intervals from a bootstrap over task instances
  judged         edits with and without an evaluated precondition
  classes*       failure by provenance class, all and first attempts, by target and model
  aborts         the two ways a conditional edit aborts, and what each rule sees
  split          failure by provenance class x support in the maintained view
  why            how unsupported anchors differ from what was shown
  ambiguity      anchors that occur more than once in what the agent has seen
  residual       what the best rule misses
  bill           what recovering from a failure costs, and the break-even size of a warning
  remedy         next attempt after a failure, with and without re-reading the file
  by_repo        spread of the best rule over repositories
  overhead       monitor time per action and state kept
"""
from __future__ import annotations

import numpy as np

from common import OUT, con, save, wilson

c = con()
for t in ("mon_oh", "mon_sa", "mon_run"):
    c.execute(f"CREATE VIEW {t}_every AS SELECT * FROM read_parquet('{OUT}/{t}/*.parquet', union_by_name=true)")
    # only edits whose precondition (or lint check) was evaluated have an outcome
    c.execute(f"CREATE VIEW {t} AS SELECT * FROM {t}_every" + ("" if t == "mon_run" else " WHERE judged"))
rec = lambda q: c.execute(q).df().to_dict("records")
R = {}
B = 1000
rng = np.random.default_rng(20261215)

PROV = "cls IN ('unseen','reconstructed')"
MISS = "(NOT in_view AND NOT in_dirty_view)"
AMB = "amb_view"
OH = {
    "never read": "NOT known_path",
    "changed outside the editor": "side_since_seen",
    "changed since last view": "mod_since_view",
    "view older than 20 steps": "coalesce(view_age > 20, true)",
    "source older than a write": "cls = 'stale'",
    "provenance class": PROV,
    "maintained view": MISS,
    "maintained view, strict": "NOT in_view",
    "ambiguous in view": AMB,
    "maintained view + ambiguity": f"({MISS} OR {AMB})",
}
SA = {
    "never opened": "NOT known_path",
    "changed since covering window": "cls LIKE 'stale%'",
    "outside the last window": "NOT in_last_window",
    "view older than 5 steps": "coalesce(view_age > 5, true)",
    "no covering window": "cls IN ('blind','partial')",
    "position provenance": "cls <> 'fresh'",
    "reasoning names another file": "other_file",
    "position provenance + other file": "(cls <> 'fresh' OR other_file)",
}


def policies(table, pols, where="NOT retry", boot=True):
    cols = ", ".join(f"sum(({p})::INT) a{k}, sum((({p}) AND fail)::INT) b{k}, "
                     f"coalesce(sum(cascade) FILTER (WHERE {p}), 0) c{k}" for k, p in enumerate(pols.values()))
    d = c.execute(f"SELECT instance_id, count(*) n, sum(fail::INT) f, {cols} FROM {table} WHERE {where} GROUP BY 1 ORDER BY 1").df()
    M = d.drop(columns="instance_id").to_numpy(float)
    names = list(d.columns[1:])
    ix = {v: i for i, v in enumerate(names)}
    S = [M.sum(0)]
    if boot:
        G = len(M)
        for _ in range(B):
            S.append(np.bincount(rng.integers(0, G, G), minlength=G) @ M)
    S = np.array(S)
    out = []
    for k, name in enumerate(pols):
        n, f, a, b, cs = S[:, ix["n"]], S[:, ix["f"]], S[:, ix[f"a{k}"]], S[:, ix[f"b{k}"]], S[:, ix[f"c{k}"]]
        with np.errstate(divide="ignore", invalid="ignore"):
            m = {"flagged": a / n, "precision": b / a, "recall": b / f, "fpr": (a - b) / (n - f),
                 "lift": (b / a) / (f / n), "failing_steps_per_warning": cs / a}
        row = {"policy": name, "n": int(n[0]), "fails": int(f[0]), "warned": int(a[0]), "caught": int(b[0])}
        for kk, v in m.items():
            row[kk] = float(v[0])
            if boot:
                row[kk + "_ci"] = [float(x) for x in np.nanpercentile(v[1:], [2.5, 97.5])]
        out.append(row)
    return out


R["judged"] = {t: rec(f"""SELECT retry, coalesce(err,'accepted') err, judged, count(*) n FROM {t}_every GROUP BY 1,2,3 ORDER BY 1,4 DESC""")
               for t in ("mon_oh", "mon_sa")}


def rates(q):
    out = rec(q)
    for r in out:
        r["rate"], r["lo"], r["hi"] = wilson(int(r["k"]), int(r["n"]))
    return out


R["classes"] = {t: {w: rates(f"""SELECT cls, count(*) n, sum(fail::INT) k, sum((err='nomatch')::INT) nomatch, sum((err='multi')::INT) multi
                                 FROM {t} WHERE {cond} GROUP BY 1 ORDER BY 1""")
                    for w, cond in (("first", "NOT retry"), ("all", "true"))} for t in ("mon_oh", "mon_sa")}
R["classes_target"] = {t: rates(f"""SELECT path_is_test, cls, count(*) n, sum(fail::INT) k FROM {t} WHERE NOT retry
                                    GROUP BY 1,2 ORDER BY 1,2""") for t in ("mon_oh", "mon_sa")}
R["classes_model"] = rates("""SELECT model, path_is_test, cls, count(*) n, sum(fail::INT) k FROM mon_sa WHERE NOT retry
                              GROUP BY 1,2,3 ORDER BY 1,2,3""")
c.execute(f"CREATE VIEW coh1 AS SELECT * FROM read_parquet('{OUT}/coh/*.parquet', union_by_name=true)")
J = "mon_oh m JOIN coh1 k USING (corpus, traj_id, i)"
R["stale_via"] = rates(f"SELECT k.stale_via via, count(*) n, sum(m.fail::INT) k FROM {J} WHERE NOT m.retry AND m.cls='stale' GROUP BY 1 ORDER BY 2 DESC")
R["src_kind"] = rates(f"""SELECT k.src_kind src_kind, m.cls cls, count(*) n, sum(m.fail::INT) k FROM {J}
                          WHERE NOT m.retry AND m.cls IN ('fresh','stale') GROUP BY 1,2 HAVING count(*) >= 150 ORDER BY 3 DESC""")
for t in ("mon_oh", "mon_sa"):
    d = {r["cls"]: r for r in R["classes"][t]["first"]}
    base, tot = d["fresh"]["rate"], sum(r["k"] for r in d.values())
    ex = {k: r["k"] - base * r["n"] for k, r in d.items() if k != "fresh"}
    R.setdefault("excess", {})[t] = {"total": sum(ex.values()), "share_of_failures": sum(ex.values()) / tot,
                                     "by_class": {k: v / sum(ex.values()) for k, v in ex.items()}}
R["aborts"] = rec(f"""SELECT err, count(*) n, sum(({MISS})::INT) unsupported, sum(({AMB})::INT) ambiguous, sum((cls='stale')::INT) stale,
                        sum(({PROV})::INT) prov FROM mon_oh WHERE NOT retry AND fail GROUP BY 1 ORDER BY 1""")
R["accepted_unsupported"] = rec(f"SELECT count(*) accepted, sum(({MISS})::INT) unsupported FROM mon_oh WHERE NOT retry AND NOT fail")
R["sa_signs"] = rec("""SELECT coalesce(misaligned,false) repeats_line, count(*) n, sum((cls<>'fresh' OR other_file)::INT) caught,
                         sum((cls<>'fresh')::INT) nonfresh FROM mon_sa WHERE NOT retry AND fail GROUP BY 1 ORDER BY 1""")

R["oh"] = policies("mon_oh", OH)
R["oh_all"] = policies("mon_oh", OH, "true", boot=False)
R["sa"] = policies("mon_sa", SA)
R["sa_all"] = policies("mon_sa", SA, "true", boot=False)
R["sa_model"] = {m: policies("mon_sa", SA, f"NOT retry AND model='{m}'", boot=False)
                 for (m,) in c.execute("SELECT DISTINCT model FROM mon_sa ORDER BY 1").fetchall()}
R["oh_target"] = {k: policies("mon_oh", OH, f"NOT retry AND {w}", boot=False)
                  for k, w in (("source", "NOT path_is_test"), ("scratch_or_test", "path_is_test"))}

rows = rec("""SELECT cls, CASE WHEN in_view THEN 'supported' WHEN in_dirty_view THEN 'unknown' ELSE 'unsupported' END support,
                     count(*) n, sum(fail::INT) k FROM mon_oh WHERE NOT retry GROUP BY 1,2 ORDER BY 1,2""")
rows += [r | {"cls": "all"} for r in rec("""SELECT CASE WHEN in_view THEN 'supported' WHEN in_dirty_view THEN 'unknown' ELSE 'unsupported' END support,
                     count(*) n, sum(fail::INT) k FROM mon_oh WHERE NOT retry GROUP BY 1 ORDER BY 1""")]
for r in rows:
    r["rate"], r["lo"], r["hi"] = wilson(int(r["k"]), int(r["n"]))
R["split"] = rows

rows = rec(f"""SELECT why, count(*) n, sum(fail::INT) k, sum((err='multi')::INT) multi, median(anchor_lines) lines
               FROM mon_oh WHERE NOT retry AND {MISS} GROUP BY 1 ORDER BY 2 DESC""")
for r in rows:
    r["rate"], r["lo"], r["hi"] = wilson(int(r["k"]), int(r["n"]))
R["why"] = rows

R["ambiguity"] = rec(f"""SELECT {AMB} ambiguous, count(*) n, sum(fail::INT) k, sum((err='multi')::INT) multi,
                           sum((err='nomatch')::INT) nomatch FROM mon_oh WHERE NOT retry AND in_view GROUP BY 1 ORDER BY 1""")
R["residual"] = rec(f"""SELECT CASE WHEN in_view THEN 'supported' ELSE 'unknown' END support, err, count(*) n
                         FROM mon_oh WHERE NOT retry AND fail AND NOT ({MISS} OR {AMB}) GROUP BY 1,2 ORDER BY 3 DESC""")

BEST = f"({MISS} OR {AMB})"
R["bill"] = {}
for t, best in (("mon_oh", BEST), ("mon_sa", "(cls <> 'fresh' OR other_file)")):
    R["bill"][t] = rec(f"""
      SELECT {best} flagged, count(*) n, sum(fail::INT) fails, count(recover_steps) recovered,
        avg(recover_steps) steps_mean, median(recover_steps) steps_median,
        avg(recover_chars) chars_mean, median(recover_chars) chars_median,
        sum(recover_steps) / count(*) steps_per_edit, sum(recover_chars) / count(*) chars_per_edit
      FROM {t} WHERE NOT retry GROUP BY 1 ORDER BY 1""")
R["last_view_chars"] = rec("SELECT median(view_chars) med, quantile_cont(view_chars,.9) p90 FROM mon_oh WHERE NOT retry")

R["remedy"] = rec(f"""
  SELECT CASE WHEN {MISS} THEN 'unsupported' WHEN {AMB} THEN 'ambiguous' ELSE 'other' END grp, nx_read,
    count(*) n, sum(nx_fail::INT) k, avg(nx_fail::INT) next_fail
  FROM mon_oh WHERE fail AND NOT retry AND nx_exists GROUP BY 1,2 ORDER BY 1,2""")

repo = c.execute(f"""SELECT repo, count(*) n, sum(fail::INT) f, sum(({BEST})::INT) a, sum((fail AND {BEST})::INT) b,
                       sum((mod_since_view)::INT) a0, sum((fail AND mod_since_view)::INT) b0
                     FROM mon_oh WHERE NOT retry GROUP BY 1 HAVING sum(fail::INT) >= 10""").df()
p, r0, l, l0 = repo.b / repo.a, repo.b / repo.f, (repo.b / repo.a) / (repo.f / repo.n), (repo.b0 / repo.a0) / (repo.f / repo.n)
R["by_repo"] = {"repos": len(repo), "all_repos": c.execute("SELECT count(DISTINCT repo) FROM mon_oh").fetchone()[0],
                **{k: [float(x) for x in np.nanpercentile(v, [10, 25, 50, 75, 90])]
                   for k, v in (("precision", p), ("recall", r0), ("lift", l), ("lift_changed_since_view", l0))},
                "lift_above_freshness_rule": float((l > l0).mean())}

R["overhead"] = {
    "run": rec("""SELECT corpus, sum(n_steps) steps, sum(maint_ns+query_ns)/sum(n_steps)/1e3 class_us_per_step,
                    sum(view_ns)/sum(n_steps)/1e3 view_us_per_step, median(view_chars) view_chars_med,
                    quantile_cont(view_chars,.99) view_chars_p99, median(state_chars) state_chars_med,
                    quantile_cont(state_chars,.99) state_chars_p99 FROM mon_run WHERE n_steps>0 GROUP BY 1 ORDER BY 1"""),
    "query_us": {t: c.execute(f"SELECT quantile_cont(query_ns/1e3,[.5,.95,.99]) FROM {t}").fetchone()[0] for t in ("mon_oh", "mon_sa")}}
save("p1_monitor.json", R)

for k in ("oh", "sa"):
    print(f"\n{k}: n={R[k][0]['n']} fails={R[k][0]['fails']}")
    for r in R[k]:
        ci = lambda m: f"{100*r[m]:5.1f} [{100*r[m+'_ci'][0]:.1f},{100*r[m+'_ci'][1]:.1f}]"
        print(f"  {r['policy']:34s} flag {ci('flagged'):22s} prec {ci('precision'):20s} rec {ci('recall'):20s} lift {r['lift']:5.1f} [{r['lift_ci'][0]:.1f},{r['lift_ci'][1]:.1f}] steps/warn {r['failing_steps_per_warning']:.2f}")
