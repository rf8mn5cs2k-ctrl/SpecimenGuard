"""
SpecimenGuard – Rule-Based AI Agent (Phase 5)

The Agent coordinates the full specimen processing workflow:
  1. Receive specimen
  2. Verify identity & data completeness
  3. Check label/OCR results
  4. Check sensor readings
  5. Run analysis
  6. Evaluate results & determine risk
  7. Generate alert if needed
  8. Record all steps
  9. Wait for human review on uncertain cases

Rules:
  - Processes each specimen independently
  - One failed specimen never stops others
  - Never invents missing information
  - No external LLM API required
  - Every action is logged to SystemEvents / AuditLog
"""

from __future__ import annotations

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from core.database.models import (
    Alert, Specimen, ProcessingQueue, SensorReading,
    CameraAnalysis, Prediction, get_session
)
from core.database.operations import log_audit, log_system_event
from core.analysis.analyzer import analyze_specimen

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Alert ID generator
# ---------------------------------------------------------------------------

def _new_alert_id() -> str:
    return "ALT-" + uuid.uuid4().hex[:8].upper()


# ---------------------------------------------------------------------------
# Alert creation helper
# ---------------------------------------------------------------------------

def _create_alert(
    session: Session,
    specimen: Specimen,
    issue_type: str,
    risk_level: str,
    detection_source: str,
    explanation: str,
    contributing_factors: list[str],
    recommended_action: str,
    confidence: Optional[float] = None,
) -> Alert:
    """
    Create and persist an Alert. Each alert is independent.
    Duplicate detection: skip if an identical unresolved alert already exists
    for this specimen + issue_type combination.
    """
    existing = (
        session.query(Alert)
        .filter(
            Alert.specimen_id == specimen.id,
            Alert.issue_type == issue_type,
            Alert.review_status.in_(["pending_review", "under_review"]),
        )
        .first()
    )
    if existing:
        logger.info(
            f"Duplicate alert suppressed for specimen {specimen.specimen_id} "
            f"issue '{issue_type}' — alert {existing.alert_id} already open."
        )
        return existing

    patient_ref = specimen.patient.mrn if specimen.patient else "N/A"

    alert = Alert(
        alert_id=_new_alert_id(),
        specimen_id=specimen.id,
        patient_reference=patient_ref,
        specimen_type=specimen.specimen_type,
        issue_type=issue_type,
        risk_level=risk_level,
        confidence=confidence,
        detection_source=detection_source,
        explanation=explanation,
        contributing_factors=json.dumps(contributing_factors),
        recommended_action=recommended_action,
        review_status="pending_review",
    )
    session.add(alert)
    log_system_event(
        session,
        event_type="alert_created",
        severity="warning" if risk_level in ("medium", "high") else "info",
        message=(
            f"Alert {alert.alert_id} created for specimen "
            f"{specimen.specimen_id}: {issue_type} [{risk_level}]"
        ),
        entity_type="specimen",
        entity_id=specimen.specimen_id,
        details={"risk_level": risk_level, "issue_type": issue_type},
    )
    return alert


# ---------------------------------------------------------------------------
# Core agent processing
# ---------------------------------------------------------------------------

def process_specimen(specimen_id_str: str, db_url: Optional[str] = None) -> dict:
    """
    Full agent processing pipeline for one specimen.
    Returns a detailed result dict.
    Never raises — errors are caught and returned in the result.
    """
    result = {
        "specimen_id": specimen_id_str,
        "steps_completed": [],
        "alerts_created": [],
        "risk_level": "inconclusive",
        "explanation": "",
        "recommended_action": "",
        "requires_human_review": True,
        "error": None,
        "processed_at": datetime.now(timezone.utc).isoformat(),
    }

    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)

    try:
        # ── Step 1: Verify specimen identity ─────────────────────────────
        specimen = session.query(Specimen).filter_by(
            specimen_id=specimen_id_str
        ).first()
        if not specimen:
            result["error"] = f"Specimen '{specimen_id_str}' not found in database."
            result["explanation"] = "Inconclusive – Manual Verification Required."
            return result
        result["steps_completed"].append("identity_verified")

        # ── Step 2: Check data completeness ──────────────────────────────
        missing = []
        if not specimen.collection_date:
            missing.append("collection_date")
        if not specimen.collection_time:
            missing.append("collection_time")
        if not specimen.specimen_type:
            missing.append("specimen_type")
        result["steps_completed"].append("data_completeness_checked")
        result["missing_data"] = missing

        # ── Step 3: Check label / OCR ─────────────────────────────────────
        cam = (
            session.query(CameraAnalysis)
            .filter_by(specimen_id=specimen.id)
            .order_by(CameraAnalysis.analyzed_at.desc())
            .first()
        )
        label_status = "not_scanned"
        if cam:
            label_status = cam.match_status or "unknown"
        result["steps_completed"].append("label_ocr_checked")
        result["label_status"] = label_status

        # ── Step 4: Check sensor readings ────────────────────────────────
        sensor_rows = (
            session.query(SensorReading)
            .filter_by(specimen_id=specimen.id)
            .order_by(SensorReading.reading_timestamp.desc())
            .limit(5)
            .all()
        )
        abnormal_sensors = [r for r in sensor_rows if r.is_abnormal]
        result["steps_completed"].append("sensor_readings_checked")
        result["sensor_count"] = len(sensor_rows)
        result["abnormal_sensor_count"] = len(abnormal_sensors)

        # ── Step 5: Run analysis ──────────────────────────────────────────
        analysis = analyze_specimen(specimen_id_str, db_url=db_url)
        result["steps_completed"].append("analysis_run")
        result["analysis"] = analysis

        # ── Step 6: Evaluate & determine risk ────────────────────────────
        risk_level = analysis.get("risk_level", "inconclusive")
        result["risk_level"] = risk_level
        result["explanation"] = analysis.get("explanation", "")
        result["recommended_action"] = analysis.get("recommended_action", "")
        result["steps_completed"].append("risk_evaluated")

        # ── Step 7: Generate alerts if needed ─────────────────────────────
        alerts_created = []

        # Alert: label mismatch
        if label_status == "mismatch":
            alert = _create_alert(
                session, specimen,
                issue_type="label_mismatch",
                risk_level="high",
                detection_source="camera_ocr",
                explanation="Label information does not match the specimen record.",
                contributing_factors=["label_mismatch"],
                recommended_action=(
                    "Verify specimen identity manually. Do not process until confirmed."
                ),
            )
            alerts_created.append(alert.alert_id)

        # Alert: label scan inconclusive
        elif label_status in ("inconclusive", "not_scanned"):
            alert = _create_alert(
                session, specimen,
                issue_type="label_not_verified",
                risk_level="medium",
                detection_source="camera_ocr",
                explanation=(
                    "Label Recognition Inconclusive – Manual Verification Required."
                    if label_status == "inconclusive"
                    else "No label scan has been performed for this specimen."
                ),
                contributing_factors=["unverified_label"],
                recommended_action="Perform label scan or verify specimen identity manually.",
            )
            alerts_created.append(alert.alert_id)

        # Alert: abnormal sensor readings
        if abnormal_sensors:
            issues_txt = "; ".join(analysis.get("issues", []))
            alert = _create_alert(
                session, specimen,
                issue_type="abnormal_sensor_reading",
                risk_level="high" if len(abnormal_sensors) > 1 else "medium",
                detection_source="sensor_simulation",
                explanation=(
                    f"{len(abnormal_sensors)} abnormal simulated sensor reading(s) detected. "
                    + issues_txt
                ),
                contributing_factors=analysis.get("contributing_factors", []),
                recommended_action=(
                    "Review storage and transport conditions. "
                    "Laboratory staff must inspect before processing."
                ),
            )
            alerts_created.append(alert.alert_id)

        # Alert: high risk from overall analysis
        if risk_level == "high" and not alerts_created:
            alert = _create_alert(
                session, specimen,
                issue_type="high_risk_specimen",
                risk_level="high",
                detection_source="rule_based_agent",
                explanation=analysis.get("explanation", "High risk detected."),
                contributing_factors=analysis.get("contributing_factors", []),
                recommended_action=analysis.get(
                    "recommended_action",
                    "Priority review required by laboratory staff.",
                ),
            )
            alerts_created.append(alert.alert_id)

        # Alert: missing critical data
        if missing:
            alert = _create_alert(
                session, specimen,
                issue_type="incomplete_registration",
                risk_level="medium",
                detection_source="rule_based_agent",
                explanation=f"Missing required fields: {', '.join(missing)}.",
                contributing_factors=["incomplete_registration"],
                recommended_action="Complete missing specimen registration fields.",
            )
            alerts_created.append(alert.alert_id)

        result["alerts_created"] = list(set(alerts_created))
        result["steps_completed"].append("alerts_evaluated")

        # ── Step 8: Update queue status ──────────────────────────────────
        queue_entry = (
            session.query(ProcessingQueue)
            .filter_by(specimen_id=specimen.id)
            .order_by(ProcessingQueue.queued_at.desc())
            .first()
        )
        if queue_entry and queue_entry.status in ("waiting", "processing"):
            queue_entry.status = "completed"
            queue_entry.completed_at = datetime.now(timezone.utc)
            specimen.status = "completed" if risk_level == "low" else "on_hold"

        # ── Step 9: Determine if human review needed ──────────────────────
        result["requires_human_review"] = (
            risk_level in ("medium", "high", "inconclusive")
            or bool(alerts_created)
        )
        result["steps_completed"].append("queue_updated")

        log_audit(
            session,
            action="agent_processed_specimen",
            entity_type="specimen",
            entity_id=specimen_id_str,
            details={
                "risk_level": risk_level,
                "alerts": result["alerts_created"],
                "steps": result["steps_completed"],
            },
        )
        log_system_event(
            session,
            event_type="agent_processing_complete",
            severity="info",
            message=(
                f"Agent completed processing for specimen {specimen_id_str}. "
                f"Risk: {risk_level}. Alerts: {len(result['alerts_created'])}."
            ),
            entity_type="specimen",
            entity_id=specimen_id_str,
        )

        session.commit()
        return result

    except Exception as exc:
        session.rollback()
        logger.error(f"Agent error processing {specimen_id_str}: {exc}")
        result["error"] = str(exc)
        result["explanation"] = f"Agent error: {exc}"
        return result
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Process all waiting specimens in queue
# ---------------------------------------------------------------------------

def process_queue(db_url: Optional[str] = None) -> dict:
    """
    Process every specimen currently in 'waiting' state in the queue.
    Each specimen is processed independently — one failure does not stop others.
    Returns a summary of results.
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        waiting = (
            session.query(ProcessingQueue, Specimen)
            .join(Specimen, Specimen.id == ProcessingQueue.specimen_id)
            .filter(ProcessingQueue.status == "waiting")
            .all()
        )
        specimen_ids = [sp.specimen_id for _, sp in waiting]
    finally:
        session.close()

    if not specimen_ids:
        return {
            "processed": 0,
            "results": [],
            "message": "System Active – Waiting for New Specimens or Sensor Readings",
        }

    results = []
    for sid in specimen_ids:
        try:
            res = process_specimen(sid, db_url=db_url)
            results.append(res)
        except Exception as exc:
            results.append({
                "specimen_id": sid,
                "error": str(exc),
                "risk_level": "inconclusive",
            })

    return {
        "processed": len(results),
        "results": results,
        "message": f"Processed {len(results)} specimen(s).",
    }
