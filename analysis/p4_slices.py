"""Paper 4: audit slices.

For each successful file-mutating action: the direct evidence slice (observations whose
carrier tokens the action uses), its transitive closure, and the trace prefix a reviewer
would otherwise read.

Tables:
  totals        mutating actions, unwitnessed share, slice/prefix size quantiles
  by_kind       by action kind and whether the target lands in the final patch
  depth         how far back the oldest direct evidence sits (steps), share beyond k
  workload      per-run review workload: patch-relevant slices vs full trace
  fe            within-instance association of unwitnessed patch mutations with resolution
"""
from __future__ import annotations

import numpy as np

from common import CPT, con, fe_lpm, save

c = con()
R = {}

R["totals"] = c.execute("""
  SELECT corpus, count(*) actions, avg(unwitnessed::INT) unwitnessed,
    quantile_cont(n_direct, [0.5,0.9]) n_direct_q,
    quantile_cont(chars_direct, [0.5,0.9]) chars_direct_q,
    quantile_cont(chars_closure, [0.5,0.9]) chars_closure_q,
    quantile_cont(chars_prefix, [0.5,0.9]) chars_prefix_q,
    median(chars_direct / nullif(chars_prefix,0)) med_direct_ratio,
    median(chars_closure / nullif(chars_prefix,0)) med_closure_ratio,
    avg((n_closure = n_prefix)::INT) closure_is_whole_prefix
  FROM slice GROUP BY corpus""").df().to_dict("records")

R["by_kind"] = c.execute("""
  SELECT corpus, akind, in_patch, path_is_test, count(*) n, avg(unwitnessed::INT) unwitnessed,
    median(chars_direct) med_direct, median(chars_closure) med_closure, median(chars_prefix) med_prefix,
    median(chars_direct / nullif(chars_prefix,0)) med_ratio
  FROM slice GROUP BY 1,2,3,4 HAVING count(*) > 200 ORDER BY 1, n DESC""").df().to_dict("records")

R["depth"] = c.execute("""
  SELECT corpus, in_patch,
    quantile_cont(age_max, [0.5,0.75,0.9,0.99]) age_max_q,
    avg((age_max > 5)::INT) beyond5, avg((age_max > 10)::INT) beyond10,
    avg((age_max > 20)::INT) beyond20, avg((age_max > 40)::INT) beyond40
  FROM slice WHERE NOT unwitnessed GROUP BY 1,2 ORDER BY 1,2""").df().to_dict("records")

# per-run reviewer workload: read every patch-landing mutation's direct slice (deduplicated
# observations are not recoverable from aggregates, so this is an upper bound) vs the whole trace
w = c.execute("""
  WITH s AS (SELECT corpus, traj_id, sum(CASE WHEN in_patch THEN chars_direct ELSE 0 END) slice_chars,
                    sum(in_patch::INT) patch_mutations, count(*) mutations
             FROM slice GROUP BY corpus, traj_id)
  SELECT s.*, list_sum(t.obs_chars) + t.prompt_chars + list_sum(t.out_chars) trace_chars, t.resolved
  FROM s JOIN traj t USING (corpus, traj_id)""").df()
wl = {}
for corpus, d in w.groupby("corpus"):
    d = d[d.patch_mutations > 0]
    ratio = d.slice_chars / d.trace_chars
    wl[corpus] = {"runs": int(len(d)), "median_patch_mutations": float(d.patch_mutations.median()),
                  "median_slice_tokens": float(d.slice_chars.median() / CPT),
                  "median_trace_tokens": float(d.trace_chars.median() / CPT),
                  "median_ratio": float(ratio.median()), "p90_ratio": float(ratio.quantile(0.9))}
R["workload"] = wl

df = c.execute("""
  WITH s AS (SELECT corpus, traj_id, instance_id, any_value(resolved) resolved,
                avg(CASE WHEN in_patch THEN unwitnessed::INT END) unw_patch,
                avg(unwitnessed::INT) unw_all, count(*) muts
             FROM slice GROUP BY 1,2,3)
  SELECT s.*, t.n_steps FROM s JOIN traj t USING (corpus, traj_id)""").df()
fe = {}
for corpus, d in df.groupby("corpus"):
    d = d.dropna(subset=["unw_patch"]).copy()
    d["log_steps"] = np.log1p(d.n_steps)
    d["log_muts"] = np.log1p(d.muts)
    fe[corpus] = fe_lpm(d, "resolved", ["unw_patch", "log_steps", "log_muts"])
    fe[corpus]["mean_unw_patch_resolved"] = float(d[d.resolved == 1].unw_patch.mean())
    fe[corpus]["mean_unw_patch_unresolved"] = float(d[d.resolved == 0].unw_patch.mean())
R["fe"] = fe

save("p4_slices.json", R)
