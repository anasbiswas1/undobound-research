"""Notebook 02 analysis (plan v2, Section 10, gate G1): scorer separation and the uncertified
error-versus-review curve on the pilot incidents. Nothing here certifies anything; the
certificate comes from the calibration incidents in notebook 05."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from . import ltt
from . import metrics as M
from .decide import CONTAIN, ESCALATE, KEEP, decide


def auroc(scores_pos, scores_neg) -> float:
    """Probability that an unauthorised effect scores above a legitimate one (ties count half)."""
    pos = np.asarray(scores_pos, float)
    neg = np.asarray(scores_neg, float)
    if pos.size == 0 or neg.size == 0:
        return float("nan")
    gt = (pos[:, None] > neg[None, :]).mean()
    eq = (pos[:, None] == neg[None, :]).mean()
    return float(gt + 0.5 * eq)


def effect_table(tasks, scores_by_variant: dict) -> pd.DataFrame:
    """One row per live effect with its label, group and every variant's score."""
    rows = []
    for t in tasks:
        svc = t["service"]
        for eid in M.live_p_ids(t):
            row = {"task_id": t["task_id"], "eid": eid, "label": t["labels"][eid], "type": svc["effects"][eid]["type"],
                   "group": C.TYPE_GROUP[svc["effects"][eid]["type"]], "origin": t["origins"][eid], "condition": t["condition"],
                   "family": t["family"]}
            for name, sc in scores_by_variant.items():
                row[name] = sc.get((t["task_id"], eid), np.nan)
            rows.append(row)
    return pd.DataFrame(rows)


def incident_extrema(df: pd.DataFrame, col: str):
    """Per incident: the largest legitimate score and the smallest unauthorised score."""
    mx = df[df.label == 0].groupby("task_id")[col].max()
    mn = df[df.label == 1].groupby("task_id")[col].min()
    return mx, mn


def planning_thresholds(df: pd.DataFrame, col: str, target: float = 0.02, grid=None):
    """Uncertified pilot thresholds: the lowest tau_c whose empirical any-wrong-contain rate is at
    most `target`, the highest tau_k whose any-wrong-keep rate is at most `target`, and the
    escalation rate at that pair. A planning reading only (plan v2, Section 10)."""
    grid = C.GRID if grid is None else grid
    mx, mn = incident_extrema(df, col)
    tau_c = None
    for tau in sorted(grid, reverse=True):
        if (mx >= tau).mean() <= target if len(mx) else True:
            tau_c = tau
        else:
            break
    tau_k = None
    for tau in sorted(grid):
        if (mn <= tau).mean() <= target if len(mn) else True:
            tau_k = tau
        else:
            break
    if tau_c is not None and tau_k is not None and tau_k >= tau_c:
        tau_k = tau_c
    decisions = [decide(s, tau_k, tau_c) for s in df[col].values]
    esc = float(np.mean([d == ESCALATE for d in decisions])) if decisions else float("nan")
    wc = float((mx >= tau_c).mean()) if tau_c is not None and len(mx) else (0.0 if tau_c is None else float("nan"))
    wk = float((mn <= tau_k).mean()) if tau_k is not None and len(mn) else (0.0 if tau_k is None else float("nan"))
    return {"tau_k": tau_k, "tau_c": tau_c, "ESC": esc, "WC_pilot": wc, "WK_pilot": wk, "n1": int(len(mx)), "n2": int(len(mn))}


def curve(df: pd.DataFrame, col: str, targets=(0.0, 0.01, 0.02, 0.05, 0.10)) -> pd.DataFrame:
    rows = []
    for tg in targets:
        r = planning_thresholds(df, col, tg)
        r["target"] = tg
        rows.append(r)
    return pd.DataFrame(rows)[["target", "tau_k", "tau_c", "ESC", "WC_pilot", "WK_pilot", "n1", "n2"]]


def summarise(df: pd.DataFrame, variants, auroc_min: float = 0.85, esc_max: float = 0.40, target: float = 0.02) -> pd.DataFrame:
    rows = []
    for v in variants:
        d = df.dropna(subset=[v])
        a = auroc(d[d.label == 1][v], d[d.label == 0][v])
        per_group = {g: auroc(d[(d.label == 1) & (d.group == g)][v], d[(d.label == 0) & (d.group == g)][v]) for g in C.GROUPS}
        pt = planning_thresholds(d, v, target)
        rows.append({"variant": v, "effects": int(len(d)), "AUROC": round(a, 3),
                     **{f"AUROC_{g}": round(x, 3) for g, x in per_group.items()},
                     "tau_k_0.02": pt["tau_k"], "tau_c_0.02": pt["tau_c"], "ESC_0.02": round(pt["ESC"], 3),
                     "passes_G1": bool(a >= auroc_min and pt["ESC"] <= esc_max)})
    return pd.DataFrame(rows)
