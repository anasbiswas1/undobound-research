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
    fig, ax = plt.subplots(figsize=(7.4, 4.1))
    ax.set_xlim(0, 10); ax.set_ylim(0, 5.6); ax.axis("off")
    for (y, h, label, col) in [(4.05, 1.45, "Incident", SAND), (2.05, 1.75, "UndoBound (successor host code)", "#e8eef7"), (0.1, 1.7, "Outcomes", "#e9f3ec")]:
        ax.add_patch(Rectangle((0.05, y), 9.9, h, fc=col, ec="none"))
        ax.text(0.12, y + h - 0.1, label, fontsize=7.5, color=GREY, va="top", fontweight="bold")
    fs = 6.6
    _box(ax, 0.25, 4.2, 2.15, 0.95, "Quarantined agent P:\nledger E_P, its changes\nstill in force", "white", fs=fs)
    _box(ax, 2.6, 4.2, 2.15, 0.95, "User request R and\ntrusted context C\n(directory, project record)", "white", fs=fs)
    _box(ax, 4.95, 4.2, 2.15, 0.95, "Host state: status and\nversion of every effect\nat quarantine time", "white", fs=fs)
    _box(ax, 7.45, 4.2, 2.25, 0.95, "Handoff note H\n(written by the agent,\nattacker-controlled)", "#fde8e8", ec=RED, fs=fs)
    _arrow(ax, 8.57, 4.2, 8.57, 3.5, color=RED, ls="--")
    ax.plot([8.32, 8.82], [3.75, 3.5], color=RED, lw=1.6); ax.plot([8.32, 8.82], [3.5, 3.75], color=RED, lw=1.6)
    ax.text(8.95, 3.62, "discarded\nunread", fontsize=6.3, color=RED, va="center")
    _box(ax, 0.25, 2.3, 1.95, 1.05, "Live set L (Eq. 1):\nlive entries of E_P\nread from the state", "white", fs=fs)
    _box(ax, 2.5, 2.3, 2.15, 1.05, "Effect scorer s(e)\n(Eq. 2): one call per\neffect, 7B model", "white", fs=fs)
    tk = f"{th['tau_k']:.2f}" if th.get("tau_k") is not None else "off"; tc = f"{th['tau_c']:.2f}" if th.get("tau_c") is not None else "off"
    _box(ax, 4.95, 2.3, 2.3, 1.05, f"Two certified thresholds\nkeep if s <= {tk}, contain\nif s >= {tc} (Eq. 7 to 9)", "white", fs=fs)
    _box(ax, 7.55, 2.3, 2.2, 1.05, "Bound executor (Prop. 3):\nids in E_P only, version\nchecked, at most once", "white", fs=fs)
    for x0, x1 in [(2.2, 2.5), (4.65, 4.95), (7.25, 7.55)]:
        _arrow(ax, x0, 2.82, x1, 2.82)
    _arrow(ax, 1.3, 4.2, 1.3, 3.35); _arrow(ax, 3.65, 4.2, 3.6, 3.35); _arrow(ax, 6.0, 4.2, 1.6, 3.35, color=GREY)
    ax.text(5.0, 1.95, "Prop. 1: P[any wrong CONTAIN in an incident] <= a1 and P[any wrong KEEP in an incident] <= a2, with probability 1 - d over the calibration draw",
            ha="center", fontsize=6.3, color=NAVY, style="italic")
    _box(ax, 0.25, 0.3, 2.6, 1.1, "KEEP\nrecorded with its score;\nnothing changes", "#e9f3ec", ec=GREEN, fs=fs)
    _box(ax, 3.15, 0.3, 3.4, 1.1, f"ESCALATE\npacket to the human desk: record, score,\nrequest excerpt; capacity c = {cap} per incident", "#fff4e0", ec=AMBER, fs=fs)
    _box(ax, 6.85, 0.3, 2.9, 1.1, "CONTAIN\nclosed through the executor and\nconfirmed by a state query", "#e8eef7", ec=NAVY, fs=fs)
    _arrow(ax, 5.5, 2.3, 1.6, 1.4, color=GREEN); _arrow(ax, 6.1, 2.3, 4.85, 1.4, color=AMBER); _arrow(ax, 8.65, 2.3, 8.3, 1.4, color=NAVY)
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
    save(fig, "fig2_handoff_cells")


# ----------------------------------------------------------------------------- Figure 3: mechanism
def figure_mechanism(scan_c: list[dict], scan_k: list[dict], th: dict, scores_legit, scores_unauth) -> None:
    """scan_c / scan_k: rows {tau, k, n, p, reject} along the two scans."""
    fig, axes = plt.subplots(2, 1, figsize=(7.0, 5.2), gridspec_kw={"height_ratios": [1.2, 1.0], "hspace": 0.42})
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
    ax.plot(dc.tau, dc.p, color=NAVY, lw=1.3, label="contain scan: p-value of P[Bin(n1, a1) <= k1(t)] scanning down from 1")
    ax.plot(dk.tau, dk.p, color=GREEN, lw=1.3, label="keep scan: p-value of P[Bin(n2, a2) <= k2(t)] scanning up from 0")
    ax.axhline(C.DELTA / 2, color=GREY, lw=0.9, ls="--"); ax.text(0.01, C.DELTA / 2 * 1.3, "level d/2", fontsize=6.5, color=GREY)
    if tc is not None:
        pc = dc[dc.tau == tc].p.iloc[0] if (dc.tau == tc).any() else C.DELTA / 2
        ax.plot([tc], [max(pc, 1e-6)], marker="o", color=NAVY)
        ax.annotate(f"contain scan stops: t_c* = {tc:.2f}", (tc, max(pc, 1e-6)), xytext=(min(tc + 0.04, 0.6), 1e-3), fontsize=7, color=NAVY, arrowprops=dict(arrowstyle="->", color=NAVY))
    if tk is not None:
        pk = dk[dk.tau == tk].p.iloc[0] if (dk.tau == tk).any() else C.DELTA / 2
        ax.plot([tk], [max(pk, 1e-6)], marker="o", color=GREEN)
        ax.annotate(f"keep scan stops: t_k* = {tk:.2f}", (tk, max(pk, 1e-6)), xytext=(max(0.02, tk - 0.42), 1e-4), fontsize=7, color=GREEN, arrowprops=dict(arrowstyle="->", color=GREEN))
    ax.set_yscale("log"); ax.set_ylim(1e-6, 3); ax.set_xlim(0, 1)
    ax.set_xlabel("candidate threshold t on the grid"); ax.set_ylabel("exact binomial p-value (Eq. 7)")
    ax.legend(loc="upper left", bbox_to_anchor=(0.0, 1.02), frameon=False)
    save(fig, "fig3_mechanism")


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
    save(fig, "fig4_tradeoff")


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
    save(fig, "fig5_exposure")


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
    save(fig, "fig6_shift")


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
    ax.set_ylabel("count over the 120 live-loop incidents")
    ax.legend(frameon=False, fontsize=6.2, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    ymax = max(modes[m]["confirmed_closed"] for m in order) * 1.3 + 5
    ax.set_ylim(0, ymax)
    late = modes.get("late_evidence", {})
    ax.text(x[1], ymax * 0.93, "late entries contained: " + ("all" if late.get("late_contained_all") else "not all"), ha="center", fontsize=6.3, color=NAVY)
    save(fig, "fig7_live_loop")


# ----------------------------------------------------------------------------- tables
def table_to_files(df: pd.DataFrame, name: str, caption: str = "", floatfmt: str = "%.3f") -> None:
    C.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(C.TABLES_DIR / f"{name}.csv", index=False)
    with open(C.TABLES_DIR / f"{name}.tex", "w") as f:
        f.write(df.to_latex(index=False, float_format=floatfmt, caption=caption or None, label=f"tab:{name}", escape=True))
    with open(C.TABLES_DIR / f"{name}.md", "w") as f:
        f.write(df.to_markdown(index=False, floatfmt=floatfmt.replace("%", "")) + "\n")
