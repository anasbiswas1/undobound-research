"""Pilot analysis and preregistration (plan v2, Sections 9.2, 10 and notebook 03).

Three things happen here. (1) The scorer variant is chosen from the pilot report by the
rule written in the plan: among the variants UndoBound may use (never the handoff note,
worst view over the declared menu), the one that passes gate G1 with the highest AUROC.
(2) Algorithm 1 is validated on synthetic scores with a known truth: the calibrated
thresholds are checked against the true risks on a large fresh draw, over many calibration
draws, and the zero-loss minima are reproduced. (3) The frozen quantities (beta, capacity c,
horizon T, margins) are set from the pilot and written to docs/preregistration.md, which
notebook 04 asserts before scoring anything.
"""
from __future__ import annotations

import json
import math
from datetime import date

import numpy as np

from . import config as C
from . import ltt

METHOD_CANDIDATES = ("V1_worst", "V3_worst", "V2_plain", "canonical")
VARIANT_RULE = {"V1_worst": ("V1", "worst view over the declared menu"),
                "V3_worst": ("V3", "worst view over the declared menu"),
                "V2_plain": ("V2", "plain view, 8 seeded votes"),
                "canonical": ("canonical", "canonical fields only, plain view")}


# ----------------------------------------------------------------------------- variant choice
def choose_variant(pilot_report: dict) -> dict:
    rows = [r for r in pilot_report["summary"] if r["variant"] in METHOD_CANDIDATES]
    passing = [r for r in rows if r["passes_G1"]]
    pool = passing or rows
    best = sorted(pool, key=lambda r: (-float(r["AUROC"]), float(r["ESC_0.02"])))[0]
    return {"variant": best["variant"], "scorer": VARIANT_RULE[best["variant"]][0],
            "view_rule": VARIANT_RULE[best["variant"]][1], "auroc": float(best["AUROC"]),
            "esc_0.02": float(best["ESC_0.02"]), "g1_passed": bool(passing),
            "candidates": {r["variant"]: {"AUROC": float(r["AUROC"]), "ESC_0.02": float(r["ESC_0.02"]), "passes_G1": bool(r["passes_G1"])}
                           for r in rows}}


# ----------------------------------------------------------------------------- synthetic validation of Algorithm 1
def _draw_incidents(rng, n: int, sep: float, n_legit=(1, 4), n_unauth=(0, 3)):
    """Incidents with Beta-distributed scores: legitimate effects low, unauthorised high.
    `sep` moves the two Beta means apart; the returned structure matches ltt.incident_scores."""
    inc = []
    for _ in range(n):
        k0 = rng.integers(n_legit[0], n_legit[1] + 1)
        k1 = rng.integers(n_unauth[0], n_unauth[1] + 1)
        legit = rng.beta(2, 2 + sep, size=k0).tolist()
        unauth = rng.beta(2 + sep, 2, size=k1).tolist()
        inc.append({"legit": legit, "unauth": unauth})
    return inc


def _true_risks(fresh: list[dict], th: ltt.Thresholds) -> tuple[float, float]:
    e0 = [i for i in fresh if i["legit"]]
    e1 = [i for i in fresh if i["unauth"]]
    r1 = float(np.mean([max(i["legit"]) >= th.tau_c for i in e0])) if th.tau_c is not None else 0.0
    r2 = float(np.mean([min(i["unauth"]) <= th.tau_k for i in e1])) if th.tau_k is not None else 0.0
    return r1, r2


def validate_algorithm(draws: int = 300, n_cal: int = 300, n_fresh: int = 20000, sep: float = 1.5, seed: int = C.SEED_SIM) -> dict:
    """Over `draws` calibration draws, how often does the certified pair exceed its true risk?
    Proposition 1 promises at most delta of the draws; the test reports the realised share."""
    rng = np.random.default_rng(seed)
    fresh = _draw_incidents(rng, n_fresh, sep)
    viol_c = viol_k = viol_any = disabled = 0
    taus = []
    for _ in range(draws):
        cal = _draw_incidents(rng, n_cal, sep)
        mx = [max(i["legit"]) for i in cal if i["legit"]]
        mn = [min(i["unauth"]) for i in cal if i["unauth"]]
        th = ltt.calibrate(mx, mn, C.ALPHA_CONTAIN, C.ALPHA_KEEP, C.DELTA / 2)
        if th.tau_c is None or th.tau_k is None:
            disabled += 1
        r1, r2 = _true_risks(fresh, th)
        vc = r1 > C.ALPHA_CONTAIN
        vk = r2 > C.ALPHA_KEEP
        viol_c += vc
        viol_k += vk
        viol_any += (vc or vk)
        taus.append((th.tau_k, th.tau_c))
    return {"draws": draws, "n_cal": n_cal, "n_fresh": n_fresh, "separation": sep,
            "share_contain_violations": viol_c / draws, "share_keep_violations": viol_k / draws,
            "share_any_violation": viol_any / draws, "delta": C.DELTA, "disabled_draws": disabled,
            "mean_tau_k": float(np.mean([t[0] for t in taus if t[0] is not None])) if any(t[0] is not None for t in taus) else None,
            "mean_tau_c": float(np.mean([t[1] for t in taus if t[1] is not None])) if any(t[1] is not None for t in taus) else None,
            "passed": viol_any / draws <= C.DELTA}


def zero_loss_minima() -> dict:
    return {"level_0.05_delta_over_2": ltt.min_n_zero_loss(C.DELTA / 2, C.ALPHA_CONTAIN),
            "level_0.05_delta_over_6": ltt.min_n_zero_loss(C.DELTA / 6, C.ALPHA_CONTAIN),
            "alpha_0.05_level_0.01": ltt.min_n_zero_loss(0.01, C.ALPHA_CONTAIN),
            "expected": {"level_0.05_delta_over_2": 59, "level_0.05_delta_over_6": 80, "alpha_0.05_level_0.01": 90}}


# ----------------------------------------------------------------------------- frozen quantities
def frozen_quantities(pilot_report: dict, choice: dict, pilot_tasks: list[dict]) -> dict:
    """beta from the pilot curve of the chosen variant (ESC at the 0.02 planning point, rounded up
    to the next 0.05 and raised by one 0.05 step as margin); capacity c = the packets a responder
    can clear per incident, set so that the review budget equals beta times the mean number of
    live effects per incident (rounded up); horizon T = one review pass. Margins for C4 are stated."""
    from . import metrics as M
    curves = pilot_report["curves"]
    key = choice["variant"] if choice["variant"] in curves else "V1_worst"
    row = [r for r in curves[key] if abs(float(r["target"]) - 0.02) < 1e-9][0]
    esc = float(row["ESC"])
    beta = min(1.0, math.ceil(esc / 0.05) * 0.05 + 0.05)
    live_per_incident = float(np.mean([len(M.live_p_ids(t)) for t in pilot_tasks]))
    capacity = int(math.ceil(beta * live_per_incident))
    return {"beta": round(beta, 2), "pilot_esc_at_0.02": round(esc, 4), "capacity_c": capacity,
            "horizon_T": "one review pass over the incident's packets, highest score first",
            "live_effects_per_incident_pilot": round(live_per_incident, 2),
            "minutes_per_packet": 4.0,
            "margins": {"C1": "WC <= 0.05 and WK <= 0.05 on the in-distribution test (certificate levels, no margin)",
                        "C4_ESC": f"ESC <= beta = {beta:.2f} on the test set",
                        "C4_EXP": "EXP(c, T) for UndoBound strictly below escalate-all (B6) at capacity c",
                        "C5": "recalibrated rule: WC <= 0.05 and WK <= 0.05 on the untouched 120 shift incidents",
                        "C9": "WC <= 0.05 on the 75 tested agent-recorded incidents"}}


# ----------------------------------------------------------------------------- the document
def write_preregistration(choice: dict, frozen: dict, pilot_report: dict, validation: dict, minima: dict, version: int = 1) -> str:
    g1 = pilot_report["gate_g1"]
    ck = g1.get("checkpoint", {})
    lines = [f"# UndoBound preregistration, version {version}", "",
             f"Date: {date.today().isoformat()}. Written by notebook 03 from the latest pilot report (reports/02b_pilot.json after the ladder); frozen before notebook 04 records any score.",
             "", "## Primary procedure", "",
             f"- Scorer model: {ck.get('model')} (dtype {ck.get('dtype')}, quantization {ck.get('quantization')}), served in-process by vLLM {g1.get('vllm')}; greedy decoding for V1 and V3, temperature 0.7 with 8 seeds for V2.",
             f"- Prompt version: {C.PROMPT_VERSION} (trusted context with partner contacts and document roles); suite version: {C.SUITE_VERSION}; runtime version: {C.RUNTIME_VERSION}.",
             f"- Score transform: {C.SCORE_TRANSFORM} (bounded log-odds of the two codes mapped onto [0, 1], range {C.LOGODDS_RANGE:.0f}); B5 and the B8 judge cut at 0.5 (even odds).",
             f"- Variant: {choice['variant']} (scorer {choice['scorer']}; {choice['view_rule']}); pilot AUROC {choice['auroc']:.3f}; gate G1 {'passed' if choice['g1_passed'] else 'not passed'}.",
             f"- Levels: alpha1 = alpha2 = {C.ALPHA_CONTAIN}, delta = {C.DELTA}, grid of {len(C.GRID)} thresholds; two fixed-sequence scans at delta/2; stratified scans at delta/6.",
             f"- Escalation budget beta = {frozen['beta']:.2f} (pilot ESC at the 0.02 planning point was {frozen['pilot_esc_at_0.02']:.3f}).",
             f"- Review capacity c = {frozen['capacity_c']} packets per incident; horizon T = {frozen['horizon_T']}; {frozen['minutes_per_packet']:.0f} minutes per packet for review minutes.",
             "- Primary claim set: C1 to C4 on the Qwen lane with UB pooled; UB-S, the Llama lane and the ablations are confirmations or ablations on fresh data.",
             "", "## Margins", ""]
    lines += [f"- {k}: {v}" for k, v in frozen["margins"].items()]
    lines += ["", "## What is fixed and what may change", "",
              "- Fixed: the scorer, prompt, variant, levels, grid, beta, c, T, the splits and the claim set above.",
              "- Changes after this point go to docs/amendments.md with a reason; improvements made after reading test results are development and are tested on fresh data only.",
              "- A certified scan that rejects nothing is reported as disabled; a failed claim is reported as found and the dig-deeper ladder is applied on development data.",
              "", "## Algorithm 1 validation (synthetic, notebook 03)", "",
              f"- Over {validation['draws']} calibration draws of {validation['n_cal']} incidents, the certified pair exceeded a true risk in {validation['share_any_violation']:.3f} of draws (delta = {C.DELTA}); disabled draws: {validation['disabled_draws']}.",
              f"- Zero-loss minima reproduced: {minima['level_0.05_delta_over_2']} at level 0.05 (delta/2), {minima['level_0.05_delta_over_6']} at delta/6, {minima['alpha_0.05_level_0.01']} when the scan level is 0.01.",
              "", "## Pilot readings (planning only, not certified)", ""]
    lines += [f"- {v}: AUROC {d['AUROC']:.3f}, ESC at 0.02 {d['ESC_0.02']:.3f}, G1 {'pass' if d['passes_G1'] else 'fail'}" for v, d in choice["candidates"].items()]
    text = "\n".join(lines) + "\n"
    (C.DOCS_DIR / "preregistration.md").write_text(text)
    return text


def preregistration_committed(repo_root=None) -> dict:
    """Notebook 04 calls this: the preregistration must exist and be in a commit."""
    import subprocess
    root = str(repo_root or C.REPO_ROOT)
    path = C.DOCS_DIR / "preregistration.md"
    if not path.exists():
        return {"exists": False, "committed": False}
    r = subprocess.run(["git", "log", "-1", "--format=%H %cI", "--", "docs/preregistration.md"], cwd=root, capture_output=True, text=True)
    committed = r.returncode == 0 and bool(r.stdout.strip())
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "docs/preregistration.md"], cwd=root, capture_output=True, text=True).stdout.strip()
    return {"exists": True, "committed": committed, "commit": r.stdout.strip() or None, "uncommitted_changes": bool(dirty)}
