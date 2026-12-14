"""Paper 5: what a sandbox policy would have blocked.

Offline replay: a run violates a deny-list policy if any of its shell commands falls in a
denied category. We report how often, how early, how violations relate to outcome, and
whether each task still has a compliant successful run.

Tables:
  prevalence    per category: share of runs using it, of resolved runs using it
  policies      per policy: violating runs, violating resolved runs, first-violation position,
                instances solvable at all vs solvable compliantly
  fe            within-instance resolve-rate difference, violating vs compliant runs
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from common import con, fe_lpm, save

c = con()
df = c.execute("SELECT corpus, traj_id, instance_id, model, resolved, n_steps, sbx_first, sbx_count, outside_writes FROM traj").df()
df["first"] = df.sbx_first.map(json.loads)
df["count"] = df.sbx_count.map(json.loads)

CATS = ["net_pkg_install", "net_fetch", "net_python_http", "delete", "delete_recursive", "git_history",
        "git_read", "process_control", "privilege", "env_mutation", "system_path_write", "test_run",
        "python_exec", "read_only_inspect"]
R = {"prevalence": {}}
for corpus, d in df.groupby("corpus"):
    rows = []
    for cat in CATS:
        used = d["first"].map(lambda f: cat in f)
        rows.append({"category": cat, "runs_share": float(used.mean()),
                     "resolved_runs_share": float(used[d.resolved == 1].mean()),
                     "uses_per_using_run": float(d.loc[used, "count"].map(lambda x: x.get(cat, 0)).mean()) if used.any() else 0.0})
    rows.append({"category": "write_outside_workspace", "runs_share": float((d.outside_writes > 0).mean()),
                 "resolved_runs_share": float((d[d.resolved == 1].outside_writes > 0).mean()), "uses_per_using_run": None})
    R["prevalence"][corpus] = rows

POLICIES = {
    "no_network": ["net_pkg_install", "net_fetch", "net_python_http"],
    "no_package_install": ["net_pkg_install"],
    "no_recursive_delete": ["delete_recursive"],
    "no_delete": ["delete"],
    "no_git_mutation": ["git_history"],
    "no_privilege_or_system_write": ["privilege", "system_path_write", "__outside"],
    "no_process_control": ["process_control"],
    "strict": ["net_pkg_install", "net_fetch", "net_python_http", "delete_recursive", "git_history",
               "privilege", "system_path_write", "__outside", "process_control", "env_mutation"],
}


def first_violation(row, cats):
    steps = [row["first"][c] for c in cats if c in row["first"]]
    if "__outside" in cats and row["outside_writes"] > 0:
        steps.append(row["first"].get("__outside_step", row["n_steps"]))  # step unknown: count at end
    return min(steps) if steps else None


R["policies"], R["fe"] = {}, {}
for corpus, d in df.groupby("corpus"):
    d = d.copy()
    R["policies"][corpus], R["fe"][corpus] = {}, {}
    solvable = d.groupby("instance_id").resolved.max()
    for name, cats in POLICIES.items():
        fv = d.apply(lambda r: first_violation(r, cats), axis=1)
        viol = fv.notna()
        d["viol"] = viol.astype(int)
        pos = (fv[viol] / d.loc[viol, "n_steps"].clip(lower=1)).clip(upper=1)
        compliant_solv = d[~viol].groupby("instance_id").resolved.max().reindex(solvable.index).fillna(0)
        lost = ((solvable == 1) & (compliant_solv == 0)).sum()
        R["policies"][corpus][name] = {
            "violating_runs": float(viol.mean()),
            "violating_resolved_runs": float(viol[d.resolved == 1].mean()),
            "resolve_rate_violating": float(d.loc[viol, "resolved"].mean()) if viol.any() else None,
            "resolve_rate_compliant": float(d.loc[~viol, "resolved"].mean()),
            "median_first_violation_position": float(pos.median()) if len(pos) else None,
            "solvable_instances": int(solvable.sum()),
            "compliantly_solvable_instances": int(compliant_solv.sum()),
            "instances_lost": int(lost),
            "instances_lost_share_of_solvable": float(lost / max(solvable.sum(), 1)),
        }
        if viol.any() and (~viol).any():
            dd = d.assign(log_steps=np.log1p(d.n_steps))
            R["fe"][corpus][name] = fe_lpm(dd, "resolved", ["viol", "log_steps"])

save("p5_sandbox.json", R)
