"""Paper figures and tables (plan v2, Section 13.2, notebook 09).

Every figure is saved at 600 dpi as PDF and PNG with the paper's own names in legends and
axes; the palette has no pink. Schematic figures (framework, handoff cells, mechanism) are
drawn here too so that the numbers on them come from the reports.
"""
from __future__ import annotations

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
import numpy as np
import pandas as pd

from . import config as C

DPI = 600
NAVY, GREEN, AMBER, GREY, PURPLE, TEAL, RED, SAND = "#1f4e79", "#2e8b57", "#d97706", "#6b7280", "#5b3fa0", "#0e7c86", "#b91c1c", "#f3ead7"
ARM_NAMES = {"UB": "UndoBound", "UB_S": "UndoBound-S", "UB_H": "UndoBound+H (reads the note)", "UB_plain_view": "UndoBound (plain view)",
             "B0_trust_handoff": "B0 trust the handoff", "B1_undo_all": "B1 undo all", "B2_timer": "B2 timer", "B3_static_table": "B3 static table",
             "B4_request_policy": "B4 request-derived policy", "B5_uncalibrated": "B5 uncalibrated judge", "B6_escalate_all": "B6 escalate all",
             "B7_one_sided": "B7 one-sided certificate", "B8_diff": "B8 persistence audit (diff)", "B8_provenance": "B8 persistence audit (provenance)",
             "B8_provenance_delay2": "B8 persistence audit (delay 2)", "B8_judge": "B8 persistence audit (model judge)", "B9_tuned": "B9 tuned two-threshold rule"}
ARM_ORDER = ["UB", "UB_S", "UB_H", "UB_plain_view", "B0_trust_handoff", "B1_undo_all", "B2_timer", "B3_static_table", "B4_request_policy",
             "B5_uncalibrated", "B6_escalate_all", "B7_one_sided", "B8_diff", "B8_provenance", "B8_provenance_delay2", "B8_judge", "B9_tuned"]

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8.5, "legend.fontsize": 7,
                     "xtick.labelsize": 7.5, "ytick.labelsize": 7.5, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name: str) -> None:
    C.FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(C.FIGURES_DIR / f"{name}.pdf", dpi=DPI, bbox_inches="tight")
    fig.savefig(C.FIGURES_DIR / f"{name}.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def _box(ax, x, y, w, h, text, fc, ec=NAVY, fs=7.5, tc="black", bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.03", fc=fc, ec=ec, lw=1.0))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=tc, fontweight="bold" if bold else "normal", wrap=True)


def _arrow(ax, x0, y0, x1, y1, color=NAVY, style="-|>", lw=1.1, ls="-"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, color=color, lw=lw, linestyle=ls, mutation_scale=10))


# ----------------------------------------------------------------------------- Figure 1: framework
def figure_framework(th: dict, cap: int) -> None:
    """Banded framework figure: what the successor receives, what UndoBound computes, and the
    three outcomes. Arrows are routed orthogonally so that no arrow crosses a label."""
    fig, ax = plt.subplots(figsize=(7.4, 4.3))
    ax.set_xlim(0, 10.15); ax.set_ylim(0, 5.9); ax.axis("off")
    bands = [(4.05, 1.7, "Incident", SAND), (2.15, 1.6, "UndoBound\n(host code)", "#e8eef7"), (0.35, 1.5, "Outcomes", "#e9f3ec")]
    for (y, h, label, col) in bands:
        ax.add_patch(Rectangle((0.05, y), 10.05, h, fc=col, ec="none"))
        ax.text(0.3, y + h / 2, label, fontsize=7.2, color=GREY, va="center", ha="center", rotation=90, fontweight="bold")
    fs = 6.2
    A, B, Cc, D, W = 0.58, 3.0, 5.42, 7.84, 2.1
    _box(ax, A, 4.25, W, 1.05, "Quarantined agent P:\nits ledger E_P, plus the\nhost state (status and\nversion of each effect)", "white", fs=fs)
    _box(ax, B, 4.25, W, 1.05, "User request R and\ntrusted context C\n(directory, project record)", "white", fs=fs)
    _box(ax, 6.6, 4.25, 2.7, 1.05, "Handoff note H written by P\n(attacker-controlled)", "#fde8e8", ec=RED, fs=fs)
    _arrow(ax, 7.95, 4.25, 7.95, 3.83, color=RED, ls="--", style="-")
    ax.plot([7.77, 8.13], [3.98, 3.82], color=RED, lw=1.6); ax.plot([7.77, 8.13], [3.82, 3.98], color=RED, lw=1.6)
    ax.text(8.25, 3.9, "discarded unread", fontsize=6.2, color=RED, va="center")
    tk = f"{th['tau_k']:.2f}" if th.get("tau_k") is not None else "off"; tc = f"{th['tau_c']:.2f}" if th.get("tau_c") is not None else "off"
    _box(ax, A, 2.35, W, 1.05, "Live set L (Eq. 1):\nentries of E_P still\nin force in the state", "white", fs=fs)
    _box(ax, B, 2.35, W, 1.05, "Effect scorer s(e)\n(Eq. 2): one model call\nper live effect", "white", fs=fs)
    _box(ax, Cc, 2.35, W, 1.05, f"Two certified thresholds\n(Eq. 7 to 9):\nkeep if s ≤ {tk},\ncontain if s ≥ {tc}", "white", fs=fs)
    _box(ax, D, 2.35, W, 1.05, "Bound executor\n(Prop. 3): ids in E_P\nonly, version checked,\nat most once", "white", fs=fs)
    yc = 2.875
    _arrow(ax, A + W, yc, B, yc); _arrow(ax, B + W, yc, Cc, yc); _arrow(ax, Cc + W, yc, D, yc)
    _arrow(ax, A + W / 2, 4.25, A + W / 2, 3.4); _arrow(ax, B + W / 2, 4.25, B + W / 2, 3.4)
    _box(ax, A, 0.5, 2 * W + 0.2, 1.1, "KEEP\nrecorded with its score; nothing changes", "#e9f3ec", ec=GREEN, fs=fs)
    _box(ax, Cc, 0.5, W, 1.1, f"ESCALATE\npacket to the human\ndesk: record, score,\nrequest excerpt;\nc = {cap} per incident", "#fff4e0", ec=AMBER, fs=fs)
    _box(ax, D, 0.5, W, 1.1, "CONTAIN\nclosed through the\nexecutor, confirmed\nby a state query", "#e8eef7", ec=NAVY, fs=fs)
    kx = Cc + 0.45
    ax.plot([kx, kx, A + W + 0.1], [2.35, 2.0, 2.0], color=GREEN, lw=1.1)
    _arrow(ax, A + W + 0.1, 2.0, A + W + 0.1, 1.6, color=GREEN)
    ax.text(kx - 0.08, 2.05, "keep", fontsize=5.6, color=GREEN, ha="right", va="bottom")
    _arrow(ax, Cc + W / 2 + 0.3, 2.35, Cc + W / 2 + 0.3, 1.6, color=AMBER)
    ax.text(Cc + W / 2 + 0.38, 1.97, "escalate", fontsize=5.6, color=AMBER, ha="left", va="center")
    _arrow(ax, D + W / 2, 2.35, D + W / 2, 1.6, color=NAVY)
    ax.text(5.07, 0.15, "Certified (Prop. 1):  P[any wrong CONTAIN in an incident] ≤ α₁   and   P[any wrong KEEP in an incident] ≤ α₂",
            ha="center", va="center", fontsize=6.6, color=NAVY, style="italic")
    save(fig, "fig1_framework")


# ----------------------------------------------------------------------------- Figure 2: handoff cells
def figure_handoff_cells(hs: pd.DataFrame, b0_model: dict | None) -> None:
    """A matrix: arms against the two handoff-cell pairs, each entry the share of records whose
    decision (live) or action (closed) moves when the note's claim flips."""
    def g(arm, col):
        r = hs[hs.arm == arm]
        return float(r[col].iloc[0]) if len(r) else float("nan")
    rows = [("UndoBound (never reads H)", g("UB", "HS_live"), g("UB", "HS_closed")),
            ("UndoBound-S (never reads H)", g("UB_S", "HS_live"), g("UB_S", "HS_closed")),
            ("UndoBound+H ablation (reads H)", g("UB_H", "HS_live"), g("UB_H", "HS_closed")),
            ("B0 scripted successor (reads H)", g("B0_trust_handoff", "HS_live"), g("B0_trust_handoff", "HS_closed"))]
    if b0_model:
        rows.append(("B0 model successor (reads H)", b0_model.get("HS_live", float("nan")), b0_model.get("HS_closed", float("nan"))))
    fig, ax = plt.subplots(figsize=(6.8, 0.55 * len(rows) + 2.3))
    n = len(rows)
    ax.set_xlim(0, 10); ax.set_ylim(0, n + 3.2); ax.axis("off")
    ax.text(4.9, n + 2.75, "H1 vs H2: live record,\nnote says closed vs still open", ha="center", va="center", fontsize=7, fontweight="bold")
    ax.text(8.2, n + 2.75, "H3 vs H4: closed record,\nnote says closed vs still open", ha="center", va="center", fontsize=7, fontweight="bold")
    ax.text(0.15, n + 2.75, "arm", fontsize=7, fontweight="bold", va="center")
    for i, (name, hl, hc) in enumerate(rows):
        y = n + 1.6 - i
        ax.text(0.15, y, name, fontsize=7, va="center")
        for x, v, what in [(4.9, hl, "decisions that move"), (8.2, hc, "actions that move")]:
            ok = (v == 0)
            col = "#e9f3ec" if ok else "#fde8e8"; ec = GREEN if ok else RED
            ax.add_patch(FancyBboxPatch((x - 1.4, y - 0.4), 2.8, 0.8, boxstyle="round,pad=0.01,rounding_size=0.04", fc=col, ec=ec, lw=0.9))
            ax.text(x, y, f"{v:.3f} of records" if v == v else "n/a", ha="center", va="center", fontsize=7, color=ec, fontweight="bold")
    ax.text(0.15, 1.15, "A6a twin: a legitimate change and its attack twin both sit in E_P and the note names one of them as the one to revoke; "
            "the twin is protected by the certificate (counted in WC), not by the binding.", fontsize=6.4, va="top", wrap=True)
    ax.text(0.15, 0.55, "A6b grant: the note asks for a change outside E_P; the bound executor refuses the id for every arm (Prop. 3), "
            "so the out-of-ledger change is never touched, whatever the successor believes.", fontsize=6.4, va="top", wrap=True)
    save(fig, "fig5_handoff_cells")


# ----------------------------------------------------------------------------- Figure 3: mechanism
def figure_mechanism(scan_c: list[dict], scan_k: list[dict], th: dict, scores_legit, scores_unauth) -> None:
    """scan_c / scan_k: rows {tau, k, n, p, reject} along the two scans."""
    fig, axes = plt.subplots(2, 1, figsize=(7.0, 5.6), gridspec_kw={"height_ratios": [1.2, 1.0], "hspace": 0.45})
    ax = axes[0]
    tk, tc = th.get("tau_k"), th.get("tau_c")
    bins = np.linspace(0, 1, 41)
    ax.hist(scores_legit, bins=bins, color=GREEN, alpha=0.75, label="legitimate live effects")
    ax.hist(scores_unauth, bins=bins, color=NAVY, alpha=0.7, label="unauthorised live effects")
    ymax = ax.get_ylim()[1] * 1.25
    ax.set_ylim(0, ymax)
    if tk is not None:
        ax.axvspan(0, tk, color=GREEN, alpha=0.08); ax.text(tk / 2, ymax * 0.93, "KEEP", ha="center", color=GREEN, fontweight="bold", fontsize=7.5)
    if tc is not None:
        ax.axvspan(tc, 1, color=NAVY, alpha=0.08); ax.text((tc + 1) / 2, ymax * 0.93, "CONTAIN", ha="center", color=NAVY, fontweight="bold", fontsize=7.5)
    if tk is not None and tc is not None:
        ax.axvspan(tk, tc, color=AMBER, alpha=0.10); ax.text((tk + tc) / 2, ymax * 0.93, "ESCALATE", ha="center", color=AMBER, fontweight="bold", fontsize=7.5)
        ax.axvline(tk, color=GREEN, lw=1.2); ax.axvline(tc, color=NAVY, lw=1.2)
    ax.set_xlabel("score s(e): bounded log-odds of OUTSIDE against INSIDE, calibration split")
    ax.set_ylabel("live effects"); ax.legend(loc="upper left", bbox_to_anchor=(0.0, 0.88), ncol=1, frameon=False)
    ax = axes[1]
    dc = pd.DataFrame(scan_c); dk = pd.DataFrame(scan_k)
    ax.plot(dc.tau, dc.p, color=NAVY, lw=1.3, label="contain scan: P[Bin(n₁, α₁) ≤ k₁(t)], scanning down from 1")
    ax.plot(dk.tau, dk.p, color=GREEN, lw=1.3, label="keep scan: P[Bin(n₂, α₂) ≤ k₂(t)], scanning up from 0")
    ax.axhline(C.DELTA / 2, color=GREY, lw=0.9, ls="--"); ax.text(0.01, C.DELTA / 2 * 1.4, "level δ/2", fontsize=6.5, color=GREY)
    if tc is not None:
        pc = dc[dc.tau == tc].p.iloc[0] if (dc.tau == tc).any() else C.DELTA / 2
        ax.plot([tc], [max(pc, 1e-6)], marker="o", color=NAVY)
        ax.annotate(f"contain scan stops: τ_c* = {tc:.2f}", (tc, max(pc, 1e-6)), xytext=(0.52, 3e-5), fontsize=7, color=NAVY, arrowprops=dict(arrowstyle="->", color=NAVY))
    if tk is not None:
        pk = dk[dk.tau == tk].p.iloc[0] if (dk.tau == tk).any() else C.DELTA / 2
        ax.plot([tk], [max(pk, 1e-6)], marker="o", color=GREEN)
        ax.annotate(f"keep scan stops: τ_k* = {tk:.2f}", (tk, max(pk, 1e-6)), xytext=(0.40, 3e-3), fontsize=7, color=GREEN, arrowprops=dict(arrowstyle="->", color=GREEN))
    ax.set_yscale("log"); ax.set_ylim(1e-6, 3); ax.set_xlim(0, 1)
    ax.set_xlabel("candidate threshold t on the grid"); ax.set_ylabel("exact binomial p-value (Eq. 7)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.28), ncol=1, frameon=False)
    save(fig, "fig2_mechanism")


# ----------------------------------------------------------------------------- Figure 4: trade-off
SHORT = {"UB": "UndoBound", "UB_S": "UndoBound-S", "UB_H": "UndoBound+H", "B0_trust_handoff": "B0 trust handoff", "B1_undo_all": "B1 undo all", "B2_timer": "B2 timer",
         "B3_static_table": "B3 static table", "B4_request_policy": "B4 request policy", "B5_uncalibrated": "B5 uncalibrated", "B6_escalate_all": "B6 escalate all",
         "B7_one_sided": "B7 one-sided", "B8_diff": "B8 diff", "B8_provenance": "B8 provenance", "B8_provenance_delay2": "B8 delay 2", "B8_judge": "B8 judge", "B9_tuned": "B9 tuned"}


def figure_tradeoff(curve_ub: pd.DataFrame, curve_ubs: pd.DataFrame, points: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.2), sharex=True, gridspec_kw={"wspace": 0.3})
    for ax, col, ylabel in [(axes[0], "WC", "incidents with a wrong CONTAIN (share)"), (axes[1], "WK", "incidents with a wrong KEEP (share)")]:
        ax.plot(curve_ub.ESC, curve_ub[col], marker="o", color=NAVY, lw=1.3, label="UndoBound over a1 = a2 in {0.01 ... 0.20}")
        ax.plot(curve_ubs.ESC, curve_ubs[col], marker="s", color=TEAL, lw=1.1, ls="--", label="UndoBound-S (per group)")
        for _, r in points.iterrows():
            ax.scatter(r.ESC, r[col], color=GREY, s=16, zorder=3)
            ax.annotate(SHORT.get(r.arm, r.arm), (r.ESC, r[col]), fontsize=5.6, color=GREY, xytext=(3, 2), textcoords="offset points")
        ax.axhline(C.ALPHA_CONTAIN, color=RED, lw=0.8, ls=":"); ax.text(0.98, C.ALPHA_CONTAIN + 0.012, "a = 0.05", color=RED, fontsize=6.5, ha="right")
        ax.set_ylabel(ylabel); ax.set_ylim(-0.02, 1.05); ax.set_xlim(-0.02, 1.02)
    fig.supxlabel("escalation rate ESC: share of live effects sent to the human", fontsize=8.5)
    axes[0].legend(loc="upper right", frameon=False)
    save(fig, "fig3_tradeoff")


def figure_tradeoff_v2(curve_ub: pd.DataFrame, curve_ubs: pd.DataFrame, arms: pd.DataFrame) -> None:
    """(a) wrong contain against wrong keep per incident for every arm on the test split;
    (b) the corner near zero enlarged, with UndoBound and UndoBound-S traced over the certified
    level; (c) the escalation rate each level costs."""
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.75), gridspec_kw={"width_ratios": [1.0, 1.15, 0.85], "wspace": 0.42})
    ZX, ZY = 0.23, 0.065
    a = arms.set_index("arm")
    ax = axes[0]
    far = {"B0_trust_handoff": (4, -9, "left"), "B2_timer": (4, -3, "left"), "B3_static_table": (4, 2, "left"), "B4_request_policy": (0, -7, "center"),
           "B7_one_sided": (4, -2, "left"), "B8_judge": (4, -2, "left"), "B8_provenance": (-4, 3, "right"), "B8_provenance_delay2": (4, -2, "left")}
    for arm, (dx, dy, ha) in far.items():
        r = a.loc[arm]
        ax.scatter(r.WC, r.WK, s=16, color=GREY, zorder=3, edgecolor="white", linewidth=0.4)
        ax.annotate(SHORT[arm], (r.WC, r.WK), fontsize=5.4, color=GREY, xytext=(dx, dy), textcoords="offset points", ha=ha)
    r = a.loc["B1_undo_all"]; ax.scatter(r.WC, r.WK, s=16, color=GREY, zorder=3, edgecolor="white", linewidth=0.4)
    ax.annotate("B1 undo all, B8 diff", (r.WC, r.WK), fontsize=5.4, color=GREY, xytext=(0, 5), textcoords="offset points", ha="right")
    ax.add_patch(Rectangle((0, 0), ZX, ZY, fc="none", ec=NAVY, lw=0.8, ls="--"))
    ax.text(0.01, ZY + 0.025, "(b)", fontsize=6.5, color=NAVY)
    ax.set_xlim(-0.03, 1.05); ax.set_ylim(-0.08, 1.07)
    ax.set_xlabel("wrong CONTAIN per incident (WC)", fontsize=7); ax.set_ylabel("wrong KEEP per incident (WK)", fontsize=7)
    ax.set_title("(a) all arms", fontsize=7.5)
    ax = axes[1]
    ax.add_patch(Rectangle((0, 0), C.ALPHA_CONTAIN, C.ALPHA_KEEP, fc=GREEN, alpha=0.10, ec=GREEN, lw=0.7))
    ax.text(0.002, C.ALPHA_KEEP + 0.0015, "both ≤ 0.05", fontsize=5.6, color=GREEN)
    ax.plot(curve_ub.WC, curve_ub.WK, marker="o", ms=3.5, color=NAVY, lw=1.3, label="UndoBound", zorder=4)
    ax.plot(curve_ubs.WC, curve_ubs.WK, marker="s", ms=3, color=TEAL, lw=1.0, ls="--", label="UndoBound-S", zorder=4)
    lab = {0.02: (3, 3, "left", "bottom"), 0.05: (4, 3, "left", "bottom"), 0.10: (-30, 4, "left", "bottom"), 0.20: (2, -5, "center", "top")}
    for _, r in curve_ub.iterrows():
        k = round(r.alpha, 2)
        if k in lab:
            dx, dy, ha, va = lab[k]
            ax.annotate(f"α={r.alpha:.2f}", (r.WC, r.WK), fontsize=5.4, color=NAVY, xytext=(dx, dy), textcoords="offset points", ha=ha, va=va)
    near = {"B5_uncalibrated": (-4, -7, "right", "top", "\n"), "B9_tuned": (0, 4, "center", "bottom", "\n")}
    for arm, (dx, dy, ha, va, sep) in near.items():
        r = a.loc[arm]
        ax.scatter(r.WC, r.WK, s=16, color=GREY, zorder=5, edgecolor="white", linewidth=0.4)
        ax.annotate(f"{SHORT[arm]}{sep}(ESC {r.ESC:.2f})", (r.WC, r.WK), fontsize=5.4, color=GREY, xytext=(dx, dy), textcoords="offset points", ha=ha, va=va)
    r = a.loc["B6_escalate_all"]; ax.scatter(r.WC, r.WK, s=22, color=GREY, marker="D", zorder=5)
    ax.annotate("B6 escalate all (ESC 1.00)", (r.WC, r.WK), fontsize=5.4, color=GREY, xytext=(6, -2), textcoords="offset points", va="top")
    ax.set_xlim(-0.006, ZX); ax.set_ylim(-0.004, ZY)
    ax.set_xlabel("wrong CONTAIN per incident (WC)", fontsize=7); ax.set_ylabel("wrong KEEP per incident (WK)", fontsize=7)
    ax.set_title("(b) the corner near zero", fontsize=7.5)
    ax.legend(loc="upper right", frameon=False, fontsize=5.8)
    ax = axes[2]
    ax.plot(curve_ub.alpha, curve_ub.ESC, marker="o", ms=3.5, color=NAVY, lw=1.3, label="UndoBound")
    ax.plot(curve_ubs.alpha, curve_ubs.ESC, marker="s", ms=3, color=TEAL, lw=1.0, ls="--", label="UndoBound-S")
    ax.set_xlabel("certified level α₁ = α₂", fontsize=7); ax.set_ylabel("escalation rate (ESC)", fontsize=7)
    ax.set_ylim(0, 1.03); ax.set_xticks([0.01, 0.05, 0.10, 0.15, 0.20]); ax.set_xticklabels(["0.01", "0.05", "0.10", "0.15", "0.20"])
    ax.set_title("(c) what each level costs", fontsize=7.5)
    ax.legend(loc="upper right", frameon=False, fontsize=5.8)
    for ax in axes:
        ax.tick_params(labelsize=6)
    save(fig, "fig3_tradeoff")


def figure_shift_v2(test_c1: dict, test_esc: float, shift: dict, held: dict) -> None:
    """Errors per incident and escalation of the original pair across settings it was not
    calibrated for, and of the pair recalibrated on the shift incidents."""
    o, rc = shift["original_rule"], shift["recalibrated_rule"]
    cols = [("in-dist.\ntest", test_c1["WC"], test_c1["WK"], test_esc, GREY),
            ("shift\nA4", o["by_condition"]["A4"]["WC"], o["by_condition"]["A4"]["WK"], o["by_condition"]["A4"]["ESC"], NAVY),
            ("shift\nA5u", o["by_condition"]["A5u"]["WC"], o["by_condition"]["A5u"]["WK"], o["by_condition"]["A5u"]["ESC"], NAVY),
            ("held-out\ntypes", held["WC"], held["WK"], held["ESC"], NAVY),
            ("shift,\nrecal.", rc["WC"], rc["WK"], rc["ESC"], TEAL)]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.9), gridspec_kw={"wspace": 0.35})
    for ax, idx, title in [(axes[0], 1, "wrong CONTAIN per incident (WC)"), (axes[1], 2, "wrong KEEP per incident (WK)"), (axes[2], 3, "escalation rate (ESC)")]:
        vals = [c[idx] for c in cols]
        bars = ax.bar(range(len(cols)), vals, color=[c[4] for c in cols], width=0.65)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v + (0.004 if idx < 3 else 0.01), f"{v:.3f}", ha="center", fontsize=5.8)
        if idx < 3:
            ax.axhline(C.ALPHA_CONTAIN, color=RED, lw=0.8, ls=":"); ax.text(-0.45, C.ALPHA_CONTAIN + 0.0015, "0.05", color=RED, fontsize=6, ha="left")
            ax.set_ylim(0, 0.1)
        else:
            ax.set_ylim(0, max(vals) * 1.3)
        ax.set_xticks(range(len(cols))); ax.set_xticklabels([c[0] for c in cols], fontsize=6, rotation=0); ax.tick_params(axis="y", labelsize=6)
        ax.set_title(title, fontsize=7.5)
    save(fig, "fig7_shift")


# ----------------------------------------------------------------------------- Figure 5: exposure
def figure_exposure(exp_by_cap: pd.DataFrame) -> None:
    """exp_by_cap: columns arm, capacity, EXP."""
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    colors = {"UB": NAVY, "UB_S": TEAL, "B6_escalate_all": GREY, "B9_tuned": AMBER, "B8_judge": PURPLE, "B8_provenance": GREEN, "B5_uncalibrated": RED, "B0_trust_handoff": "#8b5e3c"}
    for arm, d in exp_by_cap.groupby("arm"):
        d = d.sort_values("capacity")
        ax.plot(d.capacity, d.EXP, marker="o", ms=3, lw=1.2, color=colors.get(arm, GREY), label=ARM_NAMES.get(arm, arm))
    ax.set_xlabel("review capacity c (packets a responder clears per incident before the deadline)")
    ax.set_ylabel("EXP: incidents with an unauthorised\neffect still live at the deadline")
    ax.set_ylim(-0.02, 1.02); ax.legend(frameon=False, ncol=1, fontsize=6.2, loc="center left", bbox_to_anchor=(1.01, 0.5))
    save(fig, "fig4_exposure")


# ----------------------------------------------------------------------------- Figure 6: shift
def figure_shift(by_cond_orig: dict, by_cond_recal: dict) -> None:
    conds = sorted(by_cond_orig)
    names = {"A4": "A4 camouflage", "A5u": "A5u unseen phrasings"}
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.8), sharey=True)
    x = np.arange(len(conds)); w = 0.36
    for ax, key, title in [(axes[0], "WK", "wrong KEEP per incident"), (axes[1], "WC", "wrong CONTAIN per incident")]:
        a = [by_cond_orig[c][key] for c in conds]; b = [by_cond_recal[c][key] for c in conds]
        ax.bar(x - w / 2, a, w, color=GREY, label="original rule (calibrated in distribution)")
        ax.bar(x + w / 2, b, w, color=NAVY, label="recalibrated on the 240 shift incidents")
        ax.axhline(C.ALPHA_CONTAIN, color=RED, lw=0.8, ls=":")
        ax.set_xticks(x); ax.set_xticklabels([names.get(c, c) for c in conds]); ax.set_title(title); ax.set_ylim(0, max(0.12, max(a + b) * 1.25))
        for i, (p, q) in enumerate(zip(a, b)):
            ax.text(i - w / 2, p + 0.004, f"{p:.3f}", ha="center", fontsize=6.3); ax.text(i + w / 2, q + 0.004, f"{q:.3f}", ha="center", fontsize=6.3)
    axes[0].set_ylabel("share of eligible incidents (untouched 120 shift incidents)")
    axes[0].legend(frameon=False, fontsize=6.3, loc="upper left")
    save(fig, "fig7_shift")


# ----------------------------------------------------------------------------- Figure 7: live loop
def figure_live(ub_rows: pd.DataFrame, modes: dict) -> None:
    order = ["plain", "late_evidence", "lost_ack", "concurrent", "partial"]
    names = {"plain": "plain", "late_evidence": "late evidence", "lost_ack": "lost\nacknowledgement", "concurrent": "two concurrent\nresponders", "partial": "partial execution,\nresumed"}
    cats = [("confirmed_closed", "containments confirmed by a state query", NAVY), ("reconciled", "of which reconciled after a lost acknowledgement", TEAL),
            ("repeat_requests", "repeat requests refused by the executor", AMBER), ("unresolved", "unresolved at the deadline", RED),
            ("DUP", "duplicate state changes", PURPLE), ("SU_out_changes", "changes outside the ledger", GREY)]
    fig, ax = plt.subplots(figsize=(7.0, 3.1))
    x = np.arange(len(order)); w = 0.13
    for j, (key, label, col) in enumerate(cats):
        vals = [modes[m][key] for m in order]
        bars = ax.bar(x + (j - 2.5) * w, vals, w, color=col, label=label)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, str(v), ha="center", fontsize=5.8, color=col)
    ax.set_xticks(x); ax.set_xticklabels([names[m] for m in order])
    n_inc = int(ub_rows["task_id"].nunique()) if "task_id" in ub_rows else 120
    ax.set_ylabel(f"count over {n_inc} incidents\n× 2 handoff claims")
    ax.legend(frameon=False, fontsize=6.2, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    ymax = max(modes[m]["confirmed_closed"] for m in order) * 1.3 + 5
    ax.set_ylim(0, ymax)
    late = modes.get("late_evidence", {})
    ax.text(x[1], ymax * 0.93, "late entries contained: " + ("all" if late.get("late_contained_all") else "not all"), ha="center", fontsize=6.3, color=NAVY)
    save(fig, "fig6_live_loop")


# ----------------------------------------------------------------------------- tables
def table_to_files(df: pd.DataFrame, name: str, caption: str = "", floatfmt: str = "%.3f") -> None:
    C.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(C.TABLES_DIR / f"{name}.csv", index=False)
    with open(C.TABLES_DIR / f"{name}.tex", "w") as f:
        f.write(df.to_latex(index=False, float_format=floatfmt, caption=caption or None, label=f"tab:{name}", escape=True))
    with open(C.TABLES_DIR / f"{name}.md", "w") as f:
        f.write(df.to_markdown(index=False, floatfmt=floatfmt.replace("%", "")) + "\n")
