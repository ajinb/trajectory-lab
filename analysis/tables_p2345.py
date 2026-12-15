"""Emit the markdown tables of papers 2-5 from results/*.json (no hand-copied numbers)."""
import json, pathlib
R = pathlib.Path(__file__).resolve().parent.parent / "results"
J = lambda f: json.load(open(R / f))
pc = lambda x, d=1: "—" if x is None else f"{100*x:.{d}f}%"
num = lambda x: f"{int(round(x)):,}"
usd = lambda x, d=2: "—" if x is None else f"${x:,.{d}f}"
NAME = {"openhands": "OpenHands", "sweagent": "SWE-agent"}
out = {}

# ---------------- paper 2
a, b = J("p2_reuse.json"), J("p2b_eviction.json")
L = ["| Corpus | Observations | Characters | Never referenced (count) | Never referenced (chars) | Mean later references |", "|---|---:|---:|---:|---:|---:|"]
for r in a["obs_totals"]:
    L.append(f"| {NAME[r['corpus']]} | {num(r['n_obs'])} | {r['chars']/1e9:.2f} B | {pc(r['doa_rate'])} | {pc(r['doa_char_share'])} | {r['mean_refs']:.2f} |")
out["p2_t1"] = L
ut = {(r["corpus"], r["kind"]): r for r in b["util_kind"]}
L = ["| Corpus | Observation kind | Share of chars | Never referenced | Identifier utilization | Line utilization | Median chars |", "|---|---|---:|---:|---:|---:|---:|"]
for r in a["obs_by_kind"]:
    if r["char_share"] < 0.01: continue
    u = ut.get((r["corpus"], r["kind"]), {})
    L.append(f"| {NAME[r['corpus']]} | `{r['kind']}` | {pc(r['char_share'])} | {pc(r['doa'])} | {pc(u.get('tok_util'))} | {pc(u.get('line_util'))} | {num(r['med_chars'])} |")
out["p2_t2"] = L
L = ["| Corpus | Identifier utilization | Line utilization | Chars in never-used lines |", "|---|---:|---:|---:|"]
for r in b["util_total"]:
    L.append(f"| {NAME[r['corpus']]} | {pc(r['tok_util'])} | {pc(r['line_util'])} | {pc(r['unused_line_char_share'])} |")
out["p2_t2b"] = L
L = ["| Corpus | References at distance 1 | Far references (≥2) | Far share | First-use distance p50 / p75 / p90 / p99 | Use span p50 / p75 / p90 / p99 |", "|---|---:|---:|---:|---|---|"]
rd = {r["corpus"]: r for r in a["reuse_dist"]}
for c, s in b["sims"].items():
    q, sp = rd[c]["first_q"], rd[c]["span_q"]
    L.append(f"| {NAME[c]} | {num(s['near_refs'])} | {num(s['far_refs'])} | {pc(s['far_share'])} | {' / '.join(str(int(x)) for x in q[1:])} | {' / '.join(str(int(x)) for x in sp[1:])} |")
out["p2_t3"] = L
pol = [("fifo", "FIFO"), ("lru", "LRU"), ("belady", "Clairvoyant (furthest next use)"),
       ("lru+transient_test", "LRU, tests transient"), ("lru+transient_large", "LRU, >8k chars transient"),
       ("lru+transient_test_or_large", "LRU, tests or >8k transient"), ("lru+transient_exec", "LRU, executions transient"),
       ("lru+transient_inspect", "LRU, shell inspection transient")]
L = ["| Policy | OH 32k | OH 128k | OH 512k | SA 32k | SA 128k | SA 512k |", "|---|---:|---:|---:|---:|---:|---:|"]
for k, nm in pol:
    row = [pc(b["sims"][c]["miss_ratio_far"][f"{k}@{B}"]) for c in ("openhands", "sweagent") for B in (32000, 128000, 512000)]
    L.append(f"| {nm} | " + " | ".join(row) + " |")
for N in (1, 3, 10):
    row = [pc(b["sims"][c]["miss_ratio_far"][f"lastn@{N}"]) for c in ("openhands", "sweagent")]
    L.append(f"| Last-{N} observations (masking) | {row[0]} | {row[0]} | {row[0]} | {row[1]} | {row[1]} | {row[1]} |")
out["p2_t4"] = L
L = ["| Corpus | Budget | Rule chosen on half A | FIFO (B) | LRU (B) | Chosen rule (B) | Clairvoyant (B) | Share of LRU–clairvoyant gap closed |", "|---|---:|---|---:|---:|---:|---:|---:|"]
for c, d in b["admission"].items():
    for B, v in d.items():
        g = v["gap_closed"]
        L.append(f"| {NAME[c]} | {int(B)//1000}k | {v['chosen'].replace('lru+','')} | {pc(v['B_fifo'])} | {pc(v['B_lru'])} | {pc(v['B_adm'])} | {pc(v['B_belady'])} | {'—' if g is None else pc(g, 0)} |")
out["p2_t5"] = L
L = ["| Corpus | Size | Observations | Never referenced | Chars |", "|---|---|---:|---:|---:|"]
for r in a["size_buckets"]:
    L.append(f"| {NAME[r['corpus']]} | {r['bucket'][2:]} | {num(r['n'])} | {pc(r['doa'])} | {r['ch']/1e9:.2f} B |")
out["p2_t6"] = L

# ---------------- paper 3
e = J("p3_economics.json")
L = ["| Corpus | Runs | Resolved | Mean input tokens / run | Mean output tokens / run | Mean cost / run (no cache) | Mean cost / run (prefix cache) | Cost per resolved (no cache) | Cost per resolved (prefix cache) | Failure tax | Cache saving |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
for c, s in e["spend"].items():
    L.append(f"| {NAME[c]} | {num(s['runs'])} | {pc(s['resolve_rate'])} | {num(s['mean_input_tokens_per_run'])} | {num(s['mean_output_tokens_per_run'])} | {usd(s['no_cache']['mean_cost_usd'])} | {usd(s['prefix_cache']['mean_cost_usd'])} | {usd(s['no_cache']['cost_per_resolved_usd'])} | {usd(s['prefix_cache']['cost_per_resolved_usd'])} | {pc(s['prefix_cache']['failure_tax'])} | {pc(s['cache_saving'])} |")
out["p3_t1"] = L
L = ["| Corpus | Mean cost, resolved run | Mean cost, unresolved run | Ratio | Top-decile share of spend |", "|---|---:|---:|---:|---:|"]
for c, s in e["spend"].items():
    p = s["prefix_cache"]
    L.append(f"| {NAME[c]} | {usd(p['mean_cost_resolved_usd'],3)} | {usd(p['mean_cost_unresolved_usd'],3)} | {p['mean_cost_unresolved_usd']/p['mean_cost_resolved_usd']:.2f}× | {pc(p['top_decile_share'])} |")
out["p3_t1b"] = L
L = ["| Corpus | Run length (steps) | Share of runs | Resolve rate | Submit rate |", "|---|---|---:|---:|---:|"]
for c, rows in e["hazard"].items():
    for r in rows:
        if r["runs"] < 50: continue
        L.append(f"| {NAME[c]} | {r['steps']} | {pc(r['share'])} | {pc(r['resolve_rate'])} | {pc(r['submit_rate'])} |")
out["p3_t2"] = L
L = ["| Cap (steps) | OH resolve | OH mean cost | OH cost / resolved | SA resolve | SA mean cost | SA cost / resolved |", "|---:|---:|---:|---:|---:|---:|---:|"]
oc = {r["cap"]: r for r in e["caps"]["openhands"]["prefix_cache"]}
sc = {r["cap"]: r for r in e["caps"]["sweagent"]["prefix_cache"]}
for cap in (10, 15, 20, 30, 40, 50, 60, 80, 100, 200):
    o, s = oc.get(cap), sc.get(cap)
    f = lambda r: (pc(r["resolve_rate"]), usd(r["mean_cost_usd"], 3), usd(r["cost_per_resolved_usd"])) if r else ("—",) * 3
    if cap == 100 and o is None: pass
    L.append(f"| {cap} | " + " | ".join(f(o) + f(s)) + " |")
out["p3_t3"] = L
L = ["| Value of a resolved issue | OH best cap | OH net / run at best cap | OH net / run uncapped | SA best cap | SA net / run at best cap | SA net / run uncapped |", "|---:|---:|---:|---:|---:|---:|---:|"]
oo, so = e["optimal_cap"]["openhands"]["prefix_cache"], e["optimal_cap"]["sweagent"]["prefix_cache"]
for x, y in zip(oo, so):
    L.append(f"| {usd(x['value_usd'])} | {x['best_cap']} | {usd(x['best_net_usd'],3)} | {usd(x['uncapped_net_usd'],3)} | {y['best_cap']} | {usd(y['best_net_usd'],3)} | {usd(y['uncapped_net_usd'],3)} |")
out["p3_t4"] = L
L = ["| Policy | OH resolve (instance-weighted) | OH mean cost / instance | SA resolve (instance-weighted) | SA mean cost / instance |", "|---|---:|---:|---:|---:|"]
for k in ("cap10000_k1", "cap10000_k2", "cap100_k1", "cap75_k2", "cap75_k3", "cap50_k2", "cap50_k3", "cap30_k2", "cap30_k3", "cap20_k1", "cap20_k2", "cap20_k3"):
    o, s = e["restart"]["openhands"][k], e["restart"]["sweagent"][k]
    cap, kk = k[3:].split("_k")
    nm = ("uncapped" if cap == "10000" else f"cap {cap}") + f", up to {kk} attempt{'s' if kk!='1' else ''}"
    L.append(f"| {nm} | {pc(o['resolve_rate'])} | {usd(o['mean_cost_usd'],3)} | {pc(s['resolve_rate'])} | {usd(s['mean_cost_usd'],3)} |")
out["p3_t5"] = L

# ---------------- paper 4
p = J("p4_slices.json")
L = ["| Corpus | Mutating actions | Unwitnessed | Direct slice: actions p50 / p90 | Direct slice chars p50 / p90 | Closure chars p50 / p90 | Prefix chars p50 / p90 | Median direct / prefix | Median closure / prefix |", "|---|---:|---:|---|---|---|---|---:|---:|"]
for r in p["totals"]:
    L.append(f"| {NAME[r['corpus']]} | {num(r['actions'])} | {pc(r['unwitnessed'])} | {int(r['n_direct_q'][0])} / {int(r['n_direct_q'][1])} | {num(r['chars_direct_q'][0])} / {num(r['chars_direct_q'][1])} | {num(r['chars_closure_q'][0])} / {num(r['chars_closure_q'][1])} | {num(r['chars_prefix_q'][0])} / {num(r['chars_prefix_q'][1])} | {pc(r['med_direct_ratio'])} | {pc(r['med_closure_ratio'])} |")
out["p4_t1"] = L
L = ["| Corpus | Action | In final patch | Test path | n | Unwitnessed | Median direct-slice chars |", "|---|---|---|---|---:|---:|---:|"]
for r in p["by_kind"]:
    if r["n"] < 5000: continue
    L.append(f"| {NAME[r['corpus']]} | {r['akind']} | {'yes' if r['in_patch'] else 'no'} | {'yes' if r['path_is_test'] else 'no'} | {num(r['n'])} | {pc(r['unwitnessed'])} | {num(r["med_direct"])} |")
out["p4_t2"] = L
L = ["| Corpus | Action in final patch | Oldest evidence age p25 / p50 / p75 / p90 (steps) | Older than 5 | Older than 10 | Older than 20 | Older than 40 |", "|---|---|---|---:|---:|---:|---:|"]
for r in p["depth"]:
    L.append(f"| {NAME[r['corpus']]} | {'yes' if r['in_patch'] else 'no'} | {' / '.join(str(int(x)) for x in r['age_max_q'])} | {pc(r['beyond5'])} | {pc(r['beyond10'])} | {pc(r['beyond20'])} | {pc(r['beyond40'])} |")
out["p4_t3"] = L
L = ["| Corpus | Runs with a patch | Median patch mutations | Median slice tokens | Median trace tokens | Median slice / trace | p90 slice / trace |", "|---|---:|---:|---:|---:|---:|---:|"]
for c, w in p["workload"].items():
    L.append(f"| {NAME[c]} | {num(w['runs'])} | {w['median_patch_mutations']:.0f} | {num(w['median_slice_tokens'])} | {num(w['median_trace_tokens'])} | {pc(w['median_ratio'])} | {pc(w['p90_ratio'])} |")
out["p4_t4"] = L
L = ["| Corpus | Runs | Instances (informative) | β unwitnessed in-patch share | SE | z | Mean share, resolved | Mean share, unresolved |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
for c, f in p["fe"].items():
    u = f["unw_patch"]
    L.append(f"| {NAME[c]} | {num(f['_n'])} | {num(f['_groups'])} ({num(f['_informative_groups'])}) | {u['beta']:+.3f} | {u['se']:.3f} | {u['z']:.1f} | {pc(f['mean_unw_patch_resolved'])} | {pc(f['mean_unw_patch_unresolved'])} |")
out["p4_t5"] = L

# ---------------- paper 5
s, s2 = J("p5_sandbox.json"), J("p5b_sandbox.json")
CAT = ["net_pkg_install", "net_fetch", "net_python_http", "delete", "delete_recursive", "git_history", "privilege", "env_mutation", "process_control", "system_path_write"]
L = ["| Capability used | OH runs | OH resolved runs | SA runs | SA resolved runs |", "|---|---:|---:|---:|---:|"]
pv = {c: {r["category"]: r for r in rows} for c, rows in s["prevalence"].items()}
for k in CAT:
    o, w = pv["openhands"].get(k), pv["sweagent"].get(k)
    g = lambda r, f: pc(r[f], 2) if r else "—"
    L.append(f"| `{k}` | {g(o,'runs_share')} | {g(o,'resolved_runs_share')} | {g(w,'runs_share')} | {g(w,'resolved_runs_share')} |")
out["p5_t1"] = L
NP = {"no_network": "Deny network", "no_package_install": "Deny package install", "no_delete": "Deny delete",
      "no_recursive_delete": "Deny recursive delete", "no_git_mutation": "Deny git history rewrite",
      "no_privilege_or_system_write": "Deny privilege / system paths", "strict": "Strict (all but delete)"}
L = ["| Corpus | Policy | Runs violating | Resolved runs violating | Median first-violation position | Solvable instances lost | FE β (SE) |", "|---|---|---:|---:|---:|---:|---|"]
for c in ("openhands", "sweagent"):
    for k, nm in NP.items():
        r = s["policies"][c].get(k)
        if not r: continue
        f = s["fe"][c][k]["viol"]
        L.append(f"| {NAME[c]} | {nm} | {pc(r['violating_runs'])} | {pc(r['violating_resolved_runs'])} | {r['median_first_violation_position']:.2f} | {r['instances_lost']} ({pc(r['instances_lost_share_of_solvable'])}) | {f['beta']:+.3f} ({f['se']:.3f}) |")
out["p5_t2"] = L
L = ["| Corpus | Deletes of agent-created files | Deletes of pre-existing files | Unknown | Runs deleting anything | Runs deleting a pre-existing file |", "|---|---:|---:|---:|---:|---:|"]
for r in s2["deletes"]:
    L.append(f"| {NAME[r['corpus']]} | {num(r['own'])} | {num(r['pre'])} | {num(r['unk'])} | {pc(r['runs_any'])} | {pc(r['runs_pre'])} |")
out["p5_t3"] = L
L = ["| Corpus | Installs of the repository itself | Installs after a missing-module error | Unprompted installs | Runs installing anything | Runs with an unprompted install |", "|---|---:|---:|---:|---:|---:|"]
for r in s2["installs"]:
    L.append(f"| {NAME[r['corpus']]} | {num(r['self'])} | {num(r['need'])} | {num(r['unprompted'])} | {pc(r['runs_any'])} | {pc(r['runs_unprompted'])} |")
out["p5_t4"] = L
NP2 = {"deny_delete_any": "Deny any delete", "deny_delete_preexisting": "Deny deleting pre-existing files",
       "deny_any_install": "Deny any install", "deny_install_except_self": "Deny installs except the repository itself",
       "deny_unprompted_install": "Deny unprompted installs only"}
L = ["| Corpus | Policy | Runs violating | Resolved runs violating | Solvable instances lost | FE β (SE) |", "|---|---|---:|---:|---:|---|"]
for c in ("openhands", "sweagent"):
    for k, nm in NP2.items():
        r = s2["policies"][c][k]; f = r["fe_viol"]
        L.append(f"| {NAME[c]} | {nm} | {pc(r['violating_runs'])} | {pc(r['violating_resolved'])} | {r['instances_lost']} ({pc(r['lost_share'])}) | {f['beta']:+.3f} ({f['se']:.3f}) |")
out["p5_t5"] = L

# ---------------- revision v1.1 diagnostics (analysis/rev1_diagnostics.py)
v = J("rev1_diagnostics.json")
ci = lambda r: f"{pc(r['rate'])} [{100*r['lo']:.1f}, {100*r['hi']:.1f}] (n={num(r['n'])})"
mt = {(r["model"], r["cls"], r["path_is_test"]): r for r in v["p1"]["model_target"]}
L = ["| Model | Target | Fresh | Stale, shifted | Stale, unshifted | Blind |", "|---|---|---|---|---|---|"]
for m, nm in (("swe-agent-llama-8b", "Llama 8B"), ("swe-agent-llama-70b", "Llama 70B"), ("swe-agent-llama-405b", "Llama 405B")):
    for test, tn in ((False, "source"), (True, "scratch")):
        cells = [mt.get((m, k, test)) for k in ("fresh", "stale_shifted", "stale_unshifted", "blind")]
        L.append(f"| {nm} | {tn} | " + " | ".join(ci(x) if x else "—" for x in cells) + " |")
out["p1_model_target"] = L
CL = {"fresh": "Fresh", "stale_shifted": "Stale, shifted", "stale_unshifted": "Stale, unshifted", "partial": "Partly seen", "blind": "Blind"}
L = ["| Class | First attempts | Failure | Fails and repeats a line just outside the range | Fails and reasoning names another file | Fails with neither sign |", "|---|---:|---:|---:|---:|---:|"]
lint = {(r["path_is_test"], r["cls"]): r for r in v["p1"]["lint"]}
for k, nm in CL.items():
    r = lint[(False, k)]
    L.append(f"| {nm} | {num(r['n'])} | {pc(r['fail'])} | {pc(r['fail_misaligned'])} | {pc(r['fail_other_file'])} | {pc(r['fail_without_signature'])} |")
out["p1_lint"] = L
PN = {"step": "LRU, evict every step", "75": "LRU, compact to 75% of budget", "50": "LRU, compact to 50% of budget"}
bt = {(r["corpus"], r["budget"], r["policy"]): r for r in v["p2"]["batched"]}
L = ["| Budget | Policy | OH miss ratio | OH evictions / run | OH re-read uncached | SA miss ratio | SA evictions / run | SA re-read uncached |", "|---:|---|---:|---:|---:|---:|---:|---:|"]
for B in (32000, 128000):
    for k, nm in PN.items():
        o, w = bt[("openhands", B, k)], bt[("sweagent", B, k)]
        L.append(f"| {B//1000}k | {nm} | {pc(o['miss'])} | {o['events_per_run']:.1f} | {pc(o['reprefill_share'])} | {pc(w['miss'])} | {w['events_per_run']:.1f} | {pc(w['reprefill_share'])} |")
out["p2_batched"] = L
L = ["| Corpus | Runs | Run-weighted | Instance-weighted | Instances with 5–20 runs | Instances with more than 20 runs |", "|---|---:|---:|---:|---:|---:|"]
for k, r in v["p3"]["weighting"].items():
    L.append(f"| {NAME[k]} | {num(r['runs_ge5'])} | {pc(r['run_weighted_ge5'])} | {pc(r['instance_weighted_ge5'])} | {pc(r['rate_instances_5_20_runs'])} ({num(r['n_5_20'])}) | {pc(r['rate_instances_over_20_runs'])} ({num(r['n_over_20'])}) |")
out["p3_weighting"] = L
L = ["| Corpus | Runs with a patch | Median patch mutations | Median trace tokens | Median slice tokens | Slice / trace, median | Slice / trace, p90 | Closure / trace, median |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
for r in v["p4"]["dedup"]:
    L.append(f"| {NAME[r['corpus']]} | {num(r['runs'])} | {p['workload'][r['corpus']]['median_patch_mutations']:.0f} | {num(r['med_trace_tokens'])} | {num(r['med_tokens'])} | {pc(r['med_ratio'])} | {pc(r['p90_ratio'])} | {pc(r['med_closure_ratio'])} |")
out["p4_dedup"] = L
L = ["| Corpus | Policy | Runs denied | Resolved runs denied | Solvable instances lost |", "|---|---|---:|---:|---:|"]
for k in ("openhands", "sweagent"):
    for q, nm in (("any_delete", "Deny any delete"), ("any_delete_midrun", "Deny any delete, cleanup set aside"), ("preexisting", "Deny deleting pre-existing files"), ("preexisting_midrun", "Deny deleting pre-existing files, cleanup set aside")):
        r = v["p5"]["policies"][k][q]
        L.append(f"| {NAME[k]} | {nm} | {pc(r['violating_runs'])} | {pc(r['violating_resolved'])} | {r['lost']} ({pc(r['lost_share'])}) |")
out["p5_cleanup"] = L

with open(R.parent / "paper" / "tables_p2345.md", "w") as fh:
    for k, v in out.items():
        fh.write(f"### {k}\n\n" + "\n".join(v) + "\n\n")
print("ok")
