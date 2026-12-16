"""Paper 1: agents invalidate their own context.

Tables:
  corpus      corpus summary
  classes     addressing-provenance class x failure, per corpus (Wilson 95% CI)
  stale_via   OpenHands stale anchors by the write that made them stale
  fail_types  OpenHands failure type by class (nomatch vs multi)
  by_model    SWE-agent class x failure per model
  by_target   test/scratch file vs repository source file
  mismatch    SWE-agent edits whose reasoning names a different file than the open one
  age         failure by age of the source observation
  fe          within-instance association of hazard exposure with resolution
  agreement   lexical-provenance proxy vs exact anchor provenance
  rejected_before_check       OpenHands calls rejected before the anchor was looked up
  classes_first_checked_only  first-attempt failure with those calls left out
"""
from __future__ import annotations

import sys

from common import con, fe_lpm, save, wilson

c = con()
R = {}

R["corpus"] = c.execute("""
  SELECT corpus, count(*) runs, count(DISTINCT instance_id) instances, avg(resolved) resolved_rate,
         avg(n_steps) mean_steps, median(n_steps) median_steps, sum(n_edits) edits,
         count(DISTINCT model) models
  FROM traj GROUP BY corpus ORDER BY corpus""").df().to_dict("records")

rows = c.execute("""
  SELECT corpus, cls, count(*) n, sum(fail::INT) fails
  FROM coh GROUP BY corpus, cls ORDER BY corpus, n DESC""").fetchall()
R["classes"] = [{"corpus": a, "cls": b, "n": n, "fails": k, "rate": wilson(k, n)} for a, b, n, k in rows]

rows = c.execute("""
  SELECT stale_via, count(*) n, sum(fail::INT) fails, median(n_writes_between) med_writes
  FROM coh WHERE corpus='openhands' AND cls='stale' GROUP BY stale_via ORDER BY n DESC""").fetchall()
R["stale_via"] = [{"via": a, "n": n, "fails": k, "rate": wilson(k, n), "median_writes_between": m} for a, n, k, m in rows]

R["fail_types"] = c.execute("""
  SELECT cls, count(*) n, sum((err='nomatch')::INT) nomatch, sum((err='multi')::INT) multi
  FROM coh WHERE corpus='openhands' GROUP BY cls ORDER BY n DESC""").df().to_dict("records")

rows = c.execute("""
  SELECT model, cls, count(*) n, sum(fail::INT) fails
  FROM coh WHERE corpus='sweagent' GROUP BY model, cls ORDER BY model, n DESC""").fetchall()
R["by_model"] = [{"model": a, "cls": b, "n": n, "fails": k, "rate": wilson(k, n)} for a, b, n, k in rows]

rows = c.execute("""
  SELECT corpus, path_is_test, cls, count(*) n, sum(fail::INT) fails
  FROM coh GROUP BY corpus, path_is_test, cls ORDER BY corpus, path_is_test, n DESC""").fetchall()
R["by_target"] = [{"corpus": a, "scratch_or_test": bool(t), "cls": b, "n": n, "fails": k, "rate": wilson(k, n)}
                  for a, t, b, n, k in rows]

rows = c.execute("""
  SELECT target_mismatch, count(*) n, sum(fail::INT) fails
  FROM coh WHERE corpus='sweagent' GROUP BY target_mismatch ORDER BY target_mismatch DESC""").fetchall()
R["mismatch"] = [{"target_mismatch": bool(a), "n": n, "fails": k, "rate": wilson(k, n)} for a, n, k in rows]

rows = c.execute("""
  SELECT corpus, CASE WHEN src_age<=1 THEN '1' WHEN src_age<=3 THEN '2-3' WHEN src_age<=10 THEN '4-10'
                      WHEN src_age<=30 THEN '11-30' ELSE '>30' END bucket,
         cls, count(*) n, sum(fail::INT) fails
  FROM coh WHERE src_age IS NOT NULL GROUP BY 1,2,3 ORDER BY 1,3,2""").fetchall()
R["age"] = [{"corpus": a, "age": b, "cls": cl, "n": n, "fails": k, "rate": wilson(k, n)} for a, b, cl, n, k in rows]

agree = c.execute("""
  SELECT count(*) n, sum(anchor_agree::INT) k FROM coh WHERE anchor_agree IS NOT NULL""").fetchone()
R["agreement"] = {"n": agree[0], "agree": agree[1], "rate": wilson(agree[1], agree[0])}

# within-instance association: per-run hazard exposure vs resolution
df = c.execute("""
  WITH e AS (
    SELECT corpus, traj_id, instance_id, any_value(resolved) resolved, count(*) edits,
      avg((cls IN ('stale','stale_shifted','stale_unshifted'))::INT) stale_share,
      avg((cls IN ('unseen','reconstructed','blind','partial'))::INT) unseen_share,
      avg(fail::INT) fail_share
    FROM coh GROUP BY corpus, traj_id, instance_id)
  SELECT e.*, t.n_steps FROM e JOIN traj t USING (corpus, traj_id)""").df()
fe = {}
for corpus, d in df.groupby("corpus"):
    d = d.copy()
    d["log_steps"] = __import__("numpy").log1p(d["n_steps"])
    d["log_edits"] = __import__("numpy").log1p(d["edits"])
    fe[corpus] = {
        "hazard": fe_lpm(d, "resolved", ["stale_share", "unseen_share", "log_steps", "log_edits"]),
        "failure": fe_lpm(d, "resolved", ["fail_share", "log_steps", "log_edits"]),
        "runs": int(len(d)),
        "mean_stale_share": float(d.stale_share.mean()),
        "runs_with_any_stale": float((d.stale_share > 0).mean()),
        "runs_with_any_unseen": float((d.unseen_share > 0).mean()),
    }
R["fe"] = fe

# exposure in resolved vs unresolved runs (descriptive)
R["exposure_by_outcome"] = df.groupby(["corpus", "resolved"])[["stale_share", "unseen_share", "fail_share"]].mean().reset_index().to_dict("records")

# first attempts only: the previous edit in the run did not fail (retries are not independent)
for name, extra in (("classes_first", "corpus, cls"), ("by_model_first", "model, cls"),
                    ("by_target_first", "corpus, path_is_test, cls")):
    where = "NOT retry" + (" AND corpus='sweagent'" if name == "by_model_first" else "")
    rows = c.execute(f"SELECT {extra}, count(*) n, sum(fail::INT) fails FROM coh WHERE {where} GROUP BY {extra} ORDER BY {extra}").fetchall()
    keys = [k.strip() for k in extra.split(",")]
    R[name] = [dict(zip(keys, r[:-2])) | {"n": r[-2], "fails": r[-1], "rate": wilson(r[-1], r[-2])} for r in rows]
rows = c.execute("""SELECT retry, count(*) n, sum(fail::INT) k FROM coh GROUP BY retry""").fetchall()
R["retry_share"] = {str(a): {"n": n, "fails": k} for a, n, k in rows}
rows = c.execute("""SELECT src_kind, cls, count(*) n, sum(fail::INT) fails FROM coh
                    WHERE corpus='openhands' AND NOT retry AND cls IN ('fresh','stale') GROUP BY 1,2 ORDER BY n DESC""").fetchall()
R["src_kind_first"] = [{"src_kind": a, "cls": b, "n": n, "fails": k, "rate": wilson(k, n)} for a, b, n, k in rows]
rows = c.execute("""SELECT stale_via, count(*) n, sum(fail::INT) fails FROM coh
                    WHERE corpus='openhands' AND cls='stale' AND NOT retry GROUP BY 1""").fetchall()
R["stale_via_first"] = [{"via": a, "n": n, "fails": k, "rate": wilson(k, n)} for a, n, k in rows]
# excess failures relative to the fresh first-attempt rate, per corpus
ex = {}
for corpus in ("openhands", "sweagent"):
    base = [r for r in R["classes_first"] if r["corpus"] == corpus and r["cls"] == "fresh"][0]["rate"][0]
    tot = sum(r["n"] for r in R["classes_first"] if r["corpus"] == corpus)
    exc = sum(r["n"] * (r["rate"][0] - base) for r in R["classes_first"] if r["corpus"] == corpus and r["cls"] != "fresh")
    allf = sum(r["fails"] for r in R["classes_first"] if r["corpus"] == corpus)
    ex[corpus] = {"first_attempts": tot, "excess_failures": exc, "share_of_first_attempt_failures": exc / allf}
R["excess"] = ex
# OpenHands calls rejected before the anchor was looked up (old text equal to new text, bad path, other)
PRE = "corpus='openhands' AND err IS NOT NULL AND err NOT IN ('nomatch','multi')"
R["rejected_before_check"] = c.execute(f"""SELECT err, count(*) n, sum((NOT retry)::INT) first_attempts FROM coh
    WHERE {PRE} GROUP BY err ORDER BY n DESC""").df().to_dict("records")
rows = c.execute(f"""SELECT cls, count(*) n, sum(fail::INT) fails FROM coh
    WHERE corpus='openhands' AND NOT retry AND NOT ({PRE}) GROUP BY cls ORDER BY cls""").fetchall()
R["classes_first_checked_only"] = [{"cls": a, "n": n, "fails": k, "rate": wilson(k, n)} for a, n, k in rows]

save("p1_coherence.json", R)
if "-v" in sys.argv:
    import json
    print(json.dumps(R, indent=1, default=str)[:6000])
