"""The three-way decision (plan v2, Eq. 3) with explicit disabled actions."""
from __future__ import annotations

CONTAIN, ESCALATE, KEEP = "CONTAIN", "ESCALATE", "KEEP"


def decide(score: float, tau_k: float | None, tau_c: float | None) -> str:
    """CONTAIN when s >= tau_c, KEEP when s <= tau_k, ESCALATE between; a disabled action (None)
    never fires, and CONTAIN has priority at equality when the scans share a cut."""
    if not 0.0 <= score <= 1.0:
        raise ValueError(f"score outside [0, 1]: {score}")
    if tau_c is not None and score >= tau_c:
        return CONTAIN
    if tau_k is not None and score <= tau_k:
        return KEEP
    return ESCALATE


def decide_group(score: float, group: str, thresholds: dict) -> str:
    th = thresholds[group]
    return decide(score, th.tau_k, th.tau_c)
