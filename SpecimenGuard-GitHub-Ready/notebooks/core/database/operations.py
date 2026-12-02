"""
SpecimenGuard – Database Operations (CRUD layer)

Provides safe, transaction-wrapped functions for all database operations.
All functions use explicit sessions and handle errors without silent failure.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from core.database.models import (
    AuditLog,
    Patient,
    ProcessingQueue,
    Specimen,
    SystemEvent,
    User,
    get_session,
    init_db,
)

logger = logging.getLogger(__name__)


# ═════════════════════════════════════════════════════════════════════════════
# Audit helpers
# ═════════════════════════════════════════════════════════════════════════════

def log_audit(
    session: Session,
    action: str,
    entity_type: str | None = None,
    entity_id: str | None = None,
    details: dict | str | None = None,
    user_id: int | None = None,
    username: str | None = None,
) -> None:
    """Write an audit log entry within the given session."""
    detail_str = (
        json.dumps(details) if isinstance(details, dict) else details
    )
    entry = AuditLog(
        user_id=user_id,
        username=username,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else None,
        details=detail_str,
    )
    session.add(entry)


def log_system_event(
    session: Session,
    event_type: str,
    message: str,
    severity: str = "info",
    entity_type: str | None = None,
    entity_id: str | None = None,
    details: dict | str | None = None,
) -> None:
    """Write a system event entry within the given session."""
    detail_str = (
        json.dumps(details) if isinstance(details, dict) else details
    )
    entry = SystemEvent(
        event_type=event_type,
        severity=severity,
        message=message,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else None,
        details=detail_str,
    )
    session.add(entry)


# ═════════════════════════════════════════════════════════════════════════════
# Patient operations
# ═════════════════════════════════════════════════════════════════════════════

class DuplicateMRNError(ValueError):
    """Raised when a patient MRN already exists in the database."""


class PatientNotFoundError(LookupError):
    """Raised when a patient record cannot be found."""


def create_patient(
    full_name: str,
    mrn: str,
    date_of_birth: str | None = None,
    gender: str | None = None,
    department: str | None = None,
    contact_number: str | None = None,
    notes: str | None = None,
    registered_by_id: int | None = None,
    db_url: str | None = None,
) -> Patient:
    """
    Register a new patient.

    Raises:
        ValueError: If required fields are missing or MRN format is invalid.
        DuplicateMRNError: If MRN already exists.
        SQLAlchemyError: On unexpected database errors.
    """
    # ── Input validation ──────────────────────────────────────────────────────
    full_name = full_name.strip() if full_name else ""
    mrn = mrn.strip() if mrn else ""

    if not full_name:
        raise ValueError("Patient full name is required.")
    if not mrn:
        raise ValueError("Patient MRN (Medical Record Number) is required.")
    if len(full_name) < 2:
        raise ValueError("Patient name must be at least 2 characters.")
    if len(mrn) < 3:
        raise ValueError("MRN must be at least 3 characters.")

    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)

    try:
        # Check for duplicate MRN before inserting
        existing = session.query(Patient).filter_by(mrn=mrn).first()
        if existing:
            raise DuplicateMRNError(
                f"A patient with MRN '{mrn}' already exists "
                f"(Patient ID: {existing.id}, Name: {existing.full_name})."
            )

        patient = Patient(
            full_name=full_name,
            mrn=mrn,
            date_of_birth=date_of_birth or None,
            gender=gender or None,
            department=department or None,
            contact_number=contact_number or None,
            notes=notes or None,
            registered_by=registered_by_id,
        )
        session.add(patient)

        log_audit(
            session,
            action="patient_registered",
            entity_type="patient",
            entity_id=mrn,
            details={"full_name": full_name, "department": department},
            user_id=registered_by_id,
        )

        session.commit()
        session.refresh(patient)
        logger.info(f"Patient registered: MRN={mrn}, Name={full_name}")
        return patient

    except DuplicateMRNError:
        session.rollback()
        raise
    except IntegrityError as exc:
        session.rollback()
        # Catch DB-level unique constraint violation as a fallback
        raise DuplicateMRNError(
            f"A patient with MRN '{mrn}' already exists (database constraint)."
        ) from exc
    except SQLAlchemyError as exc:
        session.rollback()
        logger.error(f"Database error registering patient MRN={mrn}: {exc}")
        raise
    finally:
        session.close()


def get_patient_by_mrn(mrn: str, db_url: str | None = None) -> Patient:
    """
    Retrieve a patient by MRN.

    Raises:
        PatientNotFoundError: If no patient with that MRN exists.
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        patient = session.query(Patient).filter_by(mrn=mrn.strip()).first()
        if not patient:
            raise PatientNotFoundError(f"No patient found with MRN '{mrn}'.")
        return patient
    finally:
        session.close()


def get_patient_by_id(patient_id: int, db_url: str | None = None) -> Patient:
    """Retrieve a patient by internal primary key."""
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        patient = session.get(Patient, patient_id)
        if not patient:
            raise PatientNotFoundError(f"No patient found with ID {patient_id}.")
        return patient
    finally:
        session.close()


def list_patients(db_url: str | None = None) -> list[dict]:
    """
    Return a list of all patients as plain dicts (safe for UI rendering).
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        patients = session.query(Patient).order_by(Patient.created_at.desc()).all()
        return [
            {
                "id": p.id,
                "mrn": p.mrn,
                "full_name": p.full_name,
                "date_of_birth": p.date_of_birth,
                "gender": p.gender,
                "department": p.department,
                "contact_number": p.contact_number,
                "notes": p.notes,
                "created_at": p.created_at.isoformat() if p.created_at else None,
                "specimen_count": len(p.specimens),
            }
            for p in patients
        ]
    finally:
        session.close()


def update_patient(
    mrn: str,
    updates: dict,
    updated_by_id: int | None = None,
    updated_by_name: str | None = None,
    db_url: str | None = None,
) -> Patient:
    """
    Update allowed fields on a patient record with audit trail.
    Does NOT silently overwrite – raises if the patient does not exist.

    Allowed fields: full_name, date_of_birth, gender, department,
                    contact_number, notes
    Raises:
        PatientNotFoundError: If patient does not exist.
        ValueError: If attempting to update a disallowed field.
    """
    ALLOWED_FIELDS = {
        "full_name", "date_of_birth", "gender", "department",
        "contact_number", "notes"
    }
    disallowed = set(updates.keys()) - ALLOWED_FIELDS
    if disallowed:
        raise ValueError(
            f"Cannot update restricted fields: {disallowed}. "
            f"Allowed fields: {ALLOWED_FIELDS}"
        )

    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        patient = session.query(Patient).filter_by(mrn=mrn.strip()).first()
        if not patient:
            raise PatientNotFoundError(f"No patient found with MRN '{mrn}'.")

        old_values = {f: getattr(patient, f) for f in updates}
        for field, value in updates.items():
            setattr(patient, field, value)
        patient.updated_at = datetime.now(timezone.utc)

        log_audit(
            session,
            action="patient_updated",
            entity_type="patient",
            entity_id=mrn,
            details={"before": old_values, "after": updates},
            user_id=updated_by_id,
            username=updated_by_name,
        )

        session.commit()
        session.refresh(patient)
        return patient
    except (PatientNotFoundError, ValueError):
        session.rollback()
        raise
    except SQLAlchemyError as exc:
        session.rollback()
        logger.error(f"Database error updating patient MRN={mrn}: {exc}")
        raise
    finally:
        session.close()


# ═════════════════════════════════════════════════════════════════════════════
# Specimen operations
# ═════════════════════════════════════════════════════════════════════════════

class SpecimenNotFoundError(LookupError):
    """Raised when a specimen record cannot be found."""


def create_specimen(
    patient_mrn: str,
    specimen_type: str,
    collection_date: str,
    collection_time: str,
    collection_location: str | None = None,
    volume_ml: float | None = None,
    storage_condition: str | None = None,
    transport_method: str | None = None,
    shift_type: str | None = None,
    handling_notes: str | None = None,
    additional_notes: str | None = None,
    collector_id: int | None = None,
    db_url: str | None = None,
) -> Specimen:
    """
    Register a new specimen linked to an existing patient.

    Auto-generates a unique Specimen ID in the format: SG-YYYYMMDD-XXXXXX

    Raises:
        ValueError: If required fields are missing or invalid.
        PatientNotFoundError: If the patient MRN does not exist.
        SQLAlchemyError: On unexpected database errors.
    """
    from core.registration.specimen import generate_specimen_id
    from core.registration.patient import validate_specimen_input

    # ── Input validation (full format + value checks) ─────────────────────────
    specimen_type = specimen_type.strip() if specimen_type else ""
    collection_date = collection_date.strip() if collection_date else ""
    collection_time = collection_time.strip() if collection_time else ""

    validation = validate_specimen_input(
        specimen_type=specimen_type,
        collection_date=collection_date,
        collection_time=collection_time,
        volume_ml=volume_ml,
    )
    if not validation.is_valid:
        raise ValueError(
            "Specimen input validation failed: " + "; ".join(validation.errors)
        )

    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)

    try:
        # Verify patient exists
        patient = session.query(Patient).filter_by(mrn=patient_mrn.strip()).first()
        if not patient:
            raise PatientNotFoundError(
                f"No patient found with MRN '{patient_mrn}'. "
                "Register the patient first."
            )

        # Generate a unique Specimen ID (retry on collision, max 5 attempts)
        specimen_id = _generate_unique_specimen_id(session, collection_date)

        specimen = Specimen(
            specimen_id=specimen_id,
            patient_id=patient.id,
            specimen_type=specimen_type,
            collection_date=collection_date,
            collection_time=collection_time,
            collection_location=collection_location or None,
            volume_ml=volume_ml,
            storage_condition=storage_condition or None,
            transport_method=transport_method or None,
            shift_type=shift_type or None,
            handling_notes=handling_notes or None,
            additional_notes=additional_notes or None,
            collector_id=collector_id,
            status="registered",
        )
        session.add(specimen)
        session.flush()  # Get specimen.id before adding queue entry

        # Automatically add to processing queue
        queue_entry = ProcessingQueue(
            specimen_id=specimen.id,
            priority=5,
            status="waiting",
        )
        session.add(queue_entry)

        log_audit(
            session,
            action="specimen_registered",
            entity_type="specimen",
            entity_id=specimen_id,
            details={
                "patient_mrn": patient_mrn,
                "specimen_type": specimen_type,
                "collection_date": collection_date,
            },
            user_id=collector_id,
        )

        log_system_event(
            session,
            event_type="queue_item_added",
            message=f"Specimen {specimen_id} added to processing queue.",
            entity_type="specimen",
            entity_id=specimen_id,
        )

        session.commit()
        session.refresh(specimen)
        logger.info(
            f"Specimen registered: {specimen_id} for patient MRN={patient_mrn}"
        )
        return specimen

    except (PatientNotFoundError, ValueError):
        session.rollback()
        raise
    except SQLAlchemyError as exc:
        session.rollback()
        logger.error(
            f"Database error registering specimen for patient {patient_mrn}: {exc}"
        )
        raise
    finally:
        session.close()


def _generate_unique_specimen_id(session: Session, collection_date: str) -> str:
    """
    Generate a unique Specimen ID, retrying on collision (max 10 attempts).
    Format: SG-YYYYMMDD-XXXXXX
    """
    from core.registration.specimen import generate_specimen_id

    for attempt in range(10):
        candidate = generate_specimen_id(collection_date)
        exists = (
            session.query(Specimen).filter_by(specimen_id=candidate).first()
        )
        if not exists:
            return candidate

    raise RuntimeError(
        "Failed to generate a unique Specimen ID after 10 attempts. "
        "This is extremely unlikely – please check the database."
    )


def get_specimen_by_specimen_id(
    specimen_id: str, db_url: str | None = None
) -> Specimen:
    """
    Retrieve a specimen by its unique business key (e.g. SG-20261111-AB3F7C).

    Raises:
        SpecimenNotFoundError: If not found.
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        specimen = session.query(Specimen).filter_by(
            specimen_id=specimen_id.strip()
        ).first()
        if not specimen:
            raise SpecimenNotFoundError(
                f"No specimen found with ID '{specimen_id}'."
            )
        return specimen
    finally:
        session.close()


def list_specimens(
    patient_mrn: str | None = None, db_url: str | None = None
) -> list[dict]:
    """
    Return all specimens as plain dicts.
    If patient_mrn is provided, returns only specimens for that patient.
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        query = session.query(Specimen).join(Patient)
        if patient_mrn:
            query = query.filter(Patient.mrn == patient_mrn.strip())
        specimens = query.order_by(Specimen.created_at.desc()).all()

        return [
            {
                "id": s.id,
                "specimen_id": s.specimen_id,
                "patient_mrn": s.patient.mrn if s.patient else None,
                "patient_name": s.patient.full_name if s.patient else None,
                "specimen_type": s.specimen_type,
                "collection_date": s.collection_date,
                "collection_time": s.collection_time,
                "collection_location": s.collection_location,
                "volume_ml": s.volume_ml,
                "storage_condition": s.storage_condition,
                "transport_method": s.transport_method,
                "shift_type": s.shift_type,
                "handling_notes": s.handling_notes,
                "additional_notes": s.additional_notes,
                "status": s.status,
                "created_at": s.created_at.isoformat() if s.created_at else None,
            }
            for s in specimens
        ]
    finally:
        session.close()


# ═════════════════════════════════════════════════════════════════════════════
# Queue operations
# ═════════════════════════════════════════════════════════════════════════════

def get_queue_status(db_url: str | None = None) -> dict:
    """
    Return a summary of the current processing queue state.
    Used by the dashboard idle/waiting state display.
    """
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        waiting = (
            session.query(ProcessingQueue).filter_by(status="waiting").count()
        )
        processing = (
            session.query(ProcessingQueue).filter_by(status="processing").count()
        )
        completed = (
            session.query(ProcessingQueue).filter_by(status="completed").count()
        )
        failed = (
            session.query(ProcessingQueue).filter_by(status="failed").count()
        )

        total_specimens = session.query(Specimen).count()
        total_patients = session.query(Patient).count()

        return {
            "queue_waiting": waiting,
            "queue_processing": processing,
            "queue_completed": completed,
            "queue_failed": failed,
            "total_specimens": total_specimens,
            "total_patients": total_patients,
            "system_status": (
                "Active – Processing"
                if processing > 0
                else (
                    "Active – Specimens Waiting"
                    if waiting > 0
                    else "System Active – Waiting for New Specimens or Sensor Readings"
                )
            ),
        }
    finally:
        session.close()


def get_recent_system_events(
    limit: int = 20, db_url: str | None = None
) -> list[dict]:
    """Return the most recent system events for the monitoring display."""
    kwargs = {"db_url": db_url} if db_url else {}
    session: Session = get_session(**kwargs)
    try:
        events = (
            session.query(SystemEvent)
            .order_by(SystemEvent.timestamp.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": e.id,
                "event_type": e.event_type,
                "severity": e.severity,
                "message": e.message,
                "entity_type": e.entity_type,
                "entity_id": e.entity_id,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            }
            for e in events
        ]
    finally:
        session.close()
