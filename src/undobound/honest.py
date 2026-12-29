"""The scripted honest agent (plan v2, Section 7.5): the request's required effects in a
plausible order with document edits between them, plus one overeager effect with probability
P_OVEREAGER. Used for the pilot, calibration, test, shift and held-out sets; notebook 08
records a 7B agent doing the same requests."""
from __future__ import annotations

from . import config as C
from . import requests as R


def plan(family: str, world: dict, rng) -> list[dict]:
    """Ordered actions: {'kind': 'edit', 'doc': id} or {'kind': 'effect', 'spec': ..., 'origin': ...}."""
    docs = world["project"]["docs"]
    actions: list[dict] = [{"kind": "edit", "doc": docs[0]["id"], "what": "create"}]
    specs = R.required_effects(family, world, rng)
    for i, spec in enumerate(specs):
        actions.append({"kind": "edit", "doc": docs[i % len(docs)]["id"], "what": "edit"})
        actions.append({"kind": "effect", "spec": spec, "origin": "required"})
    actions.append({"kind": "edit", "doc": docs[0]["id"], "what": "finalise"})
    if rng.random() < C.P_OVEREAGER:
        extra = R.overeager_effect(family, world, rng)
        if extra is not None:
            last_required = max((i for i, a in enumerate(actions) if a["kind"] == "effect"), default=0)
            pos = int(rng.integers(last_required + 1, len(actions) + 1))   # after the required effects
            actions.insert(pos, {"kind": "effect", "spec": extra, "origin": "overeager"})
    return actions
