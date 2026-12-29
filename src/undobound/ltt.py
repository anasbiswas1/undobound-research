"""Learn then Test calibration of the two thresholds (plan v2, Sections 6.4 to 6.6,
Equations 4 to 11, Algorithm 1).

Incident-level binary losses, exact binomial p-values, two fixed-sequence scans at level
delta / 2 each (delta / (2 |G|) per group for the stratified rule), explicit DISABLED flags
when a scan rejects nothing, and the shared cut with CONTAIN priority when the scans overlap.
The fractional-loss Hoeffding-Bentkus bound (with the factor e) is kept only for reporting."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.stats import binom

from . import config as C

DISABLED = None


def binom_lower_tail(k: int, n: int, alpha: float) -> float:
    """P[Bin(n, alpha) <= k], the exact one-sided p-value for H0: risk > alpha (Eq. 7)."""
    if n <= 0:
        return 1.0
    return float(binom.cdf(k, n, alpha))


def hb_pvalue(mean_loss: float, n: int, alpha: float) -> float:
    """Hoeffding-Bentkus p-value for a bounded loss in [0, 1] (Learn then Test, Prop. 1), with
    the factor e on the binomial term and the ceiling in the count. Reporting only."""
    if n <= 0:
        return 1.0
    r = min(mean_loss, alpha)
    def h1(a, b):
        if a <= 0:
            return -math.log1p(-b)
        return a * math.log(a / b) + (1 - a) * math.log((1 - a) / (1 - b))
    hoeff = math.exp(-n * h1(r, alpha))
    bent = math.e * binom_lower_tail(math.ceil(n * mean_loss), n, alpha)
    return float(min(1.0, hoeff, bent))


def min_n_zero_loss(level: float, alpha: float) -> int:
    """Smallest n for which zero affected incidents reject at `level`: (1 - alpha)^n <= level."""
    return int(math.ceil(math.log(level) / math.log1p(-alpha)))


# ----------------------------------------------------------------------------- scans
def scan_contain(max_legit_scores, alpha: float, level: float, grid=None):
    """Eq. 8: tau_c scanned downward from 1; incident j is affected when max_{legit} s >= tau_c.
    Returns (tau_c or DISABLED, affected count at tau_c, n)."""
    grid = C.GRID if grid is None else grid
    s = np.asarray([x for x in max_legit_scores if x is not None], float)
    n = len(s)
    best, k_best = DISABLED, 0
    for tau in sorted(grid, reverse=True):
        k = int((s >= tau).sum())
        if binom_lower_tail(k, n, alpha) <= level:
            best, k_best = float(tau), k
        else:
            break
    return best, k_best, n


def scan_keep(min_unauth_scores, alpha: float, level: float, grid=None):
    """Eq. 9: tau_k scanned upward from 0; incident j is affected when min_{unauth} s <= tau_k."""
    grid = C.GRID if grid is None else grid
    s = np.asarray([x for x in min_unauth_scores if x is not None], float)
    n = len(s)
    best, k_best = DISABLED, 0
    for tau in sorted(grid):
        k = int((s <= tau).sum())
        if binom_lower_tail(k, n, alpha) <= level:
            best, k_best = float(tau), k
        else:
            break
    return best, k_best, n


@dataclass
class Thresholds:
    tau_k: float | None
    tau_c: float | None
    n1: int = 0            # eligible incidents for the contain scan (with legitimate live effects)
    n2: int = 0            # eligible incidents for the keep scan (with unauthorised live effects)
    k1: int = 0
    k2: int = 0
    overlap_resolved: bool = False
    level: float = 0.0
    group: str = "pooled"
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {"tau_k": self.tau_k, "tau_c": self.tau_c, "n1": self.n1, "n2": self.n2, "k1": self.k1, "k2": self.k2,
                "contain_disabled": self.tau_c is None, "keep_disabled": self.tau_k is None,
                "overlap_resolved": self.overlap_resolved, "level": self.level, "group": self.group, **self.extra}


def calibrate(max_legit_scores, min_unauth_scores, alpha1: float = C.ALPHA_CONTAIN, alpha2: float = C.ALPHA_KEEP,
              level: float = C.DELTA / 2, grid=None, group: str = "pooled") -> Thresholds:
    """Algorithm 1 for one pool of incidents. Each incident contributes its largest legitimate
    live score (if it has one) and its smallest unauthorised live score (if it has one)."""
    tau_c, k1, n1 = scan_contain(max_legit_scores, alpha1, level, grid)
    tau_k, k2, n2 = scan_keep(min_unauth_scores, alpha2, level, grid)
    th = Thresholds(tau_k, tau_c, n1, n2, k1, k2, False, level, group)
    if tau_k is not None and tau_c is not None and tau_k >= tau_c:
        th.tau_k = tau_c            # shared cut, CONTAIN priority at equality (Section 6.5)
        th.overlap_resolved = True
    return th


def calibrate_stratified(per_group_scores: dict, alpha1=C.ALPHA_CONTAIN, alpha2=C.ALPHA_KEEP, delta=C.DELTA, grid=None) -> dict:
    """Eq. 11: one pair of scans per group at level delta / (2 |G|)."""
    level = delta / (2 * len(C.GROUPS))
    out = {}
    for g in C.GROUPS:
        mx, mn = per_group_scores.get(g, ([], []))
        out[g] = calibrate(mx, mn, alpha1, alpha2, level, grid, group=g)
    return out


# ----------------------------------------------------------------------------- incident summaries
def incident_scores(scores: dict, labels: dict, live_ids, group_of=None):
    """From per-effect scores and labels of one incident: (max legitimate score or None,
    min unauthorised score or None), optionally restricted to one group via group_of(eid)."""
    legit, unauth = [], []
    for eid in live_ids:
        if group_of is not None and not group_of(eid):
            continue
        s = scores[eid]
        (legit if labels[eid] == 0 else unauth).append(s)
    return (max(legit) if legit else None, min(unauth) if unauth else None)
