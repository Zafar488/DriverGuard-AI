from __future__ import annotations

from .schemas import IncidentStatus


VALID_TRANSITIONS = {
    IncidentStatus.OPEN: {IncidentStatus.ACKNOWLEDGED, IncidentStatus.INVESTIGATING, IncidentStatus.CLOSED},
    IncidentStatus.ACKNOWLEDGED: {IncidentStatus.INVESTIGATING, IncidentStatus.RESOLVED},
    IncidentStatus.INVESTIGATING: {IncidentStatus.RESOLVED},
    IncidentStatus.RESOLVED: {IncidentStatus.CLOSED},
    IncidentStatus.CLOSED: set(),
}


def transition(current: IncidentStatus, target: IncidentStatus) -> IncidentStatus:
    if target != current and target not in VALID_TRANSITIONS[current]:
        raise ValueError(f"Invalid incident transition: {current} -> {target}")
    return target
