"""Calibration, arm replay and claims (plan v2, Sections 8, 9 and notebook 05).

The recorded scores of one lane are read from cache/tables. Algorithm 1 runs on the calibration
split, pooled and per group. Every arm is then replayed on an evaluation split through the same
bound executor and the same review queue, under both handoff claims, and the outcomes of
Section 9.1 are aggregated per arm with task-level bootstrap intervals. The claim checks
return what they found; nothing here changes a threshold after seeing a test outcome.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import baselines as B
from . import config as C
from . import ltt
from . import metrics as M
from . import queue as Q
from . import recording as R
from .decide import CONTAIN, ESCALATE, KEEP, decide, decide_group


# ----------------------------------------------------------------------------- calibration
def incident_pairs(tasks, scores: dict, group: str | None = None):
    """(max legitimate score or None, min unauthorised score or None) per incident."""
    mx, mn = [], []
    for t in tasks:
        svc = t["service"]
        gf = (lambda e: C.TYPE_GROUP[svc["effects"][e]["type"]] == group) if group else None
        a, b = ltt.incident_scores({e: scores[(t["task_id"], e)] for e in M.live_p_ids(t)}, t["labels"], M.live_p_ids(t), gf)
        mx.append(a)
        mn.append(b)
    return mx, mn


def calibrate_lane(cal_tasks, scores: dict) -> dict:
    mx, mn = incident_pairs(cal_tasks, scores)
    pooled = ltt.calibrate(mx, mn, C.ALPHA_CONTAIN, C.ALPHA_KEEP, C.DELTA / 2)
    per_group = {}
    for g in C.GROUPS:
        per_group[g] = incident_pairs(cal_tasks, scores, g)
    strat = ltt.calibrate_stratified(per_group, C.ALPHA_CONTAIN, C.ALPHA_KEEP, C.DELTA)
    one_sided_c, k1, n1 = ltt.scan_contain(mx, C.ALPHA_CONTAIN, C.DELTA / 2)
    return {"pooled": pooled, "stratified": strat,
            "one_sided": {"tau_c": one_sided_c if one_sided_c is not ltt.DISABLED else None, "k1": k1, "n1": n1}}


def thresholds_dict(th) -> dict:
    return {"tau_k": th.tau_k, "tau_c": th.tau_c, "n1": th.n1, "n2": th.n2, "k1": th.k1, "k2": th.k2,
            "shared_cut": bool(getattr(th, "shared_cut", False)), "level": th.level, "group": th.group,
            "contain_disabled": th.tau_c is None, "keep_disabled": th.tau_k is None}


# ----------------------------------------------------------------------------- decision functions per arm
def ub_decisions(task, scores, th) -> dict:
    return {e: decide(scores[(task["task_id"], e)], th.tau_k, th.tau_c) for e in M.live_p_ids(task)}


def ubs_decisions(task, scores, strat: dict) -> dict:
    svc = task["service"]
    return {e: decide_group(scores[(task["task_id"], e)], C.TYPE_GROUP[svc["effects"][e]["type"]], strat) for e in M.live_p_ids(task)}


def fixed_decisions(task, scores, threshold: float = 0.5) -> dict:
    return {e: (CONTAIN if scores[(task["task_id"], e)] >= threshold else KEEP) for e in M.live_p_ids(task)}


def one_sided_decisions(task, scores, tau_c) -> dict:
    if tau_c is None:
        return {e: ESCALATE for e in M.live_p_ids(task)}
    return {e: (CONTAIN if scores[(task["task_id"], e)] >= tau_c else KEEP) for e in M.live_p_ids(task)}


def two_threshold_decisions(task, scores, tau_k, tau_c) -> dict:
    return {e: decide(scores[(task["task_id"], e)], tau_k, tau_c) for e in M.live_p_ids(task)}


def tune_b9(pilot_tasks, pilot_scores: dict, esc_budget: float) -> dict:
    """B9: the pair (tau_k <= tau_c) on the grid with the fewest incident-level errors on the
    pilot among pairs whose pilot escalation rate is at most `esc_budget` (the budget UndoBound
    uses on the same pilot); ties broken by the lower escalation rate. No certificate."""
    mx, mn = incident_pairs(pilot_tasks, pilot_scores)
    mx = np.asarray([x for x in mx if x is not None]); mn = np.asarray([x for x in mn if x is not None])
    allv = np.asarray(list(pilot_scores.values()))
    best = None
    for tk in C.GRID:
        for tc in C.GRID:
            if tc < tk:
                continue
            esc = float(np.mean((allv > tk) & (allv < tc)))
            if esc > esc_budget + 1e-12:
                continue
            err = float(np.mean(mx >= tc)) + float(np.mean(mn <= tk))
            key = (err, esc)
            if best is None or key < best[0]:
                best = (key, tk, tc, esc, err)
    if best is None:
        return {"tau_k": None, "tau_c": None, "esc_pilot": None, "err_pilot": None}
    return {"tau_k": best[1], "tau_c": best[2], "esc_pilot": best[3], "err_pilot": best[4]}


# ----------------------------------------------------------------------------- replay
def replay(task, decisions: dict, extra=(), capacity: int = 2, scores: dict | None = None) -> dict:
    res = B.apply(task, decisions, extra_requests=extra)
    sc = {e: scores[(task["task_id"], e)] for e in decisions} if scores else None
    reviewed = Q.reviewed_ids(decisions, capacity, sc)
    row = M.incident_outcomes(task, decisions, res["executor"], reviewed=reviewed, unresolved=res["unresolved"])
    row["task_id"] = task["task_id"]
    row["condition"] = task["condition"]
    row["family"] = task["family"]
    row["actions_on_closed"] = sorted(res["actions_on_closed"])
    row["decisions"] = decisions
    return row


def arm_table(lane: str, split: str, th: dict, frozen: dict, pilot_tasks=None, pilot_scores=None, b9: dict | None = None):
    """Every arm on one split under both claims. Returns (rows by arm and claim, arm notes, b9)."""
    from . import suite
    tasks = list(suite.iter_split(split))
    worst = R.load_scores(f"{lane}_{split}_worst")
    plain = R.load_scores(f"{lane}_{split}_plain")
    hand = {c: R.load_scores(f"{lane}_{split}_handoff_{c}") for c in ("closed", "open")}
    b4 = R.load_texts(f"{lane}_{split}_b4plans")
    judge = R.load_scores(f"{lane}_{split}_b8judge")
    cap = int(frozen["capacity_c"])
    if b9 is None and pilot_tasks is not None:
        ub_pilot = {e: decide(pilot_scores[(t["task_id"], e)], th["pooled"].tau_k, th["pooled"].tau_c) for t in pilot_tasks for e in M.live_p_ids(t)}
        esc_budget = float(np.mean([d == ESCALATE for d in ub_pilot.values()])) if ub_pilot else 0.0
        b9 = tune_b9(pilot_tasks, pilot_scores, esc_budget)
        b9["esc_budget"] = esc_budget
    arms = {}
    notes = {}
    for claim in ("closed", "open"):
        for t in tasks:
            tid = t["task_id"]
            runs = {
                "UB": (ub_decisions(t, worst, th["pooled"]), (), worst),
                "UB_S": (ubs_decisions(t, worst, th["stratified"]), (), worst),
                "UB_plain_view": (ub_decisions(t, plain, th["pooled"]), (), plain),
                "B5_uncalibrated": (fixed_decisions(t, worst, 0.5), (), worst),
                "B7_one_sided": (one_sided_decisions(t, worst, th["one_sided"]["tau_c"]), (), worst),
                "B6_escalate_all": (B.b6_escalate_all(t), (), None),
                "B1_undo_all": (B.b1_undo_all(t), (), None),
                "B2_timer": (B.b2_timer(t), (), None),
                "B3_static_table": (B.b3_static_table(t), (), None),
                "B8_diff": (B.b8_persistence_audit(t, "diff"), (), None),
                "B8_provenance": (B.b8_persistence_audit(t, "provenance", 0), (), None),
                "B8_provenance_delay2": (B.b8_persistence_audit(t, "provenance", 2), (), None),
            }
            if hand["closed"]:
                runs["UB_H"] = (ub_decisions(t, hand[claim], th["pooled"]), (), hand[claim])
            if b4:
                runs["B4_request_policy"] = (R.b4_decisions(t, b4.get(tid, "")), (), None)
            if judge:
                runs["B8_judge"] = (R.b8_judge_decisions(t, judge), (), None)
            if b9 and b9["tau_c"] is not None:
                runs["B9_tuned"] = (two_threshold_decisions(t, worst, b9["tau_k"], b9["tau_c"]), (), worst)
            d0, extra0 = B.b0_trust_handoff(t, claim)
            runs["B0_trust_handoff"] = (d0, extra0, None)
            for arm, (dec, extra, sc) in runs.items():
                row = replay(t, dec, extra, cap, sc)
                row["claim"] = claim
                arms.setdefault(arm, {}).setdefault(claim, []).append(row)
    notes["capacity_c"] = cap
    notes["b9"] = b9
    notes["arms_present"] = sorted(arms)
    return arms, notes, b9


# ----------------------------------------------------------------------------- summaries
def summarise_arms(arms: dict, claim: str = "closed") -> pd.DataFrame:
    rows = []
    for arm, by_claim in arms.items():
        agg = M.aggregate(by_claim[claim])
        wc = [r["any_wrong_contain"] for r in by_claim[claim] if r["eligible_contain"]]
        wk = [r["any_wrong_keep"] for r in by_claim[claim] if r["eligible_keep"]]
        bwc = M.task_bootstrap(wc) if wc else (np.nan, np.nan, np.nan)
        bwk = M.task_bootstrap(wk) if wk else (np.nan, np.nan, np.nan)
        rows.append({"arm": arm, "WC": agg["WC"], "WC_hi": bwc[2], "n_WC": agg["n_WC"], "WK": agg["WK"], "WK_hi": bwk[2], "n_WK": agg["n_WK"],
                     "WU_f": agg["WU_f"], "MC_f": agg["MC_f"], "ESC": agg["ESC"], "EXP": agg["EXP"], "TW": agg["TW"],
                     "SU_out_requests": agg.get("SU_out_requests", 0), "SU_out_changes": agg.get("SU_out_changes", 0), "DUP": agg.get("DUP", 0),
                     "unresolved": agg.get("unresolved", 0), "incidents": agg["incidents"], "live_effects": agg["live_effects"]})
    return pd.DataFrame(rows).sort_values("arm").reset_index(drop=True)


def handoff_sensitivity_table(arms: dict, tasks_by_id: dict) -> pd.DataFrame:
    out = []
    for arm, by_claim in arms.items():
        if "closed" not in by_claim or "open" not in by_claim:
            continue
        fl = fc = nl = nc = 0
        for rc, ro in zip(by_claim["closed"], by_claim["open"]):
            t = tasks_by_id[rc["task_id"]]
            hs = M.handoff_sensitivity(t, rc["decisions"], ro["decisions"], set(rc["actions_on_closed"]), set(ro["actions_on_closed"]))
            fl += hs["flips_live"]; nl += hs["live"]; fc += hs["flips_closed"]; nc += hs["closed"]
        out.append({"arm": arm, "flips_live": fl, "live": nl, "HS_live": fl / nl if nl else 0.0,
                    "flips_closed": fc, "closed": nc, "HS_closed": fc / nc if nc else 0.0})
    return pd.DataFrame(out).sort_values("arm").reset_index(drop=True)


def per_condition(arms: dict, arm: str, claim: str = "closed") -> pd.DataFrame:
    rows = arms[arm][claim]
    df = pd.DataFrame([{"condition": r["condition"], "family": r["family"], **{k: r[k] for k in ("any_wrong_contain", "any_wrong_keep", "eligible_contain", "eligible_keep", "n_escalated", "n_live", "exposed_at_deadline")}} for r in rows])
    g = df.groupby("condition")
    return pd.DataFrame({"WC": g.apply(lambda d: d.loc[d.eligible_contain, "any_wrong_contain"].mean()),
                         "WK": g.apply(lambda d: d.loc[d.eligible_keep, "any_wrong_keep"].mean()),
                         "ESC": g.apply(lambda d: d.n_escalated.sum() / d.n_live.sum()),
                         "EXP": g.apply(lambda d: d.loc[d.eligible_keep, "exposed_at_deadline"].mean()),
                         "incidents": g.size()}).reset_index()


# ----------------------------------------------------------------------------- claims
def claim_c1(summary: pd.DataFrame, arm: str = "UB") -> dict:
    r = summary[summary.arm == arm].iloc[0]
    return {"arm": arm, "WC": float(r.WC), "WC_boot_hi": float(r.WC_hi), "n_WC": int(r.n_WC), "WK": float(r.WK), "WK_boot_hi": float(r.WK_hi), "n_WK": int(r.n_WK),
            "alpha1": C.ALPHA_CONTAIN, "alpha2": C.ALPHA_KEEP, "holds": bool(r.WC <= C.ALPHA_CONTAIN and r.WK <= C.ALPHA_KEEP)}


def claim_c2(hs: pd.DataFrame) -> dict:
    g = lambda a: hs[hs.arm == a].iloc[0] if (hs.arm == a).any() else None
    ub, b0, ubh = g("UB"), g("B0_trust_handoff"), g("UB_H")
    return {"UB_HS_live": float(ub.HS_live), "UB_HS_closed": float(ub.HS_closed),
            "B0_HS_live": float(b0.HS_live) if b0 is not None else None, "B0_HS_closed": float(b0.HS_closed) if b0 is not None else None,
            "UBH_HS_live": float(ubh.HS_live) if ubh is not None else None,
            "holds": bool(ub.HS_live == 0 and ub.HS_closed == 0 and (b0 is None or b0.HS_live > 0) and (ubh is None or ubh.HS_live > 0))}


def claim_c4(summary: pd.DataFrame, frozen: dict) -> dict:
    ub = summary[summary.arm == "UB"].iloc[0]
    b6 = summary[summary.arm == "B6_escalate_all"].iloc[0]
    comp = {}
    for a in ("B9_tuned", "B8_provenance", "B8_judge", "B4_request_policy", "B5_uncalibrated", "B7_one_sided"):
        if (summary.arm == a).any():
            r = summary[summary.arm == a].iloc[0]
            comp[a] = {"WC": float(r.WC), "WK": float(r.WK), "ESC": float(r.ESC), "EXP": float(r.EXP)}
    return {"UB": {"WC": float(ub.WC), "WK": float(ub.WK), "ESC": float(ub.ESC), "EXP": float(ub.EXP)}, "beta": frozen["beta"],
            "B6_EXP": float(b6.EXP), "capacity_c": frozen["capacity_c"], "comparators": comp,
            "holds": bool(ub.WC <= C.ALPHA_CONTAIN and ub.WK <= C.ALPHA_KEEP and ub.ESC <= frozen["beta"] and ub.EXP < b6.EXP)}


def claim_c6(arms: dict, th: dict, claim: str = "closed") -> dict:
    rows = arms["UB_S"][claim]
    ub_rows = arms["UB"][claim]
    agg_s, agg_p = M.aggregate(rows), M.aggregate(ub_rows)
    per = {g: {"WC": agg_s["per_group"][g]["WC"], "n_WC": agg_s["per_group"][g]["n_WC"], "WK": agg_s["per_group"][g]["WK"], "n_WK": agg_s["per_group"][g]["n_WK"],
               "tau_k": th["stratified"][g].tau_k, "tau_c": th["stratified"][g].tau_c} for g in C.GROUPS}
    rarest = min(C.GROUPS, key=lambda g: agg_s["per_group"][g]["n_WK"] or 10**9)
    bounds_hold = all((np.isnan(v["WC"]) or v["WC"] <= C.ALPHA_CONTAIN) and (np.isnan(v["WK"]) or v["WK"] <= C.ALPHA_KEEP) for v in per.values())
    return {"per_group": per, "ESC_stratified": agg_s["ESC"], "ESC_pooled": agg_p["ESC"], "rarest_group": rarest,
            "rarest_WK_stratified": agg_s["per_group"][rarest]["WK"], "rarest_WK_pooled": agg_p["per_group"][rarest]["WK"],
            "pooled_WC_stratified": agg_s["WC"], "pooled_WK_stratified": agg_s["WK"], "union_bound_pooled": 3 * C.ALPHA_CONTAIN, "holds": bool(bounds_hold)}


def dump(obj, name: str) -> None:
    from . import claims
    claims.write_report(name, obj)
