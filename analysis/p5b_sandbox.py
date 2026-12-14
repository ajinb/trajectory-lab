"""Paper 5 (pass 2): ownership of deleted files, need behind installs, refined policies."""
from common import OUT, save, fe_lpm
import duckdb, numpy as np
c = duckdb.connect()
c.execute(f"CREATE VIEW t2 AS SELECT * FROM read_parquet('{OUT}/traj2/*.parquet', union_by_name=true)")
R = {}
R["deletes"] = c.execute("""SELECT corpus, sum(del_own) own, sum(del_pre) pre, sum(del_unknown) unk,
   avg((del_own+del_pre+del_unknown>0)::INT) runs_any, avg((del_pre>0)::INT) runs_pre,
   avg(CASE WHEN resolved=1 THEN (del_pre>0)::INT END) resolved_runs_pre
   FROM t2 GROUP BY 1""").df().to_dict("records")
R["installs"] = c.execute("""SELECT corpus, sum(inst_self) self, sum(inst_need) need, sum(inst_unprompted) unprompted,
   avg((inst_self+inst_need+inst_unprompted>0)::INT) runs_any, avg((inst_unprompted>0)::INT) runs_unprompted,
   avg((inst_self>0)::INT) runs_self, avg((inst_need>0)::INT) runs_need,
   avg(CASE WHEN resolved=1 THEN (inst_unprompted>0)::INT END) resolved_runs_unprompted
   FROM t2 GROUP BY 1""").df().to_dict("records")
df = c.execute("SELECT corpus, instance_id, resolved, n_steps, del_pre, del_own, inst_self, inst_need, inst_unprompted FROM t2").df()
pol = {"deny_delete_preexisting": lambda d: d.del_pre > 0,
       "deny_delete_any": lambda d: (d.del_pre + d.del_own) > 0,
       "deny_unprompted_install": lambda d: d.inst_unprompted > 0,
       "deny_any_install": lambda d: (d.inst_self + d.inst_need + d.inst_unprompted) > 0,
       "deny_install_except_self": lambda d: (d.inst_need + d.inst_unprompted) > 0}
R["policies"] = {}
for corpus, d in df.groupby("corpus"):
    d = d.copy(); out = {}
    solv = d.groupby("instance_id").resolved.max()
    for name, f in pol.items():
        v = f(d)
        comp = d[~v].groupby("instance_id").resolved.max().reindex(solv.index).fillna(0)
        lost = int(((solv == 1) & (comp == 0)).sum())
        dd = d.assign(viol=v.astype(int), log_steps=np.log1p(d.n_steps))
        fe = fe_lpm(dd, "resolved", ["viol", "log_steps"]) if v.any() and (~v).any() else None
        out[name] = {"violating_runs": float(v.mean()), "violating_resolved": float(v[d.resolved == 1].mean()),
                     "instances_lost": lost, "lost_share": lost / max(int(solv.sum()), 1),
                     "fe_viol": fe["viol"] if fe else None}
    R["policies"][corpus] = out
# lost instances under no-network: are they instances where every run installs?
save("p5b_sandbox.json", R)
