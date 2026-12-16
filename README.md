# trajectory-lab

Measurement code for five studies of real coding-agent trajectories. Every number in the papers below comes from the scripts and result files in this repository. No model runs in the loop: every result is a property of runs that already happened.

| Paper | Question | Script |
|---|---|---|
| [Reconstructed, Not Stale](https://cloudandsre.com/research/reconstructed-not-stale/) | When agents edit from stale or reconstructed context, what fails? | `analysis/p1_coherence.py`, `analysis/p1_monitor.py` |
| [Never Used Again](https://cloudandsre.com/research/context-reuse-eviction/) | How much context do agents reuse, and how good are eviction policies? | `analysis/p2_reuse.py`, `analysis/p2b_eviction.py` |
| [The Price of Persistence](https://cloudandsre.com/research/price-of-persistence/) | Cost per resolved issue, the failure tax, value-optimal step caps | `analysis/p3_economics.py` |
| [Audit Slices](https://cloudandsre.com/research/audit-slices/) | How much of a trace backs each file change? | `analysis/p4_slices.py` |
| [What the Sandbox Would Have Blocked](https://cloudandsre.com/research/sandbox-replay/) | What would common sandbox policies cost? | `analysis/p5_sandbox.py`, `analysis/p5b_sandbox.py` |

## Data

Two public corpora on Hugging Face, both CC BY 4.0. They are not redistributed here.

- [`nebius/SWE-rebench-openhands-trajectories`](https://huggingface.co/datasets/nebius/SWE-rebench-openhands-trajectories): 67,074 OpenHands runs. Save as `data/openhands/trajectories.parquet`.
- [`nebius/SWE-agent-trajectories`](https://huggingface.co/datasets/nebius/SWE-agent-trajectories): 80,036 SWE-agent runs. Save the 12 shards as `data/sweagent/train-0000N-of-00012.parquet`.

## Reproduce

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
export TRAJLAB_DATA=data TRAJLAB_OUT=out
.venv/bin/python -m trajlab.run_all     # pass 1: provenance graph, coherence, slices, sandbox categories
.venv/bin/python -m trajlab.pass2       # pass 2: eviction simulation, utilization, ownership and need
.venv/bin/python -m trajlab.pass3       # pass 3: v1.1 diagnostics for all five papers
.venv/bin/python -m trajlab.pass4       # pass 4: provenance monitor replayed over every edit
for s in p1_coherence p1_monitor p2_reuse p2b_eviction p3_economics p4_slices p5_sandbox p5b_sandbox rev1_diagnostics tables_p2345; do
  .venv/bin/python analysis/$s.py
done
```

```bash
.venv/bin/python -m tests.test_error_labels   # needs no data
.venv/bin/python -m tests.test_no_lookahead   # the monitor sees nothing from the edit's result onwards
```

The `results/` JSON files are the exact outputs behind the published tables. `paper/tables_p2345.md` is generated from them, and `paper/build_md.py` fills those tables into the paper sources in `paper/src/`.

## Layout

- `trajlab/normalize.py` turns both corpora into one step format: view, edit, create, bash, search and the rest.
- `trajlab/bashparse.py` is a conservative shell-command parser that extracts reads, writes, deletes and capability categories.
- `trajlab/analyses.py` builds the context-provenance graph: carrier tokens, invalidation, edit-addressing classes, evidence slices.
- `trajlab/pass2.py` holds the far-reference eviction simulator, utilization, delete ownership and install need.
- `trajlab/pass3.py` holds the v1.1 diagnostics: signs of misaddressed edits, batched compaction, deduplicated slices, and cleanup deletes.
- `trajlab/pass4.py` replays a runtime monitor that keeps every file fragment the agent has read, applies the agent's own accepted edits to it, and gives a verdict on each edit before it runs. `analysis/p1_monitor.py` compares it with simpler freshness rules in `results/p1_monitor.json`.
- `analysis/` aggregates with DuckDB and fits within-instance fixed-effects models.
- `analysis/graphical_abstracts.py` draws the summary charts for papers 2 and 5 from the generated tables (needs matplotlib, which is not in `requirements.txt`).
- `results/` holds the result files behind every table.

## Changes in v1.2

- **Fixes a counting error in paper 1.** `trajlab/normalize.py` searched only the first 2,000 characters of an OpenHands error message. An error that quotes a long anchor gives its reason after the quote, so 1,272 failed edits (910 first attempts) were counted as successes. First-attempt failure is 24.3% for reconstructed anchors (was 18.4%) and 57.9% for unseen ones (was 53.7%). The other classes move by at most 0.1 points. `tests/test_error_labels.py` covers the case.
- The other four papers do not use that label, and their results do not change.
- Adds the provenance monitor: `trajlab/pass4.py`, `analysis/p1_monitor.py`, `results/p1_monitor.json` and `tests/test_no_lookahead.py`.

## Changes in v1.1

- Adds `trajlab/pass3.py`, `analysis/rev1_diagnostics.py` and the sample behind paper 1, §5.5 (`paper/samples/`).
- Fixes `trajlab/pass2.py`: references made in one step were served in an order that depended on Python's hash seed. OpenHands LRU miss ratios move by up to 0.2 points.
- Each revised paper lists its own corrections under *Version History*.

## Licence

Code: MIT. The result files are derived from CC BY 4.0 data. If you use them, cite the original datasets as well as the papers.
