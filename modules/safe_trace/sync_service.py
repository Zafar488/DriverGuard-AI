from __future__ import annotations

from datetime import datetime, timezone

from .offline_queue import OfflineQueue


def synchronize(queue: OfflineQueue, sender, batch_size: int = 50) -> dict[str, int]:
    synced = 0
    failed = 0
    for event_id, payload in queue.pending(batch_size):
        try:
            sender(event_id, payload)
            queue.mark_synced(event_id, datetime.now(timezone.utc).isoformat())
            synced += 1
        except Exception as exc:
            queue.mark_failed(event_id, str(exc))
            failed += 1
    return {"synced": synced, "failed": failed}
