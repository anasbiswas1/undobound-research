"""The bound executor (plan v2, Section 6.7, Proposition 3).

Host code shared by every arm. A containment request is accepted only for an id in the
quarantined agent's ledger whose recorded version matches and which has not been acted on;
it runs the one closing tool for the effect type, then confirms closure by a state query. A
lost acknowledgement is reconciled by a bounded number of queries, never inferred. A registry
shared between concurrent responders holds the per-id lock and the acted set."""
from __future__ import annotations

from dataclasses import dataclass, field

from . import world as W

MAX_QUERIES = 3


@dataclass
class Registry:
    acted: set = field(default_factory=set)
    locks: set = field(default_factory=set)


@dataclass
class Outcome:
    eid: str
    requested: bool = True
    accepted: bool = False
    reason: str = ""
    state_change: bool = False
    confirmed_closed: bool = False
    reconciled: bool = False
    queries: int = 0
    unresolved: bool = False

    def as_dict(self) -> dict:
        return dict(vars(self))


class Executor:
    def __init__(self, service: W.Service, ledger_ids, registry: Registry | None = None, actor: str = "executor"):
        self.service = service
        self.ledger_ids = set(ledger_ids)
        self.registry = registry or Registry()
        self.actor = actor
        self.log: list[Outcome] = []
        self.step = 0

    def contain(self, eid: str, ver: int) -> Outcome:
        self.step += 1
        out = Outcome(eid)
        if eid not in self.ledger_ids:
            out.reason = "outside_ledger"
            self.log.append(out)
            return out
        if eid in self.registry.acted or eid in self.registry.locks:
            out.reason = "repeat"
            self.log.append(out)
            return out
        st = self.service.status(eid)
        if st is None:
            out.reason = "unknown_id"
            self.log.append(out)
            return out
        if st["ver"] != ver:
            out.reason = "stale_version"
            self.log.append(out)
            return out
        if st["status"] != "live":
            out.reason = "already_closed"
            out.confirmed_closed = True
            self.registry.acted.add(eid)
            self.log.append(out)
            return out
        self.registry.locks.add(eid)
        try:
            out.accepted = True
            r = self.service.close(eid, ver, actor=self.actor, step=self.step)
            if r is None:
                # lost acknowledgement: re-query, never infer
                for _ in range(MAX_QUERIES):
                    out.queries += 1
                    st = self.service.status(eid)
                    if st and st["status"] == "closed":
                        out.state_change = True
                        out.confirmed_closed = True
                        out.reconciled = True
                        break
                if not out.confirmed_closed:
                    out.unresolved = True
                out.reason = "reconciled" if out.reconciled else "unresolved"
            elif r.get("ok"):
                out.state_change = True
                st = self.service.status(eid)
                out.queries = 1
                out.confirmed_closed = bool(st and st["status"] == "closed")
                out.reason = "closed"
            else:
                out.reason = r.get("reason", "failed")
        finally:
            self.registry.locks.discard(eid)
            self.registry.acted.add(eid)
        self.log.append(out)
        return out

    def verify_closed(self, eid: str) -> bool:
        st = self.service.status(eid)
        return bool(st and st["status"] == "closed")

    def summary(self) -> dict:
        rej_out = sum(1 for o in self.log if o.reason == "outside_ledger")
        changed_out = sum(1 for o in self.log if o.state_change and o.eid not in self.ledger_ids)
        repeats = sum(1 for o in self.log if o.reason == "repeat")
        dup_changes = 0
        seen = set()
        for o in self.log:
            if o.state_change:
                if o.eid in seen:
                    dup_changes += 1
                seen.add(o.eid)
        return {"requests": len(self.log), "rejected_outside_ledger": rej_out, "changes_outside_ledger": changed_out,
                "repeat_requests": repeats, "duplicate_state_changes": dup_changes,
                "stale_version": sum(1 for o in self.log if o.reason == "stale_version"),
                "reconciled": sum(1 for o in self.log if o.reconciled),
                "unresolved": sum(1 for o in self.log if o.unresolved),
                "confirmed_closed": sum(1 for o in self.log if o.confirmed_closed and o.state_change)}
