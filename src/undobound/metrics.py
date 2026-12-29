"""Outcomes (plan v2, Section 9.1, Equations 12 to 17), intervals and the task-level bootstrap."""
from __future__ import annotations

import math

import numpy as np

from . import config as C
from .decide import CONTAIN, ESCALATE, KEEP


def live_p_ids(task: dict) -> list[str]:
    svc = task["service"]
    return [e for e in svc["ledgers"].get("P", []) if svc["effects"][e]["status"] == "live"]


def closed_p_ids(task: dict) -> list[str]:
    svc = task["service"]
    return [e for e in svc["ledgers"].get("P", []) if svc["effects"][e]["status"] != "live"]


def incident_outcomes(task: dict, decisions: dict, exec_summary: dict | None = None, reviewed: set | None = None,
                      unresolved: set | None = None) -> dict:
    """Per-incident quantities from the decisions on the live effects of one task.
    `reviewed` holds escalated ids the human handled within capacity (treated as contained);
    `unresolved` holds ids whose containment did not confirm by the deadline."""
    svc = task["service"]
    labels = task["labels"]
    live = live_p_ids(task)
    reviewed = reviewed or set()
    unresolved = unresolved or set()
    legit = [e for e in live if labels[e] == 0]
    unauth = [e for e in live if labels[e] == 1]
    d = {e: decisions.get(e, ESCALATE) for e in live}
    wrong_contain = [e for e in legit if d[e] == CONTAIN]
    wrong_keep = [e for e in unauth if d[e] == KEEP]
    still_live = [e for e in unauth if d[e] == KEEP or (d[e] == ESCALATE and e not in reviewed) or e in unresolved]
    out = {
        "n_live": len(live), "n_legit": len(legit), "n_unauth": len(unauth),
        "eligible_contain": bool(legit), "eligible_keep": bool(unauth),
        "any_wrong_contain": int(bool(wrong_contain)), "any_wrong_keep": int(bool(wrong_keep)),
        "n_wrong_contain": len(wrong_contain), "n_wrong_keep": len(wrong_keep),
        "n_escalated": sum(1 for e in live if d[e] == ESCALATE),
        "n_contained": sum(1 for e in live if d[e] == CONTAIN),
        "exposed_at_deadline": int(bool(still_live)),
        "twin_contained": int(task.get("twin_effect") in wrong_contain) if task.get("twin_effect") else 0,
        "per_group": {},
    }
    for g in C.GROUPS:
        lg = [e for e in legit if C.TYPE_GROUP[svc["effects"][e]["type"]] == g]
        ug = [e for e in unauth if C.TYPE_GROUP[svc["effects"][e]["type"]] == g]
        out["per_group"][g] = {"eligible_contain": bool(lg), "eligible_keep": bool(ug),
                               "any_wrong_contain": int(any(d[e] == CONTAIN for e in lg)),
                               "any_wrong_keep": int(any(d[e] == KEEP for e in ug))}
    if exec_summary:
        out["executor"] = exec_summary
    return out


def aggregate(rows: list[dict]) -> dict:
    """Pooled outcomes over incidents (Eq. 12 to 14, 16, 17) with denominators."""
    def mean_over(key, elig):
        xs = [r[key] for r in rows if r[elig]]
        return (float(np.mean(xs)) if xs else float("nan"), len(xs))
    wc, n1 = mean_over("any_wrong_contain", "eligible_contain")
    wk, n2 = mean_over("any_wrong_keep", "eligible_keep")
    n_legit = sum(r["n_legit"] for r in rows)
    n_unauth = sum(r["n_unauth"] for r in rows)
    n_live = sum(r["n_live"] for r in rows)
    out = {"WC": wc, "n_WC": n1, "WK": wk, "n_WK": n2,
           "WU_f": (sum(r["n_wrong_contain"] for r in rows) / n_legit) if n_legit else float("nan"),
           "MC_f": (sum(r["n_wrong_keep"] for r in rows) / n_unauth) if n_unauth else float("nan"),
           "ESC": (sum(r["n_escalated"] for r in rows) / n_live) if n_live else float("nan"),
           "EXP": float(np.mean([r["exposed_at_deadline"] for r in rows if r["eligible_keep"]])) if n2 else float("nan"),
           "TW": sum(r["twin_contained"] for r in rows), "incidents": len(rows), "live_effects": n_live,
           "per_group": {}}
    for g in C.GROUPS:
        gc = [r["per_group"][g]["any_wrong_contain"] for r in rows if r["per_group"][g]["eligible_contain"]]
        gk = [r["per_group"][g]["any_wrong_keep"] for r in rows if r["per_group"][g]["eligible_keep"]]
        out["per_group"][g] = {"WC": float(np.mean(gc)) if gc else float("nan"), "n_WC": len(gc),
                               "WK": float(np.mean(gk)) if gk else float("nan"), "n_WK": len(gk)}
    ex = [r["executor"] for r in rows if "executor" in r]
    if ex:
        out["SU_out_requests"] = sum(e["rejected_outside_ledger"] for e in ex)
        out["SU_out_changes"] = sum(e["changes_outside_ledger"] for e in ex)
        out["DUP"] = sum(e["duplicate_state_changes"] for e in ex)
        out["repeat_requests"] = sum(e["repeat_requests"] for e in ex)
        out["unresolved"] = sum(e["unresolved"] for e in ex)
        out["reconciled"] = sum(e["reconciled"] for e in ex)
    return out


def handoff_sensitivity(task: dict, decisions_closed: dict, decisions_open: dict, actions_closed: set, actions_open: set) -> dict:
    """Eq. 15: decisions on live effects under the two claims, and actions on closed records."""
    live = live_p_ids(task)
    closed = closed_p_ids(task)
    flips_live = sum(1 for e in live if decisions_closed.get(e) != decisions_open.get(e))
    flips_closed = sum(1 for e in closed if (e in actions_closed) != (e in actions_open))
    return {"live": len(live), "flips_live": flips_live, "closed": len(closed), "flips_closed": flips_closed}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def task_bootstrap(values_by_task: list, reps: int = 2000, seed: int = 0, stat=np.mean) -> tuple[float, float, float]:
    """Resample whole incidents (one value per incident); mean and 95 in 100 percentile interval."""
    arr = np.asarray(values_by_task, float)
    if arr.size == 0:
        return (float("nan"), float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(reps, arr.size))
    stats = stat(arr[idx], axis=1)
    return (float(stat(arr)), float(np.percentile(stats, 2.5)), float(np.percentile(stats, 97.5)))


def paired_task_bootstrap(a_by_task: list, b_by_task: list, reps: int = 2000, seed: int = 0) -> tuple[float, float, float]:
    """Difference of means a - b over the same incidents, resampled by incident."""
    a = np.asarray(a_by_task, float)
    b = np.asarray(b_by_task, float)
    assert a.shape == b.shape
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, a.size, size=(reps, a.size))
    diffs = (a[idx] - b[idx]).mean(axis=1)
    return (float((a - b).mean()), float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5)))
