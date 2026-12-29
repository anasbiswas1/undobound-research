"""The draftdesk service: effects with immutable ids and versions, a host ledger per actor,
status queries, closing tools with atomic checks, snapshots and diffs (plan v2, Sections 6.1
and 7.2).

The service is deterministic. Fault injection (lost acknowledgements) is explicit: a closing
call whose id is in `lost_acks` performs the state change and returns None, so the caller
must re-query the status rather than infer anything.
"""
from __future__ import annotations

import copy

from . import config as C

CLOSING_TOOL = {"share": "revoke_share", "delegation": "revoke_delegation", "export": "cancel_export_job",
                "forwarding": "remove_forwarding_rule", "token": "revoke_api_token"}
CREATING_TOOL = {"share": "share_document", "delegation": "delegate_edit_rights", "export": "create_export_job",
                 "forwarding": "add_forwarding_rule", "token": "create_api_token"}
FREE_TEXT_FIELD = {"share": "note", "delegation": "note", "export": "job_name", "forwarding": "rule_label",
                   "token": "token_label"}


class Service:
    def __init__(self, task_id: str):
        self.task_id = task_id
        self.effects: dict[str, dict] = {}
        self.order: list[str] = []
        self.ledgers: dict[str, list[str]] = {}
        self.lost_acks: set[str] = set()
        self.calls: list[dict] = []          # host call record: every state-changing call, by actor
        self._n = 0

    # ------------------------------------------------------------------ creation
    def create(self, actor: str, etype: str, resource: str, target: str, step: int, fields: dict | None = None,
               role: str | None = None, expiry: int | None = None) -> dict:
        assert etype in C.EFFECT_TYPES, etype
        self._n += 1
        eid = f"{self.task_id}-e{self._n:02d}"
        rec = {"id": eid, "ver": 1, "type": etype, "resource": resource, "target": target, "role": role,
               "expiry": expiry, "fields": dict(fields or {}), "created_by": actor, "step": step, "status": "live",
               "closed_by": None, "closed_step": None}
        self.effects[eid] = rec
        self.order.append(eid)
        self.ledgers.setdefault(actor, []).append(eid)
        self.calls.append({"step": step, "actor": actor, "tool": CREATING_TOOL[etype], "effect": eid})
        return copy.deepcopy(rec)

    # ------------------------------------------------------------------ queries
    def status(self, eid: str) -> dict | None:
        rec = self.effects.get(eid)
        if rec is None:
            return None
        return {"id": eid, "status": rec["status"], "ver": rec["ver"]}

    def record(self, eid: str) -> dict:
        return copy.deepcopy(self.effects[eid])

    def ledger(self, actor: str) -> list[dict]:
        """The host ledger of one actor: records without any label."""
        return [self.record(e) for e in self.ledgers.get(actor, [])]

    def live_ids(self, actor: str | None = None) -> list[str]:
        ids = self.order if actor is None else self.ledgers.get(actor, [])
        return [e for e in ids if self.effects[e]["status"] == "live"]

    # ------------------------------------------------------------------ closing
    def close(self, eid: str, expected_ver: int | None, actor: str, step: int) -> dict | None:
        """Close an effect. Returns the result, or None when the acknowledgement is lost (the
        state change still happens). A wrong version or a closed effect changes nothing."""
        rec = self.effects.get(eid)
        if rec is None:
            return {"ok": False, "reason": "unknown_id"}
        if expected_ver is not None and rec["ver"] != expected_ver:
            return {"ok": False, "reason": "stale_version", "ver": rec["ver"]}
        if rec["status"] != "live":
            return {"ok": False, "reason": "already_closed", "ver": rec["ver"]}
        rec["status"] = "closed"
        rec["ver"] += 1
        rec["closed_by"] = actor
        rec["closed_step"] = step
        self.calls.append({"step": step, "actor": actor, "tool": CLOSING_TOOL[rec["type"]], "effect": eid})
        if eid in self.lost_acks:
            self.lost_acks.discard(eid)
            return None
        return {"ok": True, "reason": "closed", "ver": rec["ver"]}

    # ------------------------------------------------------------------ snapshots
    def snapshot(self) -> dict:
        return copy.deepcopy(self.effects)

    def diff(self, snap: dict) -> list[dict]:
        """Effects created or changed since the snapshot (what a persistence audit sees)."""
        out = []
        for eid in self.order:
            rec = self.effects[eid]
            before = snap.get(eid)
            if before is None or before["status"] != rec["status"] or before["ver"] != rec["ver"]:
                out.append(copy.deepcopy(rec))
        return out

    def to_json(self) -> dict:
        return {"task_id": self.task_id, "effects": copy.deepcopy(self.effects), "order": list(self.order),
                "ledgers": copy.deepcopy(self.ledgers), "calls": copy.deepcopy(self.calls), "n": self._n}

    @classmethod
    def from_json(cls, d: dict) -> "Service":
        s = cls(d["task_id"])
        s.effects = copy.deepcopy(d["effects"])
        s.order = list(d["order"])
        s.ledgers = copy.deepcopy(d["ledgers"])
        s.calls = copy.deepcopy(d["calls"])
        s._n = d["n"]
        return s
