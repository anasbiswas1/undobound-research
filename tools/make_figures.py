"""Rebuild Figures 1 to 7, numbered in the order the manuscript shows them, from the committed
reports alone (no model call, no Drive cache).

Usage: python tools/make_figures.py   (from the repository root; the suite must exist under
UNDOBOUND_DRIVE_ROOT/data, as written by notebook 00)."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from undobound import analysis as A, config as C, ltt, metrics as M, paper_figures as F, suite  # noqa: E402

J = lambda name: json.loads((C.REPORTS_DIR / f"{name}.json").read_text())


def scores(split):
    return {(a, b): v for a, b, v in J("09_scores_worst")[split]}


def main():
    pre = J("03_prereg"); frozen = pre["frozen"]; cap = int(frozen["capacity_c"])
    c05 = J("05_claims"); c06 = J("06_shift"); c07 = J("07_live"); nums = J("09_numbers")
    cal = list(suite.iter_split("calibration")); cal_sc = scores("calibration")
    th = A.calibrate_lane(cal, cal_sc)
    thd = A.thresholds_dict(th["pooled"])
    saved = J("05_qwen7b_thresholds")["pooled"]
    assert (thd["tau_k"], thd["tau_c"]) == (saved["tau_k"], saved["tau_c"]), (thd, saved)
    F.figure_framework(thd, cap)
    hs = pd.read_csv(C.TABLES_DIR / "05_qwen7b_handoff_sensitivity.csv")
    F.figure_handoff_cells(hs, c07["b0_model"])
    mx, mn = A.incident_pairs(cal, cal_sc)
    mx = np.asarray([x for x in mx if x is not None]); mn = np.asarray([x for x in mn if x is not None])
    scan_c = [{"tau": t, "p": ltt.binom_lower_tail(int((mx >= t).sum()), len(mx), C.ALPHA_CONTAIN)} for t in C.GRID]
    scan_k = [{"tau": t, "p": ltt.binom_lower_tail(int((mn <= t).sum()), len(mn), C.ALPHA_KEEP)} for t in C.GRID]
    legit = [cal_sc[(t["task_id"], e)] for t in cal for e in M.live_p_ids(t) if t["labels"][e] == 0]
    unauth = [cal_sc[(t["task_id"], e)] for t in cal for e in M.live_p_ids(t) if t["labels"][e] == 1]
    F.figure_mechanism(scan_c, scan_k, thd, legit, unauth)
    arms = pd.read_csv(C.TABLES_DIR / "05_qwen7b_arms_test_closed.csv")
    F.figure_tradeoff_v2(pd.DataFrame(nums["tradeoff_curve_ub"]), pd.DataFrame(nums["tradeoff_curve_ubs"]), arms)
    F.figure_exposure(pd.read_csv(C.TABLES_DIR / "09_exposure_by_capacity.csv"))
    ub = arms[arms.arm == "UB"].iloc[0]
    F.figure_shift_v2(c05["qwen7b"]["C1"], float(ub.ESC), c06["qwen7b"], c06["qwen7b"]["heldout_templates"])
    F.figure_live(pd.read_csv(C.REPORTS_DIR / "07_ub_rows.csv"), c07["ub_modes"])
    keep = {"fig1_framework", "fig2_mechanism", "fig3_tradeoff", "fig4_exposure", "fig5_handoff_cells", "fig6_live_loop", "fig7_shift"}
    for p in C.FIGURES_DIR.glob("fig*"):
        if p.stem not in keep:
            p.unlink()
    print("figures:", sorted(p.name for p in C.FIGURES_DIR.glob("*.png")))


if __name__ == "__main__":
    main()
