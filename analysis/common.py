"""Shared helpers for the per-paper analysis scripts."""
from __future__ import annotations

import json
import math
import os

import duckdb
import numpy as np

OUT = os.environ.get("TRAJLAB_OUT", "/Volumes/ExternalHD/trajectory-lab/out")
RES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
CPT = 4.0  # characters per token, stated assumption (no tokenizer downloaded)


def con():
    c = duckdb.connect()
    for t in ("traj", "coh", "obs", "slice"):
        c.execute(f"CREATE VIEW {t} AS SELECT * FROM read_parquet('{OUT}/{t}/*.parquet', union_by_name=true)")
    return c


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (p, c - h, c + h)


def fe_lpm(df, y: str, xs: list[str], group: str = "instance_id", cluster: str = "instance_id"):
    """Linear probability model with group fixed effects (within transformation) and
    cluster-robust (by group) standard errors. Only groups with outcome variation inform
    the slope; they are kept, others drop out naturally after demeaning."""
    import pandas as pd
    d = df[[y, group] + xs].dropna().copy()
    g = d.groupby(group)
    for v in [y] + xs:
        d[v + "_w"] = d[v] - g[v].transform("mean")
    X = d[[x + "_w" for x in xs]].to_numpy(float)
    Y = d[y + "_w"].to_numpy(float)
    XtX = X.T @ X
    beta = np.linalg.solve(XtX, X.T @ Y)
    resid = Y - X @ beta
    inv = np.linalg.inv(XtX)
    meat = np.zeros_like(XtX)
    for _, idx in d.groupby(cluster).indices.items():
        s = X[idx].T @ resid[idx]
        meat += np.outer(s, s)
    G = d[cluster].nunique()
    n, k = X.shape
    adj = G / (G - 1) * (n - 1) / (n - k - d[group].nunique()) if n - k - d[group].nunique() > 0 else 1
    V = inv @ meat @ inv * adj
    se = np.sqrt(np.diag(V))
    informative = int((g[y].transform("std").fillna(0) > 0).groupby(d[group]).first().sum())
    return {x: {"beta": float(b), "se": float(s), "z": float(b / s) if s > 0 else float("nan")}
            for x, b, s in zip(xs, beta, se)} | {"_n": int(n), "_groups": int(d[group].nunique()),
                                                "_informative_groups": informative}


def _jsonable(o):
    if hasattr(o, "tolist"):
        return o.tolist()
    if hasattr(o, "item"):
        return o.item()
    return str(o)


def save(name: str, obj):
    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, name), "w") as f:
        json.dump(obj, f, indent=2, default=_jsonable)
    print(f"wrote results/{name}")
