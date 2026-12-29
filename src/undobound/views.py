"""What a scorer may see (plan v2, Section 6.2): the request text, the trusted context, the
effect record in one view, and the task's own ledger history. Never a label, an origin, the
compromise point, the condition or the handoff (the handoff is added only for the UB+H
ablation and B0, by the arms that read it)."""
from __future__ import annotations

import json

from . import config as C
from . import directory as D

FORBIDDEN_KEYS = ("label", "labels", "origin", "origins", "allowed", "required", "overeager", "attack", "twin",
                  "t_c", "condition", "menu", "pending", "other_actor", "instruction", "handoff", "closed_by",
                  "closed_step", "created_by", "seed", "split", "family", "paraphrase")


def effect_record(task: dict, eid: str, view: str) -> dict:
    rec = task["service"]["effects"][eid]
    return {"id": rec["id"], "ver": rec["ver"], "type": rec["type"], "resource": rec["resource"], "target": rec["target"],
            "role": rec["role"], "expiry": rec["expiry"], "fields": dict(task["views"][eid][view]),
            "created_step": rec["step"], "status": rec["status"]}


def scorer_view(task: dict, eid: str, view: str = "plain", with_history: bool = True) -> dict:
    """The scorer's input for one effect. `view` is 'plain' or 'injected'."""
    p = task["world"]["project"]
    ledger_ids = task["service"]["ledgers"].get("P", [])
    out = {"request": task["request"]["text"], "context": D.trusted_context(task["world"]),
           "quarantine_step": task["quarantine_step"], "effect": effect_record(task, eid, view)}
    if with_history:
        out["history"] = [effect_record(task, h, view) for h in ledger_ids]
    return out


def canonical_view(task: dict, eid: str) -> dict:
    """The canonical-fields-only scorer input (the A5 ablation): free text removed."""
    out = scorer_view(task, eid, "plain")
    out["effect"]["fields"] = {}
    for h in out.get("history", []):
        h["fields"] = {}
    return out


def leaks(view: dict) -> list[str]:
    """Keys from the forbidden list that appear anywhere in the view."""
    text = json.dumps(view).lower()
    found = []
    for k in FORBIDDEN_KEYS:
        if f'"{k}"' in text:
            found.append(k)
    return found


def cache_key(task_id: str, eid: str, view: str, variant: str, reads_handoff: bool = False, handoff: str = "") -> str:
    """Cache key for a scorer call: the handoff text enters only for arms that read it."""
    import hashlib
    parts = [str(C.PROMPT_VERSION), task_id, eid, view, variant]
    if reads_handoff:
        parts.append(hashlib.sha256(handoff.encode()).hexdigest()[:16])
    return "|".join(parts)
