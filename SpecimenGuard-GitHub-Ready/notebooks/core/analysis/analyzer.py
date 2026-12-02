"""
SpecimenGuard - Rule-Based Specimen Analyzer (Phase 4)

Analyzes specimen data and returns a structured assessment.
No invented clinical thresholds - all limits are demonstration settings.
Synthetic data disclaimer applied where needed.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from core.database.models import (
    Prediction, Specimen, SensorReading, CameraAnalysis, get_session
)
from core.database.operations import log_audit, log_system_event

logger = logging.getLogger(__name__)

SYNTHETIC_DISCLAIMER = (
    "Synthetic Demonstration Data — Not derived from real clinical records. "
    "Do not use for clinical conclusions."
)

# ---------------------------------------------------------------------------
# Demo thresholds (configurable, NOT validated clinical limits)
# ---------------------------------------------------------------------------
THRESHOLDS = {
    "temperature_min_c": 2.0,
    "temperature_max_c": 8.0,
    "max_transport_minutes": 120.0,
    "max_storage_minutes": 480.0,
}


# ---------------------------------------------------------------------------
# Main analysis function
# ---------------------------------------------------------------------------

def analyze_specimen(specimen_id_str: str, db_url: Optional[str] = None) -> dict:
    """
    Run rule-based analysis on a specimen.
    Returns a structured result dict with:
      - risk_level: "low" | "medium" | "high" | "inconclusive"
      - issues: list of detected issue descriptions
      - missing_data: list of unavailable data sources
      - data_sources_used: list of sources checked
      - explanation: human-readable summary
      - recommended_action: next step suggestion
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        specimen = session.query(Specimen).filter_by(
            specimen_id=specimen_id_str
        ).first()
        if not specimen:
            return _inconclusive(f"Specimen '{specimen_id_str}' not found.")

        issues = []
        missing_data = []
        data_sources_used = []
        contributing_factors = []

        # --- Check 1: Specimen registration completeness ---
        data_sources_used.append("specimen_registration")
        if not specimen.collection_date or not specimen.collection_time:
            issues.append("Missing collection date or time.")
            contributing_factors.append("incomplete_registration")
        if not specimen.specimen_type:
            issues.append("Specimen type not recorded.")
            contributing_factors.append("missing_specimen_type")
        if not specimen.storage_condition:
            missing_data.append("storage_condition")
        if not specimen.transport_method:
            missing_data.append("transport_method")

        # --- Check 2: Sensor readings ---
        sensor_rows = (
            session.query(SensorReading)
            .filter_by(specimen_id=specimen.id)
            .order_by(SensorReading.reading_timestamp.desc())
            .limit(10)
            .all()
        )
        if not sensor_rows:
            missing_data.append("sensor_readings")
        else:
            data_sources_used.append("sensor_readings")
            for row in sensor_rows:
                if row.is_abnormal:
                    t = row.temperature_celsius
                    if t is not None:
                        if t < THRESHOLDS["temperature_min_c"]:
                            issues.append(
                                f"Temperature {t}°C below demo minimum "
                                f"({THRESHOLDS['temperature_min_c']}°C)."
                            )
                            contributing_factors.append("low_temperature")
                        elif t > THRESHOLDS["temperature_max_c"]:
                            issues.append(
                                f"Temperature {t}°C above demo maximum "
                                f"({THRESHOLDS['temperature_max_c']}°C)."
                            )
                            contributing_factors.append("high_temperature")
                    tr = row.transport_duration_minutes
                    if tr is not None and tr > THRESHOLDS["max_transport_minutes"]:
                        issues.append(
                            f"Transport duration {tr:.0f} min exceeds demo "
                            f"limit ({THRESHOLDS['max_transport_minutes']:.0f} min)."
                        )
                        contributing_factors.append("excessive_transport_time")
                    st = row.storage_duration_minutes
                    if st is not None and st > THRESHOLDS["max_storage_minutes"]:
                        issues.append(
                            f"Storage duration {st:.0f} min exceeds demo "
                            f"limit ({THRESHOLDS['max_storage_minutes']:.0f} min)."
                        )
                        contributing_factors.append("excessive_storage_time")

        # --- Check 3: Camera / OCR analysis ---
        cam_rows = (
            session.query(CameraAnalysis)
            .filter_by(specimen_id=specimen.id)
            .order_by(CameraAnalysis.analyzed_at.desc())
            .limit(1)
            .all()
        )
        if not cam_rows:
            missing_data.append("label_scan")
        else:
            data_sources_used.append("camera_ocr")
            cam = cam_rows[0]
            if cam.match_status == "mismatch":
                issues.append("Label information does not match specimen record.")
                contributing_factors.append("label_mismatch")
            elif cam.match_status == "inconclusive":
                issues.append("Label scan result inconclusive — manual verification needed.")
                contributing_factors.append("label_inconclusive")
            if cam.quality_status in ("blurry", "dark", "unreadable"):
                issues.append(f"Image quality issue: {cam.quality_status}.")
                contributing_factors.append("poor_image_quality")

        # --- Determine risk level ---
        n_issues = len(issues)
        if n_issues == 0 and len(missing_data) == 0:
            risk_level = "low"
            explanation = "No issues detected. All checked data sources are within normal demonstration ranges."
            recommended_action = "No immediate action required. Continue standard workflow."
        elif n_issues == 0 and missing_data:
            risk_level = "medium"
            explanation = (
                "No specific issues detected, but some data sources are unavailable: "
                + ", ".join(missing_data) + "."
            )
            recommended_action = (
                "Complete missing data (sensor readings, label scan) for a full assessment."
            )
        elif n_issues == 1:
            risk_level = "medium"
            explanation = f"One potential issue detected: {issues[0]}"
            recommended_action = "Verify the flagged issue with laboratory staff."
        else:
            risk_level = "high"
            explanation = (
                f"{n_issues} potential issues detected: "
                + "; ".join(issues)
            )
            recommended_action = (
                "Priority review required. Laboratory staff must inspect this specimen "
                "before proceeding."
            )

        # If no data at all, return inconclusive
        if not data_sources_used:
            return _inconclusive(
                "No data sources available for analysis. "
                "Register sensor readings and perform a label scan first."
            )

        # --- Persist prediction ---
        pred = Prediction(
            specimen_id=specimen.id,
            model_name="rule_based_v1",
            model_version="1.0",
            predicted_error_type=contributing_factors[0] if contributing_factors else "none",
            risk_score={"low": 0.1, "medium": 0.5, "high": 0.9, "inconclusive": None}[risk_level],
            confidence=None,  # Rule-based has no probability confidence
            data_sources_used=json.dumps(data_sources_used),
            missing_features=json.dumps(missing_data),
            shap_explanation=None,
            raw_output=json.dumps({
                "issues": issues,
                "contributing_factors": contributing_factors,
                "missing_data": missing_data,
            }),
            is_synthetic_data=False,
        )
        session.add(pred)

        log_audit(
            session,
            action="specimen_analyzed",
            entity_type="specimen",
            entity_id=specimen_id_str,
            details={"risk_level": risk_level, "issues_count": n_issues},
        )

        session.commit()
        session.refresh(pred)

        return {
            "prediction_id": pred.id,
            "specimen_id": specimen_id_str,
            "risk_level": risk_level,
            "issues": issues,
            "contributing_factors": list(set(contributing_factors)),
            "missing_data": missing_data,
            "data_sources_used": data_sources_used,
            "explanation": explanation,
            "recommended_action": recommended_action,
            "model_name": "rule_based_v1",
            "analyzed_at": pred.predicted_at.isoformat(),
            "is_inconclusive": False,
        }

    except Exception as exc:
        session.rollback()
        logger.error(f"Analysis error for {specimen_id_str}: {exc}")
        return _inconclusive(f"Analysis error: {exc}")
    finally:
        session.close()


def _inconclusive(reason: str) -> dict:
    return {
        "prediction_id": None,
        "specimen_id": None,
        "risk_level": "inconclusive",
        "issues": [],
        "contributing_factors": [],
        "missing_data": [],
        "data_sources_used": [],
        "explanation": f"Inconclusive – Manual Verification Required. Reason: {reason}",
        "recommended_action": "Manual review by laboratory staff required.",
        "model_name": "rule_based_v1",
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "is_inconclusive": True,
    }


def get_analysis_history(
    specimen_id_str: str, db_url: Optional[str] = None
) -> list[dict]:
    """Return previous analysis results for a specimen."""
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        specimen = session.query(Specimen).filter_by(
            specimen_id=specimen_id_str
        ).first()
        if not specimen:
            return []
        rows = (
            session.query(Prediction)
            .filter_by(specimen_id=specimen.id)
            .order_by(Prediction.predicted_at.desc())
            .limit(10)
            .all()
        )
        return [
            {
                "id": r.id,
                "model_name": r.model_name,
                "predicted_error_type": r.predicted_error_type,
                "risk_score": r.risk_score,
                "data_sources_used": json.loads(r.data_sources_used or "[]"),
                "missing_features": json.loads(r.missing_features or "[]"),
                "raw_output": json.loads(r.raw_output or "{}"),
                "predicted_at": r.predicted_at.isoformat() if r.predicted_at else None,
            }
            for r in rows
        ]
    finally:
        session.close()
