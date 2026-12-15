# trajectory-lab

Measurement code for five studies of real coding-agent trajectories. Every number in the papers below comes from the scripts and result files in this repository. No model runs in the loop: every result is a property of runs that already happened.

| Paper | Question | Script |
|---|---|---|
| [Reconstructed, Not Stale](https://cloudandsre.com/research/reconstructed-not-stale/) | When agents edit from stale or reconstructed context, what fails? | `analysis/p1_coherence.py` |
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
for s in p1_coherence p2_reuse p2b_eviction p3_economics p4_slices p5_sandbox p5b_sandbox tables_p2345; do
  .venv/bin/python analysis/$s.py
done
```

The `results/` JSON files are the exact outputs behind the published tables. `paper/tables_p2345.md` is generated from them, and `paper/build_md.py` fills those tables into the paper sources in `paper/src/`.

## Layout

- `trajlab/normalize.py` turns both corpora into one step format: view, edit, create, bash, search and the rest.
- `trajlab/bashparse.py` is a conservative shell-command parser that extracts reads, writes, deletes and capability categories.
- `trajlab/analyses.py` builds the context-provenance graph: carrier tokens, invalidation, edit-addressing classes, evidence slices.
- `trajlab/pass2.py` holds the far-reference eviction simulator, utilization, delete ownership and install need.
- `analysis/` aggregates with DuckDB and fits within-instance fixed-effects models.
- `results/` holds the result files behind every table.

## Licence

Code: MIT. The result files are derived from CC BY 4.0 data. If you use them, cite the original datasets as well as the papers.
