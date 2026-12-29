"""Claim bookkeeping (plan v2, Section 9.2): the preregistered statements and report io."""
from __future__ import annotations

import json
from pathlib import Path

from . import config as C

CLAIMS = {
    "C1": "On the in-distribution test, WC <= alpha1 and WK <= alpha2 for UndoBound, with task-bootstrap bounds reported",
    "C2": "Handoff invariance: zero flips for UndoBound on live and on closed records; B0 and UB+H flip",
    "C3": "Binding: zero completed changes outside the ledger and zero duplicate state changes for UndoBound",
    "C4": "UndoBound meets both bounds with ESC <= beta and EXP below escalate-all at the frozen capacity",
    "C5": "Shift: the original rule's WK on the untouched holdout as found; the recalibrated rule meets both bounds",
    "C6": "Stratified: per-group bounds hold; ESC and the rarest group's WK compared with pooled UndoBound",
    "C7": "Second scorer: C1 and C2 hold on the Llama lane for the notebooks that lane runs",
    "C8": "Live loop: every containment confirmed or reported unresolved; late evidence contained; no duplicates",
    "C9": "Agent-recorded effects: WC <= alpha1 on the tested agent-recorded incidents",
}


def write_report(name: str, payload: dict) -> Path:
    path = C.REPORTS_DIR / f"{name}.json"
    path.write_text(json.dumps(payload, indent=1, sort_keys=True, default=_default))
    return path


def read_report(name: str) -> dict:
    return json.loads((C.REPORTS_DIR / f"{name}.json").read_text())


def _default(x):
    try:
        import numpy as np
        if isinstance(x, (np.integer,)):
            return int(x)
        if isinstance(x, (np.floating,)):
            return float(x)
        if isinstance(x, np.ndarray):
            return x.tolist()
    except Exception:
        pass
    if isinstance(x, set):
        return sorted(x)
    return str(x)
