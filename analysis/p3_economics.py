"""Paper 3: the price of persistence.

Cost model (per action t of a run):
  input chars  I_t = context the model read; output chars O_t = what it generated
  no-cache:  cost_t = p_in * I_t + p_out * O_t
  prefix cache: the prefix I_{t-1} + O_{t-1} is read at p_in * d (d = cache-read multiple);
                the remainder I_t - (I_{t-1}+O_{t-1}) is written at p_in * w (w = cache-write multiple)
Prices are in units of the input-token price; a dollar anchor is applied only for display.
Tokens = chars / 4 (stated assumption).

Tables:
  spend         spend distribution, cost per resolved run, failure tax, top-decile share
  hazard        resolution by run length bucket
  caps          resolve rate, mean cost and net value for step caps x task values x pricing scenario
  optimal_cap   value-maximizing cap per task value and scenario
  restart       cap-and-restart Monte Carlo vs continuation, per instance (empirical run pools)
"""
from __future__ import annotations

import numpy as np

from common import CPT, con, save

c = con()
df = c.execute("SELECT corpus, traj_id, instance_id, model, resolved, submitted, n_steps, in_chars, out_chars FROM traj WHERE n_steps>0").df()

SCEN = {  # name: (out multiple, cache-read multiple d, cache-write multiple w, cached?)
    "no_cache": (5.0, None, None),
    "prefix_cache": (5.0, 0.10, 1.25),
}
ANCHOR_USD_PER_MTOK_IN = 3.0   # display anchor only; every conclusion is in input-price units


def step_costs(I, O, scen):
    om, d, w = SCEN[scen]
    I = np.asarray(I, float) / CPT
    O = np.asarray(O, float) / CPT
    if d is None:
        return I + om * O
    prev = np.concatenate([[0.0], I[:-1] + O[:-1]])
    prev = np.minimum(prev, I)
    return prev * d + (I - prev) * w + om * O


R = {}
for scen in SCEN:
    df[f"cum_{scen}"] = [np.cumsum(step_costs(i, o, scen)) for i, o in zip(df.in_chars, df.out_chars)]
    df[f"cost_{scen}"] = [x[-1] for x in df[f"cum_{scen}"]]

usd = lambda units: units * ANCHOR_USD_PER_MTOK_IN / 1e6

spend = {}
for corpus, d in df.groupby("corpus"):
    s = {}
    for scen in SCEN:
        cost = d[f"cost_{scen}"].to_numpy()
        tot = cost.sum()
        srt = np.sort(cost)[::-1]
        s[scen] = {
            "mean_cost_usd": usd(cost.mean()), "median_cost_usd": usd(np.median(cost)),
            "cost_per_resolved_usd": usd(tot / max(d.resolved.sum(), 1)),
            "failure_tax": float(cost[d.resolved.to_numpy() == 0].sum() / tot),
            "top_decile_share": float(srt[: max(1, len(srt) // 10)].sum() / tot),
            "mean_cost_resolved_usd": usd(cost[d.resolved.to_numpy() == 1].mean()),
            "mean_cost_unresolved_usd": usd(cost[d.resolved.to_numpy() == 0].mean()),
        }
    s["runs"] = int(len(d))
    s["resolve_rate"] = float(d.resolved.mean())
    s["submit_rate"] = float(d.submitted.mean())
    s["cache_saving"] = float(1 - d["cost_prefix_cache"].sum() / d["cost_no_cache"].sum())
    s["mean_input_tokens_per_run"] = float(np.mean([np.sum(x) for x in d.in_chars]) / CPT)
    s["mean_output_tokens_per_run"] = float(np.mean([np.sum(x) for x in d.out_chars]) / CPT)
    spend[corpus] = s
R["spend"] = spend

# resolution by run length
R["hazard"] = {}
for corpus, d in df.groupby("corpus"):
    edges = [0, 10, 20, 30, 40, 50, 60, 70, 80, 100, 150, 1000]
    d = d.assign(b=np.digitize(d.n_steps, edges, right=True))
    rows = []
    for b, g in d.groupby("b"):
        rows.append({"steps": f"{edges[b-1]+1}-{edges[b]}", "runs": int(len(g)),
                     "share": float(len(g) / len(d)), "resolve_rate": float(g.resolved.mean()),
                     "submit_rate": float(g.submitted.mean())})
    R["hazard"][corpus] = rows

VALUES = [0.0, 1e4, 3e4, 1e5, 3e5, 1e6, 3e6, 1e7]   # task value in input-token-price units (1e6 = $3 at the anchor)


def cap_eval(d, cap, scen):
    n = d.n_steps.to_numpy()
    cum = d[f"cum_{scen}"]
    cost = np.array([x[min(cap, len(x)) - 1] for x in cum])
    ok = (n <= cap) & (d.resolved.to_numpy() == 1)
    return ok.mean(), cost.mean()


caps_out, opt = {}, {}
for corpus, d in df.groupby("corpus"):
    maxn = int(d.n_steps.max())
    grid = sorted(set([5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 125, 150, 200, 300, maxn]))
    grid = [g for g in grid if g <= maxn]
    caps_out[corpus], opt[corpus] = {}, {}
    for scen in SCEN:
        rows = []
        for cap in grid:
            pr, cost = cap_eval(d, cap, scen)
            rows.append({"cap": cap, "resolve_rate": float(pr), "mean_cost_usd": usd(cost),
                         "cost_per_resolved_usd": usd(cost / pr) if pr else None,
                         "_cost_units": float(cost)})
        caps_out[corpus][scen] = rows
        o = []
        for V in VALUES:
            nets = [(r["resolve_rate"] * V - r["_cost_units"], r["cap"], r["resolve_rate"]) for r in rows]
            best = max(nets)
            uncapped = [x for x in nets if x[1] == maxn][0]
            o.append({"value_usd": usd(V), "best_cap": best[1], "best_net_usd": usd(best[0]),
                      "best_resolve_rate": best[2], "uncapped_net_usd": usd(uncapped[0]),
                      "gain_vs_uncapped_usd": usd(best[0] - uncapped[0])})
        opt[corpus][scen] = o
R["caps"] = caps_out
R["optimal_cap"] = opt

# cap-and-restart: per instance, draw runs (with replacement) from that instance's pool
rng = np.random.default_rng(20261214)
restart = {}
for corpus, d in df.groupby("corpus"):
    pools = {k: g for k, g in d.groupby("instance_id") if len(g) >= 5}
    keys = list(pools)
    out = {}
    for scen in ("prefix_cache",):
        for cap in (20, 30, 50, 75, 100, 10_000):
            for kmax in (1, 2, 3):
                res, cost = [], []
                for inst in keys:
                    g = pools[inst]
                    n = g.n_steps.to_numpy(); r = g.resolved.to_numpy(); sub = g.submitted.to_numpy()
                    cums = g[f"cum_{scen}"].to_list()
                    for _ in range(4):
                        spent, solved = 0.0, 0
                        for k in range(kmax):
                            j = rng.integers(len(g))
                            spent += cums[j][min(cap, n[j]) - 1]
                            if n[j] <= cap and sub[j]:
                                solved = int(r[j])
                                break   # a submitted patch ends the attempt sequence; correctness is unobservable
                        res.append(solved); cost.append(spent)
                out[f"cap{cap}_k{kmax}"] = {"resolve_rate": float(np.mean(res)), "mean_cost_usd": usd(np.mean(cost)),
                                            "_cost_units": float(np.mean(cost)), "instances": len(keys)}
    restart[corpus] = out
R["restart"] = restart

save("p3_economics.json", R)
