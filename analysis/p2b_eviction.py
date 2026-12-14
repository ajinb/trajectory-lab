"""Paper 2 (pass 2): eviction with always-visible latest observation; utilization."""
from common import OUT, save
import duckdb
c = duckdb.connect()
c.execute(f"CREATE VIEW t2 AS SELECT * FROM read_parquet('{OUT}/traj2/*.parquet', union_by_name=true)")
c.execute(f"CREATE VIEW o2 AS SELECT * FROM read_parquet('{OUT}/obs2/*.parquet', union_by_name=true)")
cols = [r[0] for r in c.execute("DESCRIBE t2").fetchall() if r[0].startswith("miss2:")]
keys = [x[6:] for x in cols]
R = {}
q = "SELECT corpus, sum(far_refs) far, sum(near_refs) near, " + ", ".join(f'sum("miss2:{k}") AS "{k}"' for k in keys) + " FROM t2 GROUP BY corpus"
R["sims"] = {}
for r in c.execute(q).df().to_dict("records"):
    R["sims"][r["corpus"]] = {"far_refs": r["far"], "near_refs": r["near"], "far_share": r["far"] / (r["far"] + r["near"]),
                              "miss_ratio_far": {k: r[k] / r["far"] for k in keys}}
c.execute("CREATE TEMP TABLE half AS SELECT DISTINCT instance_id, (hash(instance_id) % 2) h FROM t2")
budgets = sorted({k.split("@")[1] for k in keys if k.startswith("lru@")}, key=int)
adm = sorted({k.split("@")[0] for k in keys if k.startswith("lru+")})
halves = []
for h in (0, 1):
    q = "SELECT corpus, sum(far_refs) far, " + ", ".join(f'sum("miss2:{k}") AS "{k}"' for k in keys) + f" FROM t2 JOIN half USING(instance_id) WHERE h={h} GROUP BY corpus"
    halves.append({r["corpus"]: r for r in c.execute(q).df().to_dict("records")})
sel = {}
for corpus in halves[0]:
    sel[corpus] = {}
    for B in budgets:
        A, Bh = halves[0][corpus], halves[1][corpus]
        cand = {n: A[f"{n}@{B}"] / A["far"] for n in adm}
        best = min(cand, key=cand.get)
        f = lambda k: Bh[k] / Bh["far"]
        lru, bel, ad = f(f"lru@{B}"), f(f"belady@{B}"), f(f"{best}@{B}")
        sel[corpus][B] = {"chosen": best, "A": cand, "B_fifo": f(f"fifo@{B}"), "B_lru": lru, "B_adm": ad, "B_belady": bel,
                          "gap_closed": (lru - ad) / (lru - bel) if lru > bel else None}
R["admission"] = sel
R["util_kind"] = c.execute("""
  SELECT corpus, kind, count(*) n, sum(chars) ch, sum(held) held, sum(used) used, sum(used)/nullif(sum(held),0) tok_util,
         sum(lines_used)/nullif(sum(CASE WHEN lines_used IS NOT NULL THEN lines END),0) line_util,
         avg((used=0)::INT) zero_use
  FROM o2 WHERE held>0 GROUP BY 1,2 ORDER BY 1, ch DESC""").df().to_dict("records")
R["util_total"] = c.execute("""
  SELECT corpus, sum(used)/sum(held) tok_util,
         sum(lines_used)/sum(CASE WHEN lines_used IS NOT NULL THEN lines END) line_util,
         sum(CASE WHEN lines_used IS NOT NULL THEN chars * (1 - lines_used/nullif(lines,0)) END)/sum(CASE WHEN lines_used IS NOT NULL THEN chars END) unused_line_char_share
  FROM o2 WHERE held>0 GROUP BY 1""").df().to_dict("records")
save("p2b_eviction.json", R)
