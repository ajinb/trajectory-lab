"""Revision v1.1: diagnostics added in response to review, all five papers.

Reads the pass-3 tables (trajlab.pass3) plus traj and coh. Writes results/rev1_diagnostics.json.

  p1.model_target   SWE-agent first-attempt failure by model x class x target, Wilson CIs
  p1.lint           what a rejected first-attempt edit looked like, by class (repository source)
  p1.stale_cause    what happened between the covering window and a stale edit
  p2.batched        per-step LRU vs compaction to a low-water mark
  p3.weighting      run-weighted vs instance-weighted resolve rate on the same sample
  p4.dedup          reviewer workload with shared observations counted once
  p4.unwitnessed    what unwitnessed actions draw on instead
  p5.cleanup        deny-delete cost when end-of-run cleanup deletes are set aside
"""
from __future__ import annotations

from common import CPT, OUT, con, save, wilson

c = con()
for t in ("sa3", "ev3", "sl3", "uw3", "del3"):
    c.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{OUT}/{t}/*.parquet', union_by_name=true)")
R = {}
rec = lambda q: c.execute(q).df().to_dict("records")

# ------------------------------------------------------------------ paper 1
rows = rec("""SELECT model, cls, path_is_test, count(*) n, sum(fail::INT) k
              FROM sa3 WHERE NOT retry GROUP BY 1,2,3 ORDER BY 1,2,3""")
for r in rows:
    r["rate"], r["lo"], r["hi"] = wilson(int(r["k"]), int(r["n"]))
SIG = "(coalesce(misaligned,false) OR target_mismatch)"
R["p1"] = {
    "model_target": rows,
    "lint": rec(f"""
      SELECT path_is_test, cls, count(*) n, avg(fail::INT) fail,
        sum(fail::INT) fails,
        avg(CASE WHEN fail THEN (misaligned IS NULL)::INT END) no_original_shown,
        avg(CASE WHEN fail THEN coalesce(misaligned,false)::INT END) misaligned,
        avg((fail AND coalesce(misaligned,false))::INT) fail_misaligned,
        avg((fail AND target_mismatch)::INT) fail_other_file,
        avg(CASE WHEN fail THEN target_mismatch::INT END) other_file_named,
        avg(CASE WHEN fail THEN {SIG}::INT END) any_signature,
        avg(CASE WHEN fail THEN lint_syntax::INT END) syntax,
        avg(CASE WHEN fail THEN lint_undefined::INT END) undefined_name,
        avg((fail AND {SIG})::INT) fail_with_signature,
        avg((fail AND NOT {SIG})::INT) fail_without_signature
      FROM sa3 WHERE NOT retry GROUP BY 1,2 ORDER BY 1,2"""),
    "stale_cause": rec("""
      SELECT cls, count(*) n, avg(fail::INT) fail,
        avg((n_bash_between>0)::INT) shell_write, avg((n_create_between>0)::INT) re_created,
        avg((n_editor_between>0)::INT) editor_write, avg(overlap_between::INT) same_lines_edited,
        avg(editor_below::INT) edited_below, avg(editor_above_noshift::INT) edited_at_or_above_no_shift,
        avg(editor_shift_unknown::INT) shift_unknown,
        avg((n_noncover_windows>0)::INT) newer_window_elsewhere,
        median(n_noncover_windows) med_newer_windows, median(src_age) med_age, median(range_lines) med_range
      FROM sa3 WHERE NOT retry AND cls LIKE 'stale%' GROUP BY 1 ORDER BY 1"""),
    "stale_unshifted_split": rec("""
      SELECT CASE WHEN n_editor_between=0 THEN 'shell or create only'
                  WHEN overlap_between THEN 'same lines edited, no line-count change'
                  WHEN editor_below AND NOT editor_above_noshift THEN 'edited below only'
                  ELSE 'edited above without a shift, or mixed' END cause,
        count(*) n, avg(fail::INT) fail, avg(CASE WHEN fail THEN target_mismatch::INT END) other_file_named,
        median(src_age) med_age, median(range_lines) med_range,
        avg((range_start<=3)::INT) starts_in_first_3_lines, avg((prev_kind='bash')::INT) prev_shell,
        avg((prev_kind='edit')::INT) prev_edit, median(new_lines) med_new_lines
      FROM sa3 WHERE NOT retry AND cls='stale_unshifted' GROUP BY 1 ORDER BY 2 DESC"""),
    "head_of_file": rec("""
      SELECT cls, path_is_test, range_start<=3 AND range_lines<=3 head, count(*) n, avg(fail::INT) fail,
        avg(target_mismatch::INT) other_file_named, median(new_lines) med_new_lines
      FROM sa3 WHERE NOT retry AND cls IN ('fresh','stale_unshifted','stale_shifted','blind') GROUP BY 1,2,3 ORDER BY 2,1,3"""),
    "other_file": rec("""
      SELECT path_is_test, cls, target_mismatch, count(*) n, avg(fail::INT) fail
      FROM sa3 WHERE NOT retry GROUP BY 1,2,3 ORDER BY 1,2,3"""),
}

# ------------------------------------------------------------------ paper 2
R["p2"] = {"batched": []}
for B in (32000, 128000):
    for k in ("step", "75", "50"):
        R["p2"]["batched"] += rec(f"""
          SELECT corpus, {B} budget, '{k}' policy, sum("miss:{k}@{B}")/sum(far) miss,
            avg("events:{k}@{B}") events_per_run,
            avg(("events:{k}@{B}">0)::INT) runs_evicting,
            sum("events:{k}@{B}")/sum(CASE WHEN "events:{k}@{B}">0 THEN 1 ELSE 0 END) events_per_evicting_run,
            sum("reprefill:{k}@{B}")/sum("ctx:{k}@{B}") reprefill_share
          FROM ev3 GROUP BY 1 ORDER BY 1""")

# ------------------------------------------------------------------ paper 3
R["p3"] = {"weighting": {}}
df = c.execute("SELECT corpus, instance_id, resolved FROM traj WHERE n_steps>0").df()
for corpus, d in df.groupby("corpus"):
    g = d.groupby("instance_id").resolved.agg(["size", "mean"])
    keep = g[g["size"] >= 5]
    dk = d[d.instance_id.isin(keep.index)]
    R["p3"]["weighting"][corpus] = {
        "run_weighted_all": float(d.resolved.mean()), "run_weighted_ge5": float(dk.resolved.mean()),
        "instance_weighted_ge5": float(keep["mean"].mean()), "instances_ge5": int(len(keep)), "runs_ge5": int(len(dk)),
        "corr_runs_vs_rate": float(g["size"].corr(g["mean"])),
        "rate_instances_5_20_runs": float(keep[keep["size"] <= 20]["mean"].mean()),
        "rate_instances_over_20_runs": float(keep[keep["size"] > 20]["mean"].mean()),
        "n_5_20": int((keep["size"] <= 20).sum()), "n_over_20": int((keep["size"] > 20).sum())}

# ------------------------------------------------------------------ paper 4
R["p4"] = {
    "dedup": rec(f"""
      WITH w AS (SELECT s.corpus, s.union_patch_direct u, s.union_patch_closure uc,
                   list_sum(t.obs_chars) + t.prompt_chars + list_sum(t.out_chars) trace
                 FROM sl3 s JOIN traj t USING (corpus, traj_id) WHERE s.n_patch_mut > 0)
      SELECT corpus, count(*) runs, median(u)/{CPT} med_tokens, median(trace)/{CPT} med_trace_tokens,
        median(u/trace) med_ratio, quantile_cont(u/trace, 0.9) p90_ratio, max(u/trace) max_ratio,
        median(uc/trace) med_closure_ratio, quantile_cont(uc/trace, 0.9) p90_closure_ratio
      FROM w GROUP BY 1 ORDER BY 1"""),
    "unwitnessed": rec("""
      SELECT corpus, CASE WHEN in_patch AND NOT path_is_test THEN 'patch source edit'
                          WHEN in_patch THEN 'patch test edit' ELSE 'outside patch' END grp,
        count(*) n, avg((a_issue>0)::INT) args_use_issue_identifier,
        avg((a_issue=0 AND a_agent_first>0)::INT) args_only_agent_identifiers,
        avg((a_issue=0 AND a_agent_first=0)::INT) args_no_new_identifier,
        avg((b_issue>0)::INT) content_uses_issue_identifier,
        avg((b_issue=0 AND b_agent_first>0)::INT) content_only_agent_identifiers,
        avg((b_issue=0 AND b_agent_first=0)::INT) content_no_new_identifier
      FROM uw3 WHERE akind <> 'bash' GROUP BY 1,2 ORDER BY 1,2"""),
    # a lexically unwitnessed SWE-agent edit can still target lines the viewer had displayed
    "unwitnessed_displayed": rec("""
      SELECT u.path_is_test, count(*) n, avg((s.cls='fresh')::INT) fresh_window,
        avg((s.cls LIKE 'stale%')::INT) stale_window, avg((s.cls='partial')::INT) partly, avg((s.cls='blind')::INT) blind
      FROM uw3 u JOIN sa3 s USING (traj_id, i) WHERE u.corpus='sweagent' AND u.in_patch GROUP BY 1 ORDER BY 1"""),
    "patch_source_edits": rec("""SELECT corpus, count(*) n, avg(unwitnessed::INT) unwitnessed FROM slice
      WHERE in_patch AND NOT path_is_test AND akind='edit' GROUP BY 1 ORDER BY 1"""),
}

# ------------------------------------------------------------------ paper 5
R["p5"] = {"split": rec("""SELECT corpus, sum(del_own_mid) own_mid, sum(del_own_cleanup) own_cleanup,
    sum(del_pre_mid) pre_mid, sum(del_pre_cleanup) pre_cleanup,
    sum(del_unknown_mid) unk_mid, sum(del_unknown_cleanup) unk_cleanup FROM del3 GROUP BY 1 ORDER BY 1"""), "policies": {}}
d5 = c.execute("SELECT * FROM del3").df()
POL = {"any_delete": ["own_mid", "own_cleanup", "pre_mid", "pre_cleanup", "unknown_mid", "unknown_cleanup"],
       "any_delete_midrun": ["own_mid", "pre_mid", "unknown_mid"],
       "preexisting": ["pre_mid", "pre_cleanup"], "preexisting_midrun": ["pre_mid"]}
for corpus, d in d5.groupby("corpus"):
    solv = d.groupby("instance_id").resolved.max()
    out = {}
    for name, cols in POL.items():
        v = d[["del_" + x for x in cols]].sum(axis=1) > 0
        comp = d[~v].groupby("instance_id").resolved.max().reindex(solv.index).fillna(0)
        lost = int(((solv == 1) & (comp == 0)).sum())
        out[name] = {"violating_runs": float(v.mean()), "violating_resolved": float(v[d.resolved == 1].mean()),
                     "lost": lost, "lost_share": lost / int(solv.sum()), "solvable": int(solv.sum())}
    R["p5"]["policies"][corpus] = out

save("rev1_diagnostics.json", R)
