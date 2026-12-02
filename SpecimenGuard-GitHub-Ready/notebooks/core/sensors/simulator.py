"""
SpecimenGuard – Simulated Sensor Module (Phase 3)

ALL readings produced here are SIMULATED.
Every row stored in the DB must display:
  "SIMULATED SENSOR DATA – NOT A REAL HARDWARE MEASUREMENT"

Thresholds used below are configurable DEMONSTRATION settings,
not validated clinical values.
"""

from __future__ import annotations

import logging
import random
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from core.database.models import SensorReading, Specimen, get_session
from core.database.operations import log_audit, log_system_event

logger = logging.getLogger(__name__)

SIMULATED_DISCLAIMER = "SIMULATED SENSOR DATA – NOT A REAL HARDWARE MEASUREMENT"

# ---------------------------------------------------------------------------
# Demo thresholds (configurable, NOT validated clinical limits)
# ---------------------------------------------------------------------------
DEMO_THRESHOLDS = {
    "temperature_min_c": 2.0,
    "temperature_max_c": 8.0,
    "humidity_min_pct": 20.0,
    "humidity_max_pct": 80.0,
    "max_transport_minutes": 120.0,
    "max_storage_minutes": 480.0,
}


def _is_abnormal(reading: dict) -> bool:
    t = reading.get("temperature_celsius")
    h = reading.get("humidity_percent")
    tr = reading.get("transport_duration_minutes")
    st = reading.get("storage_duration_minutes")

    if t is not None:
        if t < DEMO_THRESHOLDS["temperature_min_c"] or t > DEMO_THRESHOLDS["temperature_max_c"]:
            return True
    if h is not None:
        if h < DEMO_THRESHOLDS["humidity_min_pct"] or h > DEMO_THRESHOLDS["humidity_max_pct"]:
            return True
    if tr is not None and tr > DEMO_THRESHOLDS["max_transport_minutes"]:
        return True
    if st is not None and st > DEMO_THRESHOLDS["max_storage_minutes"]:
        return True
    return False


# ---------------------------------------------------------------------------
# Generate a single simulated reading
# ---------------------------------------------------------------------------

def generate_simulated_reading(scenario: str = "normal") -> dict:
    """
    Return a dict of simulated sensor values.
    scenario: "normal" | "abnormal_temp" | "abnormal_time" | "random"
    """
    if scenario == "normal":
        temp = round(random.uniform(3.0, 7.0), 1)
        humidity = round(random.uniform(30.0, 70.0), 1)
        transport = round(random.uniform(10.0, 60.0), 1)
        storage = round(random.uniform(30.0, 240.0), 1)
    elif scenario == "abnormal_temp":
        temp = round(random.choice([
            random.uniform(-5.0, 1.9),
            random.uniform(8.1, 25.0),
        ]), 1)
        humidity = round(random.uniform(30.0, 70.0), 1)
        transport = round(random.uniform(10.0, 60.0), 1)
        storage = round(random.uniform(30.0, 240.0), 1)
    elif scenario == "abnormal_time":
        temp = round(random.uniform(3.0, 7.0), 1)
        humidity = round(random.uniform(30.0, 70.0), 1)
        transport = round(random.uniform(130.0, 300.0), 1)
        storage = round(random.uniform(500.0, 900.0), 1)
    else:  # random
        temp = round(random.uniform(-2.0, 25.0), 1)
        humidity = round(random.uniform(10.0, 95.0), 1)
        transport = round(random.uniform(5.0, 300.0), 1)
        storage = round(random.uniform(10.0, 1000.0), 1)

    reading = {
        "temperature_celsius": temp,
        "humidity_percent": humidity,
        "transport_duration_minutes": transport,
        "storage_duration_minutes": storage,
    }
    return reading


# ---------------------------------------------------------------------------
# Save a reading to the database
# ---------------------------------------------------------------------------

def save_sensor_reading(
    specimen_id_str: str,
    temperature_celsius: Optional[float] = None,
    humidity_percent: Optional[float] = None,
    transport_duration_minutes: Optional[float] = None,
    storage_duration_minutes: Optional[float] = None,
    sensor_source: str = "simulated_ui",
    notes: str = "",
    db_url: Optional[str] = None,
) -> dict:
    """
    Persist a simulated sensor reading linked to the given specimen_id string.
    Returns a summary dict. Raises ValueError if specimen not found.
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        specimen = session.query(Specimen).filter_by(specimen_id=specimen_id_str).first()
        if not specimen:
            raise ValueError(f"Specimen '{specimen_id_str}' not found.")

        reading_dict = {
            "temperature_celsius": temperature_celsius,
            "humidity_percent": humidity_percent,
            "transport_duration_minutes": transport_duration_minutes,
            "storage_duration_minutes": storage_duration_minutes,
        }
        abnormal = _is_abnormal(reading_dict)

        full_note = SIMULATED_DISCLAIMER
        if notes:
            full_note += f" | {notes}"

        row = SensorReading(
            specimen_id=specimen.id,
            temperature_celsius=temperature_celsius,
            humidity_percent=humidity_percent,
            transport_duration_minutes=transport_duration_minutes,
            storage_duration_minutes=storage_duration_minutes,
            is_abnormal=abnormal,
            is_simulated=True,
            sensor_source=sensor_source,
            notes=full_note,
        )
        session.add(row)

        log_audit(
            session,
            action="sensor_reading_added",
            entity_type="specimen",
            entity_id=specimen_id_str,
            details={
                "temperature": temperature_celsius,
                "humidity": humidity_percent,
                "transport_min": transport_duration_minutes,
                "storage_min": storage_duration_minutes,
                "abnormal": abnormal,
            },
        )

        if abnormal:
            log_system_event(
                session,
                event_type="sensor_abnormal_reading",
                severity="warning",
                message=f"Abnormal simulated sensor reading for specimen {specimen_id_str}.",
                entity_type="specimen",
                entity_id=specimen_id_str,
            )

        session.commit()
        session.refresh(row)

        return {
            "id": row.id,
            "specimen_id": specimen_id_str,
            "temperature_celsius": row.temperature_celsius,
            "humidity_percent": row.humidity_percent,
            "transport_duration_minutes": row.transport_duration_minutes,
            "storage_duration_minutes": row.storage_duration_minutes,
            "is_abnormal": row.is_abnormal,
            "is_simulated": row.is_simulated,
            "reading_timestamp": row.reading_timestamp.isoformat(),
            "disclaimer": SIMULATED_DISCLAIMER,
        }
    except ValueError:
        session.rollback()
        raise
    except Exception as exc:
        session.rollback()
        logger.error(f"Error saving sensor reading: {exc}")
        raise
    finally:
        session.close()


# ---------------------------------------------------------------------------
# List readings for a specimen
# ---------------------------------------------------------------------------

def list_sensor_readings(
    specimen_id_str: str, limit: int = 50, db_url: Optional[str] = None
) -> list[dict]:
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        specimen = session.query(Specimen).filter_by(specimen_id=specimen_id_str).first()
        if not specimen:
            return []
        rows = (
            session.query(SensorReading)
            .filter_by(specimen_id=specimen.id)
            .order_by(SensorReading.reading_timestamp.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": r.id,
                "temperature_celsius": r.temperature_celsius,
                "humidity_percent": r.humidity_percent,
                "transport_duration_minutes": r.transport_duration_minutes,
                "storage_duration_minutes": r.storage_duration_minutes,
                "is_abnormal": r.is_abnormal,
                "is_simulated": r.is_simulated,
                "reading_timestamp": r.reading_timestamp.isoformat() if r.reading_timestamp else None,
                "disclaimer": SIMULATED_DISCLAIMER,
            }
            for r in rows
        ]
    finally:
        session.close()


def get_latest_reading(
    specimen_id_str: str, db_url: Optional[str] = None
) -> Optional[dict]:
    readings = list_sensor_readings(specimen_id_str, limit=1, db_url=db_url)
    return readings[0] if readings else None
