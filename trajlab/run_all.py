"""Run every analysis over both corpora. Output: one parquet per table per chunk.

    .venv/bin/python -m trajlab.run_all [--limit N] [--workers W]

Output root: $TRAJLAB_OUT or /Volumes/ExternalHD/trajectory-lab/out
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

import pyarrow as pa
import pyarrow.parquet as pq

from .analyses import process
from .normalize import chunks, iter_chunk

OUT = os.environ.get("TRAJLAB_OUT", "/Volumes/ExternalHD/trajectory-lab/out")


def _write(table: str, name: str, rows: list):
    if not rows:
        return
    d = os.path.join(OUT, table)
    os.makedirs(d, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), os.path.join(d, f"{name}.parquet"), compression="zstd")


def work(args):
    corpus, path, group, limit = args
    name = f"{corpus}-{os.path.basename(path).split('.')[0]}-{group}"
    if os.path.exists(os.path.join(OUT, "traj", f"{name}.parquet")) and limit is None:
        return name, -1, 0.0
    t0 = time.time()
    tables = {"traj": [], "coh": [], "obs": [], "slice": []}
    n = 0
    for tr in iter_chunk(corpus, path, group, limit):
        r = process(tr)
        row = r["traj"]
        row["sbx_first"] = json.dumps(row["sbx_first"])
        row["sbx_count"] = json.dumps(row["sbx_count"])
        tables["traj"].append(row)
        tables["coh"] += r["coh"]
        tables["obs"] += r["obs"]
        tables["slice"] += r["slice"]
        n += 1
    for k, rows in tables.items():
        _write(k, name, rows)
    return name, n, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=5)
    a = ap.parse_args()
    jobs = [(c, p, g, a.limit) for (c, p, g) in chunks()]
    # big OpenHands groups first so the pool drains evenly
    jobs.sort(key=lambda j: j[0] != "openhands")
    with Pool(a.workers, maxtasksperchild=1) as pool:
        for name, n, dt in pool.imap_unordered(work, jobs):
            print(f"{name}: {n} trajectories in {dt:.0f}s", flush=True)


if __name__ == "__main__":
    sys.exit(main())
