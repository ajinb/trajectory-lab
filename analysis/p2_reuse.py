"""Paper 2: observation reuse and context-eviction bounds.

Tables:
  obs_by_kind   per corpus x observation kind: count, char share, dead-on-arrival rate, reuse distance
  reuse_dist    quantiles of first-reuse distance and reference span
  sims          miss ratio per policy x budget (FIFO, LRU, clairvoyant, LRU+admission, last-N masking)
  admission     admission rule chosen on half A of instances, evaluated on half B
"""
from __future__ import annotations

import hashlib

from common import con, save

c = con()
R = {}

R["obs_totals"] = c.execute("""
  SELECT corpus, count(*) n_obs, sum(chars) chars, avg((nrefs=0)::INT) doa_rate,
         sum(CASE WHEN nrefs=0 THEN chars ELSE 0 END)/sum(chars) doa_char_share,
         avg(nrefs) mean_refs
  FROM obs GROUP BY corpus""").df().to_dict("records")

R["obs_by_kind"] = c.execute("""
  WITH k AS (SELECT corpus, kind, count(*) n, sum(chars) ch, avg((nrefs=0)::INT) doa,
                    median(chars) med_chars, median(first_dist) med_first, quantile_cont(first_dist, 0.9) p90_first,
                    avg(nrefs) mean_refs
             FROM obs GROUP BY corpus, kind)
  SELECT k.*, ch / sum(ch) OVER (PARTITION BY corpus) char_share FROM k ORDER BY corpus, ch DESC""").df().to_dict("records")

R["reuse_dist"] = c.execute("""
  SELECT corpus,
    quantile_cont(first_dist, [0.25,0.5,0.75,0.9,0.99]) first_q,
    quantile_cont(span, [0.25,0.5,0.75,0.9,0.99]) span_q,
    avg((first_dist=1)::INT) next_step_share
  FROM obs WHERE nrefs>0 GROUP BY corpus""").df().to_dict("records")

# size vs reuse: is a big observation more or less likely to be reused?
R["size_buckets"] = c.execute("""
  SELECT corpus, CASE WHEN chars<500 THEN 'a <500' WHEN chars<2000 THEN 'b 500-2k' WHEN chars<8000 THEN 'c 2k-8k'
                      WHEN chars<32000 THEN 'd 8k-32k' ELSE 'e >32k' END bucket,
         count(*) n, avg((nrefs=0)::INT) doa, sum(chars) ch
  FROM obs GROUP BY 1,2 ORDER BY 1,2""").df().to_dict("records")

cols = [r[0] for r in c.execute("DESCRIBE traj").fetchall()]
miss_cols = [x for x in cols if x.startswith("miss:")]
keys = [x[5:] for x in miss_cols]

def agg(where: str = "TRUE"):
    sel = ", ".join(f'sum("miss:{k}") AS "m:{k}", sum("missstep:{k}") AS "s:{k}", avg("ret:{k}") AS "r:{k}"' for k in keys)
    q = f"SELECT corpus, sum(sim_refs) refs, sum(n_steps) steps, {sel} FROM traj WHERE {where} GROUP BY corpus"
    out = {}
    for row in c.execute(q).df().to_dict("records"):
        d = {}
        for k in keys:
            d[k] = {"miss_ratio": row[f"m:{k}"] / row["refs"], "miss_step_ratio": row[f"s:{k}"] / row["steps"],
                    "mean_retained_chars": row[f"r:{k}"]}
        out[row["corpus"]] = {"refs": row["refs"], "steps": row["steps"], "policies": d}
    return out

R["sims"] = agg()

# admission rule: select on instance half A, evaluate on half B
c.execute("CREATE TEMP TABLE half AS SELECT DISTINCT instance_id, (hash(instance_id) % 2) h FROM traj")
c.execute("CREATE TEMP VIEW trajh AS SELECT t.*, h.h FROM traj t JOIN half h USING (instance_id)")
budgets = sorted({k.split("@")[1] for k in keys if k.startswith("lru@")}, key=int)
adm_names = sorted({k.split("@")[0] for k in keys if k.startswith("lru+")})
sel = []
for half in (0, 1):
    q = "SELECT corpus, sum(sim_refs) refs, " + ", ".join(f'sum("miss:{k}") AS "{k}"' for k in keys) + f" FROM trajh WHERE h={half} GROUP BY corpus"
    sel.append({r["corpus"]: r for r in c.execute(q).df().to_dict("records")})
adm = {}
for corpus in sel[0]:
    adm[corpus] = {}
    for B in budgets:
        A, Bh = sel[0][corpus], sel[1][corpus]
        cand = {n: A[f"{n}@{B}"] / A["refs"] for n in adm_names}
        best = min(cand, key=cand.get)
        lru_b = Bh[f"lru@{B}"] / Bh["refs"]
        bel_b = Bh[f"belady@{B}"] / Bh["refs"]
        fifo_b = Bh[f"fifo@{B}"] / Bh["refs"]
        best_b = Bh[f"{best}@{B}"] / Bh["refs"]
        adm[corpus][B] = {"chosen_on_A": best, "candidates_A": cand, "B_fifo": fifo_b, "B_lru": lru_b,
                          "B_admission": best_b, "B_clairvoyant": bel_b,
                          "gap_closed": (lru_b - best_b) / (lru_b - bel_b) if lru_b > bel_b else None}
R["admission"] = adm

# resolved vs unresolved: are misses more frequent in failed runs (descriptive)?
R["by_outcome"] = {}
for res in (0, 1):
    R["by_outcome"][res] = {cp: {k: v["miss_ratio"] for k, v in d["policies"].items() if k in ("lru@128000", "belady@128000", "lastn@10", "fifo@128000")}
                            for cp, d in agg(f"resolved={res}").items()}

save("p2_reuse.json", R)
