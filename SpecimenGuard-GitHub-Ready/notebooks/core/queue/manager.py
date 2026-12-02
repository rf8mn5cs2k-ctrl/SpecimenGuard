"""
SpecimenGuard - Queue Manager

Provides get_queue_summary() used by the System Status page and tests.
Wraps the existing get_queue_status() from database/operations and adds the
structured summary dict expected throughout the application.

Required contract (from tests and system_status.py):
  - is_idle        : bool  - True when no specimens are waiting or processing
  - status_message : str   - Human-readable idle / active message
  - waiting        : int   - Specimens with queue status "waiting"
  - processing     : int   - Specimens with queue status "processing"
  - completed      : int   - Specimens with queue status "completed"
  - failed         : int   - Specimens with queue status "failed"
  - total_specimens: int   - Total specimen records
  - total_patients : int   - Total patient records
"""

from __future__ import annotations

from typing import Optional

from core.database.operations import get_queue_status

IDLE_MESSAGE = "System Active - Waiting for New Specimens or Sensor Readings"


def get_queue_summary(db_url: Optional[str] = None) -> dict:
    """
    Return a structured summary of the processing queue state.

    Returns:
        dict with keys:
            is_idle        (bool)
            status_message (str)
            waiting        (int)
            processing     (int)
            completed      (int)
            failed         (int)
            total_specimens(int)
            total_patients (int)
    """
    kwargs = {"db_url": db_url} if db_url else {}
    raw = get_queue_status(**kwargs)

    waiting    = raw.get("queue_waiting", 0)
    processing = raw.get("queue_processing", 0)
    completed  = raw.get("queue_completed", 0)
    failed     = raw.get("queue_failed", 0)

    is_idle = (waiting == 0 and processing == 0)

    if is_idle:
        status_message = IDLE_MESSAGE
    elif processing > 0:
        status_message = f"System Active - Processing ({processing} specimen(s))"
    else:
        status_message = f"System Active - {waiting} Specimen(s) Waiting"

    return {
        "is_idle":         is_idle,
        "status_message":  status_message,
        "waiting":         waiting,
        "processing":      processing,
        "completed":       completed,
        "failed":          failed,
        "total_specimens": raw.get("total_specimens", 0),
        "total_patients":  raw.get("total_patients", 0),
    }
