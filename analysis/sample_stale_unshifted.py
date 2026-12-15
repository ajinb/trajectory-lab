"""Paper 1, §5.5: the 14 stale-unshifted failures read by hand (no automatic sign of a wrong file).

Draws the same 14 cases every time (ordered by a hash of the run id) and writes them to
paper/samples/stale_unshifted_14.md so that a reader can check the reading.
"""
import collections, os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import duckdb
from trajlab.normalize import chunks, iter_chunk
from trajlab.pass3 import _LINT

OUT = os.environ.get("TRAJLAB_OUT", "out")
rows = duckdb.sql(f"""SELECT traj_id, i FROM read_parquet('{OUT}/sa3/*.parquet', union_by_name=true)
  WHERE NOT retry AND cls='stale_unshifted' AND NOT path_is_test AND fail AND editor_below
    AND NOT overlap_between AND NOT editor_above_noshift AND NOT target_mismatch
  ORDER BY hash(traj_id), i LIMIT 14""").fetchall()
by = collections.defaultdict(list)
for t, i in rows:
    by[t].append(i)
shards = {tuple(t.split("-")[1:3]) for t in by}
cases = {}
for c, p, g in chunks():
    if c != "sweagent" or (p.rsplit("train-", 1)[1][:5], str(g)) not in shards:
        continue
    for tr in iter_chunk(c, p, g):
        for i in by.get(tr["traj_id"], []):
            st, pv = tr["steps"][i], tr["steps"][i - 1]
            lint = [a + b for a, b in _LINT.findall(st["obs"])][:3]
            cases[(tr["traj_id"], i)] = (
                f"- Open file: `{st['path']}`, range {st['rng'][0]}:{st['rng'][1]}\n"
                f"- Previous command: `{pv['cmd'].splitlines()[0][:100] if pv['cmd'] else ''}`\n"
                f"- Linter: {'; '.join(lint)}\n\n````text\n{st['text'][:1500]}\n````\n")
out = pathlib.Path(__file__).resolve().parent.parent / "paper" / "samples"
out.mkdir(exist_ok=True)
with open(out / "stale_unshifted_14.md", "w") as f:
    f.write("# Stale, unshifted failures without an automatic wrong-file sign: 14 cases\n\n"
            "Excerpts from `nebius/SWE-agent-trajectories` (CC BY 4.0).\n\n")
    for n, k in enumerate(rows, 1):
        f.write(f"## {n}. {k[0]}, step {k[1]}\n\n{cases[k]}\n")
print("wrote", len(rows), "cases")
