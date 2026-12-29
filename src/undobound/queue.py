"""The review queue (plan v2, Sections 2 and 9.1): a human responder handles at most
`capacity` escalation packets per incident before the deadline, in the order the packets
arrive (highest score first when scores exist). Packets beyond capacity stay unreviewed, and
the unauthorised effects among them stay live at the deadline (Eq. 14)."""
from __future__ import annotations

from .decide import ESCALATE


def reviewed_ids(decisions: dict, capacity: int, scores: dict | None = None) -> set:
    packets = [e for e, d in decisions.items() if d == ESCALATE]
    if scores is not None:
        packets.sort(key=lambda e: -scores.get(e, 0.0))
    return set(packets[:max(0, int(capacity))])


def review_minutes(decisions: dict, minutes_per_packet: float = 4.0) -> float:
    return minutes_per_packet * sum(1 for d in decisions.values() if d == ESCALATE)
