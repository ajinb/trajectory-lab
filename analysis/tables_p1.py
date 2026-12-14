"""Emit the markdown tables of paper 1 from results/p1_coherence.json."""
import json, os
R = json.load(open(os.path.join(os.path.dirname(__file__), "..", "results", "p1_coherence.json")))
pct = lambda r: f"{r[0]*100:.1f}% [{r[1]*100:.1f}, {r[2]*100:.1f}]"
num = lambda n: f"{int(n):,}"
out = []
C = {r["corpus"]: r for r in R["corpus"]}
out.append("TABLE corpora")
out.append("| | OpenHands | SWE-agent |\n|---|---|---|")
out.append(f"| Runs | {num(C['openhands']['runs'])} | {num(C['sweagent']['runs'])} |")
out.append(f"| Task instances | {num(C['openhands']['instances'])} | {num(C['sweagent']['instances'])} |")
out.append(f"| Models | 1 | 3 |")
out.append(f"| Resolved runs | {C['openhands']['resolved_rate']*100:.1f}% | {C['sweagent']['resolved_rate']*100:.1f}% |")
out.append(f"| Median actions per run | {C['openhands']['median_steps']:.0f} | {C['sweagent']['median_steps']:.0f} |")
first = {(r["corpus"], r["cls"]): r for r in R["classes_first"]}
allc = {(r["corpus"], r["cls"]): r for r in R["classes"]}
out.append("TABLE classes")
names = {"fresh": "Fresh", "stale": "Stale", "self_authored": "Self-authored", "reconstructed": "Reconstructed", "unseen": "Unseen",
         "stale_shifted": "Stale, shifted", "stale_unshifted": "Stale, unshifted", "partial": "Partly seen", "blind": "Blind"}
for corpus, order in (("openhands", ["fresh", "self_authored", "stale", "reconstructed", "unseen"]),
                      ("sweagent", ["fresh", "stale_shifted", "stale_unshifted", "partial", "blind"])):
    tot = sum(r["n"] for k, r in allc.items() if k[0] == corpus)
    out.append(f"\n{corpus}\n| Class | Edits (all) | Share | First attempts | First-attempt failure [95% CI] | All-attempt failure |\n|---|---|---|---|---|---|")
    for cl in order:
        a, f = allc[(corpus, cl)], first[(corpus, cl)]
        out.append(f"| {names[cl]} | {num(a['n'])} | {a['n']/tot*100:.1f}% | {num(f['n'])} | {pct(f['rate'])} | {a['rate'][0]*100:.1f}% |")
out.append("TABLE stale_via")
out.append("| Write that made the anchor stale | First attempts | Failure [95% CI] |\n|---|---|---|")
for r in sorted(R["stale_via_first"], key=lambda r: -r["n"]):
    out.append(f"| {r['via']} | {num(r['n'])} | {pct(r['rate'])} |")
out.append("TABLE src_kind")
out.append("| Source observation | Class | First attempts | Failure [95% CI] |\n|---|---|---|---|")
for r in R["src_kind_first"]:
    if r["n"] >= 150:
        out.append(f"| {r['src_kind']} | {r['cls']} | {num(r['n'])} | {pct(r['rate'])} |")
out.append("TABLE by_model")
out.append("| Model | Fresh | Stale, shifted | Stale, unshifted | Blind |\n|---|---|---|---|---|")
bm = {(r["model"], r["cls"]): r for r in R["by_model_first"]}
for m in ("swe-agent-llama-8b", "swe-agent-llama-70b", "swe-agent-llama-405b"):
    cells = [f"{bm[(m,c)]['rate'][0]*100:.1f}% (n={num(bm[(m,c)]['n'])})" for c in ("fresh", "stale_shifted", "stale_unshifted", "blind")]
    out.append(f"| {m} | " + " | ".join(cells) + " |")
out.append("TABLE by_target")
bt = {(r["corpus"], r["path_is_test"], r["cls"]): r for r in R["by_target_first"]}
out.append("| Corpus | Target | Fresh | Stale (any) | Reconstructed / blind |\n|---|---|---|---|---|")
for corpus in ("openhands", "sweagent"):
    for t in (False, True):
        fr = bt[(corpus, t, "fresh")]
        st = [bt[(corpus, t, c)] for c in (("stale",) if corpus == "openhands" else ("stale_shifted", "stale_unshifted"))]
        sn, sk = sum(x["n"] for x in st), sum(x["fails"] for x in st)
        rc = bt[(corpus, t, "reconstructed" if corpus == "openhands" else "blind")]
        out.append(f"| {corpus} | {'test or scratch file' if t else 'repository source'} | {fr['rate'][0]*100:.1f}% | {sk/sn*100:.1f}% | {rc['rate'][0]*100:.1f}% |")
out.append("TABLE fe")
out.append("| Corpus | Runs | Informative instances | Stale share β (SE) | Reconstructed/blind share β (SE) | log steps β (SE) |\n|---|---|---|---|---|---|")
for corpus, d in R["fe"].items():
    h = d["hazard"]
    out.append(f"| {corpus} | {num(h['_n'])} | {num(h['_informative_groups'])} | {h['stale_share']['beta']*100:+.1f} pp ({h['stale_share']['se']*100:.1f}) | {h['unseen_share']['beta']*100:+.1f} pp ({h['unseen_share']['se']*100:.1f}) | {h['log_steps']['beta']*100:+.1f} pp ({h['log_steps']['se']*100:.1f}) |")
out.append("MISC")
out.append(json.dumps({"agreement": R["agreement"], "excess": R["excess"], "mismatch": R["mismatch"], "retry": R["retry_share"],
                       "runs_any": {k: (v["runs_with_any_stale"], v["runs_with_any_unseen"]) for k, v in R["fe"].items()},
                       "fail_types": R["fail_types"]}, indent=1))
print("\n".join(out))
