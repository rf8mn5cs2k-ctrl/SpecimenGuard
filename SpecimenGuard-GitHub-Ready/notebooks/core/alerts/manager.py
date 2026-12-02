"""
SpecimenGuard – Alert Management & Human Review (Phase 6)

Provides:
  - list_alerts()          : fetch alerts with optional filters
  - get_alert_detail()     : full alert + its review history
  - start_review()         : mark alert Under Review
  - submit_review()        : record final human review outcome
  - get_alert_stats()      : dashboard counters
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from core.database.models import Alert, Review, Specimen, get_session
from core.database.operations import log_audit, log_system_event

logger = logging.getLogger(__name__)

VALID_OUTCOMES = (
    "confirmed_issue",
    "not_confirmed",
    "requires_further_testing",
    "escalated",
)
VALID_STATUSES = (
    "pending_review",
    "under_review",
    "reviewed",
    "escalated",
    "resolved",
)


# ---------------------------------------------------------------------------
# List alerts
# ---------------------------------------------------------------------------

def list_alerts(
    risk_level: Optional[str] = None,
    review_status: Optional[str] = None,
    specimen_id_str: Optional[str] = None,
    limit: int = 100,
    db_url: Optional[str] = None,
) -> list[dict]:
    """Return alerts with optional filters. Never modifies data."""
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        q = session.query(Alert).join(
            Specimen, Specimen.id == Alert.specimen_id
        )
        if risk_level:
            q = q.filter(Alert.risk_level == risk_level)
        if review_status:
            q = q.filter(Alert.review_status == review_status)
        if specimen_id_str:
            q = q.filter(Specimen.specimen_id == specimen_id_str)
        alerts = q.order_by(Alert.created_at.desc()).limit(limit).all()
        return [_alert_to_dict(a) for a in alerts]
    finally:
        session.close()


def _alert_to_dict(a: Alert) -> dict:
    return {
        "id": a.id,
        "alert_id": a.alert_id,
        "specimen_db_id": a.specimen_id,
        "specimen_id": a.specimen.specimen_id if a.specimen else "N/A",
        "patient_reference": a.patient_reference,
        "specimen_type": a.specimen_type,
        "issue_type": a.issue_type,
        "risk_level": a.risk_level,
        "confidence": a.confidence,
        "detection_source": a.detection_source,
        "explanation": a.explanation,
        "contributing_factors": json.loads(a.contributing_factors or "[]"),
        "recommended_action": a.recommended_action,
        "review_status": a.review_status,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
    }


# ---------------------------------------------------------------------------
# Alert detail (with reviews)
# ---------------------------------------------------------------------------

def get_alert_detail(alert_id_str: str, db_url: Optional[str] = None) -> Optional[dict]:
    """Return full alert dict including all review records."""
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        alert = session.query(Alert).filter_by(alert_id=alert_id_str).first()
        if not alert:
            return None
        d = _alert_to_dict(alert)
        d["reviews"] = [
            {
                "id": r.id,
                "reviewer_name": r.reviewer_name,
                "review_timestamp": r.review_timestamp.isoformat() if r.review_timestamp else None,
                "outcome": r.outcome,
                "notes": r.notes,
                "escalated_to": r.escalated_to,
            }
            for r in alert.reviews
        ]
        return d
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Start review (mark Under Review)
# ---------------------------------------------------------------------------

def start_review(
    alert_id_str: str,
    reviewer_name: str,
    db_url: Optional[str] = None,
) -> dict:
    """
    Mark an alert as 'under_review'. Only changes THIS alert's status.
    Other alerts are unaffected.
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        alert = session.query(Alert).filter_by(alert_id=alert_id_str).first()
        if not alert:
            raise ValueError(f"Alert '{alert_id_str}' not found.")
        if alert.review_status not in ("pending_review",):
            return {"ok": False, "message": f"Alert is already '{alert.review_status}'."}

        alert.review_status = "under_review"
        alert.updated_at = datetime.now(timezone.utc)

        log_audit(
            session,
            action="alert_review_started",
            entity_type="alert",
            entity_id=alert_id_str,
            details={"reviewer": reviewer_name},
        )
        session.commit()
        return {"ok": True, "message": f"Alert {alert_id_str} is now under review."}
    except ValueError:
        raise
    except Exception as exc:
        session.rollback()
        logger.error(f"Error starting review for {alert_id_str}: {exc}")
        raise
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Submit review (record outcome)
# ---------------------------------------------------------------------------

def submit_review(
    alert_id_str: str,
    reviewer_name: str,
    outcome: str,
    notes: str = "",
    escalated_to: Optional[str] = None,
    db_url: Optional[str] = None,
) -> dict:
    """
    Record a human review outcome for one alert.
    Does NOT affect any other alert.

    outcome must be one of: confirmed_issue | not_confirmed |
                            requires_further_testing | escalated
    """
    if outcome not in VALID_OUTCOMES:
        raise ValueError(
            f"Invalid outcome '{outcome}'. Must be one of: {VALID_OUTCOMES}"
        )

    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        alert = session.query(Alert).filter_by(alert_id=alert_id_str).first()
        if not alert:
            raise ValueError(f"Alert '{alert_id_str}' not found.")

        review = Review(
            alert_id=alert.id,
            reviewer_name=reviewer_name,
            outcome=outcome,
            notes=notes or None,
            escalated_to=escalated_to or None,
        )
        session.add(review)

        # Update alert status
        if outcome == "escalated":
            alert.review_status = "escalated"
        elif outcome == "requires_further_testing":
            alert.review_status = "under_review"
        else:
            alert.review_status = "resolved"

        alert.updated_at = datetime.now(timezone.utc)

        log_audit(
            session,
            action="alert_reviewed",
            entity_type="alert",
            entity_id=alert_id_str,
            details={
                "reviewer": reviewer_name,
                "outcome": outcome,
                "notes": notes,
            },
        )
        log_system_event(
            session,
            event_type="alert_review_submitted",
            severity="info",
            message=(
                f"Alert {alert_id_str} reviewed by {reviewer_name}. "
                f"Outcome: {outcome}."
            ),
            entity_type="alert",
            entity_id=alert_id_str,
        )

        session.commit()
        return {
            "ok": True,
            "alert_id": alert_id_str,
            "new_status": alert.review_status,
            "outcome": outcome,
        }
    except ValueError:
        raise
    except Exception as exc:
        session.rollback()
        logger.error(f"Error submitting review for {alert_id_str}: {exc}")
        raise
    finally:
        session.close()


# ---------------------------------------------------------------------------
# Dashboard stats
# ---------------------------------------------------------------------------

def get_alert_stats(db_url: Optional[str] = None) -> dict:
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        total = session.query(Alert).count()
        pending = session.query(Alert).filter_by(review_status="pending_review").count()
        under = session.query(Alert).filter_by(review_status="under_review").count()
        resolved = session.query(Alert).filter_by(review_status="resolved").count()
        escalated = session.query(Alert).filter_by(review_status="escalated").count()
        high = session.query(Alert).filter_by(risk_level="high").count()
        medium = session.query(Alert).filter_by(risk_level="medium").count()
        low = session.query(Alert).filter_by(risk_level="low").count()
        return {
            "total": total,
            "pending_review": pending,
            "under_review": under,
            "resolved": resolved,
            "escalated": escalated,
            "high_risk": high,
            "medium_risk": medium,
            "low_risk": low,
        }
    finally:
        session.close()
