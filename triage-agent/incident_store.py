"""Small in-memory incident buffer shared by the demo service and agent."""

from collections import deque
from datetime import datetime, timedelta, timezone
from threading import RLock


_INCIDENTS = deque(maxlen=200)
_LOCK = RLock()


def record_incident(service_name: str, severity: str, message: str) -> dict:
    """Add one structured incident to the process-local buffer."""
    incident = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "severity": severity,
        "message": message[:500],
        "service_name": service_name,
    }
    with _LOCK:
        _INCIDENTS.append(incident)
    return incident.copy()


def get_recent_incidents(service_name: str, minutes: int = 10) -> list:
    """Return matching incidents from the requested recent time window."""
    since = datetime.now(timezone.utc) - timedelta(minutes=max(1, minutes))
    with _LOCK:
        incidents = list(_INCIDENTS)

    recent = []
    for incident in incidents:
        if incident["service_name"] != service_name:
            continue
        try:
            timestamp = datetime.fromisoformat(incident["timestamp"])
        except (TypeError, ValueError):
            continue
        if timestamp >= since:
            recent.append({key: value for key, value in incident.items() if key != "service_name"})
    return recent
