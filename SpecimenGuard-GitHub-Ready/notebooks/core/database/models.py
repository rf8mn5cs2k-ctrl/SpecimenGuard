"""
SpecimenGuard – SQLAlchemy ORM Models (Database Schema)

Defines all 12 tables required by the specification (§13):
  Patients, Specimens, SpecimenLabels, CameraImages, CameraAnalysis,
  SensorReadings, Predictions, Alerts, Reviews, Users, AuditLogs, SystemEvents

Phase 1 actively uses: Patients, Specimens, Users, AuditLogs, SystemEvents
Remaining tables are created now so foreign-key relationships are intact from
the start, and will be populated in their respective phases.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Session, relationship

# ── Locate the project root so the DB path is always predictable ──────────────
_HERE = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.abspath(os.path.join(_HERE, "..", ".."))

# Allow overriding via environment variable (used in tests)
_DEFAULT_DB_PATH = os.path.join(_PROJECT_ROOT, "specimenguard.db")
DB_URL = f"sqlite:///{os.environ.get('SG_DB_PATH', _DEFAULT_DB_PATH)}"


# ── Base ──────────────────────────────────────────────────────────────────────
class Base(DeclarativeBase):
    pass


# ── Timestamp helper ──────────────────────────────────────────────────────────
def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 1 – Users
# ═════════════════════════════════════════════════════════════════════════════
class User(Base):
    """
    System users with role-based access.
    Roles: 'nurse' | 'lab_staff' | 'admin'
    Passwords are stored as bcrypt hashes – never plain text.
    """

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(64), nullable=False, unique=True, index=True)
    password_hash = Column(String(256), nullable=False)
    full_name = Column(String(128), nullable=False)
    role = Column(
        String(32),
        nullable=False,
        default="nurse",
    )
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    last_login = Column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("role IN ('nurse','lab_staff','admin')", name="ck_user_role"),
    )

    # Relationships
    audit_logs = relationship("AuditLog", back_populates="user", lazy="select")

    def __repr__(self) -> str:
        return f"<User id={self.id} username={self.username!r} role={self.role!r}>"


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 2 – Patients
# ═════════════════════════════════════════════════════════════════════════════
class Patient(Base):
    """
    Patient demographic record.
    The medical record number (MRN) is the unique business identifier.
    Patient name alone is never used as an identifier.
    """

    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, autoincrement=True)
    # Medical Record Number – must be unique across the system
    mrn = Column(String(64), nullable=False, unique=True, index=True)
    full_name = Column(String(128), nullable=False)
    date_of_birth = Column(String(16), nullable=True)  # ISO-8601 YYYY-MM-DD
    gender = Column(String(16), nullable=True)
    department = Column(String(128), nullable=True)
    contact_number = Column(String(32), nullable=True)
    notes = Column(Text, nullable=True)
    registered_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    # Relationships
    specimens = relationship(
        "Specimen", back_populates="patient", cascade="all, delete-orphan"
    )
    registering_user = relationship("User", foreign_keys=[registered_by])

    def __repr__(self) -> str:
        return f"<Patient id={self.id} mrn={self.mrn!r} name={self.full_name!r}>"


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 3 – Specimens
# ═════════════════════════════════════════════════════════════════════════════
class Specimen(Base):
    """
    Specimen record.
    specimen_id is the globally unique business key (e.g. SG-20261111-AB3F7C).
    A patient may have many specimens; each specimen belongs to exactly one patient.
    """

    __tablename__ = "specimens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    specimen_id = Column(String(32), nullable=False, unique=True, index=True)
    patient_id = Column(
        Integer, ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False
    )
    specimen_type = Column(String(64), nullable=False)
    collection_date = Column(String(16), nullable=False)   # ISO-8601 YYYY-MM-DD
    collection_time = Column(String(8), nullable=False)    # HH:MM:SS
    collector_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    collection_location = Column(String(128), nullable=True)
    volume_ml = Column(Float, nullable=True)
    storage_condition = Column(String(64), nullable=True)
    transport_method = Column(String(64), nullable=True)
    shift_type = Column(String(64), nullable=True)
    handling_notes = Column(Text, nullable=True)
    additional_notes = Column(Text, nullable=True)
    # Status tracks specimen through its lifecycle
    status = Column(
        String(32),
        nullable=False,
        default="registered",
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('registered','queued','processing','completed','rejected','on_hold')",
            name="ck_specimen_status",
        ),
    )

    # Relationships
    patient = relationship("Patient", back_populates="specimens")
    collector = relationship("User", foreign_keys=[collector_id])
    labels = relationship(
        "SpecimenLabel", back_populates="specimen", cascade="all, delete-orphan"
    )
    camera_images = relationship(
        "CameraImage", back_populates="specimen", cascade="all, delete-orphan"
    )
    camera_analyses = relationship(
        "CameraAnalysis", back_populates="specimen", cascade="all, delete-orphan"
    )
    sensor_readings = relationship(
        "SensorReading", back_populates="specimen", cascade="all, delete-orphan"
    )
    predictions = relationship(
        "Prediction", back_populates="specimen", cascade="all, delete-orphan"
    )
    alerts = relationship(
        "Alert", back_populates="specimen", cascade="all, delete-orphan"
    )
    queue_entries = relationship(
        "ProcessingQueue", back_populates="specimen", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<Specimen id={self.id} specimen_id={self.specimen_id!r} "
            f"type={self.specimen_type!r} status={self.status!r}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 4 – SpecimenLabels  (populated in Phase 2)
# ═════════════════════════════════════════════════════════════════════════════
class SpecimenLabel(Base):
    """Generated label records. Populated in Phase 2."""

    __tablename__ = "specimen_labels"

    id = Column(Integer, primary_key=True, autoincrement=True)
    specimen_id = Column(
        Integer, ForeignKey("specimens.id", ondelete="CASCADE"), nullable=False
    )
    label_data = Column(Text, nullable=True)          # JSON or path to PDF
    barcode_value = Column(String(64), nullable=True)
    qr_value = Column(String(256), nullable=True)
    generated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    generated_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    specimen = relationship("Specimen", back_populates="labels")

    def __repr__(self) -> str:
        return f"<SpecimenLabel id={self.id} specimen_id={self.specimen_id}>"


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 5 – CameraImages  (populated in Phase 2)
# ═════════════════════════════════════════════════════════════════════════════
class CameraImage(Base):
    """Uploaded specimen tube images. Populated in Phase 2."""

    __tablename__ = "camera_images"

    id = Column(Integer, primary_key=True, autoincrement=True)
    specimen_id = Column(
        Integer, ForeignKey("specimens.id", ondelete="CASCADE"), nullable=False
    )
    file_path = Column(String(512), nullable=False)
    original_filename = Column(String(256), nullable=True)
    upload_timestamp = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    uploaded_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    specimen = relationship("Specimen", back_populates="camera_images")
    analyses = relationship(
        "CameraAnalysis", back_populates="image", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<CameraImage id={self.id} specimen_id={self.specimen_id}>"


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 6 – CameraAnalysis  (populated in Phase 2)
# ═════════════════════════════════════════════════════════════════════════════
class CameraAnalysis(Base):
    """CV/OCR analysis results for a camera image. Populated in Phase 2."""

    __tablename__ = "camera_analysis"

    id = Column(Integer, primary_key=True, autoincrement=True)
    specimen_id = Column(
        Integer, ForeignKey("specimens.id", ondelete="CASCADE"), nullable=False
    )
    image_id = Column(
        Integer, ForeignKey("camera_images.id", ondelete="CASCADE"), nullable=True
    )
    barcode_decoded = Column(String(256), nullable=True)
    ocr_text = Column(Text, nullable=True)
    quality_status = Column(String(64), nullable=True)  # e.g. 'ok','blurry','dark'
    recognition_status = Column(String(64), nullable=True)
    match_status = Column(String(64), nullable=True)
    notes = Column(Text, nullable=True)
    analyzed_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    data_source = Column(
        String(32), nullable=False, default="camera"
    )  # always 'camera'

    specimen = relationship("Specimen", back_populates="camera_analyses")
    image = relationship("CameraImage", back_populates="analyses")

    def __repr__(self) -> str:
        return (
            f"<CameraAnalysis id={self.id} specimen_id={self.specimen_id} "
            f"status={self.recognition_status!r}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 7 – SensorReadings  (populated in Phase 4)
# ═════════════════════════════════════════════════════════════════════════════
class SensorReading(Base):
    """
    Simulated environmental sensor readings.
    EVERY row written by Phase 4 must set is_simulated=True.
    """

    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    specimen_id = Column(
        Integer, ForeignKey("specimens.id", ondelete="CASCADE"), nullable=False
    )
    temperature_celsius = Column(Float, nullable=True)
    humidity_percent = Column(Float, nullable=True)
    transport_duration_minutes = Column(Float, nullable=True)
    storage_duration_minutes = Column(Float, nullable=True)
    is_abnormal = Column(Boolean, nullable=False, default=False)
    is_simulated = Column(Boolean, nullable=False, default=True)
    sensor_source = Column(String(64), nullable=True)
    reading_timestamp = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    notes = Column(Text, nullable=True)

    specimen = relationship("Specimen", back_populates="sensor_readings")

    def __repr__(self) -> str:
        return (
            f"<SensorReading id={self.id} specimen_id={self.specimen_id} "
            f"simulated={self.is_simulated} abnormal={self.is_abnormal}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 8 – Predictions  (populated in Phase 3)
# ═════════════════════════════════════════════════════════════════════════════
class Prediction(Base):
    """ML model prediction per specimen. Populated in Phase 3."""

    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    specimen_id = Column(
        Integer, ForeignKey("specimens.id", ondelete="CASCADE"), nullable=False
    )
    model_name = Column(String(64), nullable=False)
    model_version = Column(String(32), nullable=True)
    predicted_error_type = Column(String(64), nullable=True)
    risk_score = Column(Float, nullable=True)
    confidence = Column(Float, nullable=True)
    data_sources_used = Column(Text, nullable=True)   # JSON list
    missing_features = Column(Text, nullable=True)    # JSON list
    shap_explanation = Column(Text, nullable=True)    # JSON
    raw_output = Column(Text, nullable=True)          # JSON full output
    predicted_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    is_synthetic_data = Column(Boolean, nullable=False, default=False)

    specimen = relationship("Specimen", back_populates="predictions")

    def __repr__(self) -> str:
        return (
            f"<Prediction id={self.id} specimen_id={self.specimen_id} "
            f"type={self.predicted_error_type!r}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 9 – Alerts  (populated in Phase 5/6)
# ═════════════════════════════════════════════════════════════════════════════
class Alert(Base):
    """
    Persistent alert record. Never overwritten; statuses updated independently.
    Possible review_status values:
        'pending_review' | 'under_review' | 'reviewed' | 'escalated' | 'resolved'
    """

    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    alert_id = Column(String(32), nullable=False, unique=True, index=True)
    specimen_id = Column(
        Integer, ForeignKey("specimens.id", ondelete="RESTRICT"), nullable=False
    )
    patient_reference = Column(String(64), nullable=True)
    specimen_type = Column(String(64), nullable=True)
    issue_type = Column(String(128), nullable=False)
    risk_level = Column(String(16), nullable=False)
    confidence = Column(Float, nullable=True)
    detection_source = Column(String(64), nullable=False)
    explanation = Column(Text, nullable=False)
    contributing_factors = Column(Text, nullable=True)   # JSON list
    recommended_action = Column(Text, nullable=True)
    review_status = Column(
        String(32), nullable=False, default="pending_review"
    )
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    __table_args__ = (
        CheckConstraint(
            "risk_level IN ('low','medium','high','inconclusive')",
            name="ck_alert_risk_level",
        ),
        CheckConstraint(
            "review_status IN ('pending_review','under_review','reviewed','escalated','resolved')",
            name="ck_alert_review_status",
        ),
    )

    specimen = relationship("Specimen", back_populates="alerts")
    reviews = relationship(
        "Review", back_populates="alert", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return (
            f"<Alert id={self.id} alert_id={self.alert_id!r} "
            f"risk={self.risk_level!r} status={self.review_status!r}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 10 – Reviews  (populated in Phase 6)
# ═════════════════════════════════════════════════════════════════════════════
class Review(Base):
    """
    Human review record per alert.
    Possible outcomes:
        'confirmed_issue' | 'not_confirmed' | 'requires_further_testing' | 'escalated'
    """

    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, autoincrement=True)
    alert_id = Column(
        Integer, ForeignKey("alerts.id", ondelete="RESTRICT"), nullable=False
    )
    reviewer_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewer_name = Column(String(128), nullable=True)
    review_timestamp = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    outcome = Column(String(64), nullable=False)
    notes = Column(Text, nullable=True)
    escalated_to = Column(String(128), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "outcome IN ('confirmed_issue','not_confirmed','requires_further_testing','escalated')",
            name="ck_review_outcome",
        ),
    )

    alert = relationship("Alert", back_populates="reviews")
    reviewer = relationship("User", foreign_keys=[reviewer_id])

    def __repr__(self) -> str:
        return (
            f"<Review id={self.id} alert_id={self.alert_id} outcome={self.outcome!r}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 11 – AuditLogs
# ═════════════════════════════════════════════════════════════════════════════
class AuditLog(Base):
    """
    Immutable audit trail for all significant actions.
    Records are INSERT-only – never updated or deleted.
    """

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    username = Column(String(64), nullable=True)   # Denormalized for historical record
    action = Column(String(128), nullable=False)
    entity_type = Column(String(64), nullable=True)   # e.g. 'patient', 'specimen'
    entity_id = Column(String(64), nullable=True)
    details = Column(Text, nullable=True)             # JSON or free text
    ip_address = Column(String(64), nullable=True)
    timestamp = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user = relationship("User", back_populates="audit_logs")

    def __repr__(self) -> str:
        return (
            f"<AuditLog id={self.id} action={self.action!r} "
            f"user={self.username!r} ts={self.timestamp}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 12 – SystemEvents
# ═════════════════════════════════════════════════════════════════════════════
class SystemEvent(Base):
    """
    System-level events (background worker start/stop, queue events, errors).
    Not tied to a specific user action.
    """

    __tablename__ = "system_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_type = Column(String(64), nullable=False)   # e.g. 'worker_start', 'queue_item_added'
    severity = Column(
        String(16), nullable=False, default="info"
    )  # 'info' | 'warning' | 'error'
    message = Column(Text, nullable=False)
    entity_type = Column(String(64), nullable=True)
    entity_id = Column(String(64), nullable=True)
    details = Column(Text, nullable=True)             # JSON
    timestamp = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    __table_args__ = (
        CheckConstraint(
            "severity IN ('info','warning','error')", name="ck_event_severity"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<SystemEvent id={self.id} type={self.event_type!r} "
            f"severity={self.severity!r}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# TABLE 13 – ProcessingQueue  (Phase 1 active)
# ═════════════════════════════════════════════════════════════════════════════
class ProcessingQueue(Base):
    """
    Queue of specimens waiting for or undergoing analysis.
    priority: lower number = higher priority.
    status: 'waiting' | 'processing' | 'completed' | 'failed'
    """

    __tablename__ = "processing_queue"

    id = Column(Integer, primary_key=True, autoincrement=True)
    specimen_id = Column(
        Integer, ForeignKey("specimens.id", ondelete="CASCADE"), nullable=False
    )
    priority = Column(Integer, nullable=False, default=5)
    status = Column(String(32), nullable=False, default="waiting")
    queued_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        CheckConstraint(
            "status IN ('waiting','processing','completed','failed')",
            name="ck_queue_status",
        ),
    )

    specimen = relationship("Specimen", back_populates="queue_entries")

    def __repr__(self) -> str:
        return (
            f"<ProcessingQueue id={self.id} specimen_id={self.specimen_id} "
            f"status={self.status!r} priority={self.priority}>"
        )


# ═════════════════════════════════════════════════════════════════════════════
# Engine & session factory
# ═════════════════════════════════════════════════════════════════════════════

def get_engine(db_url: str = DB_URL):
    """
    Create and return a SQLAlchemy engine.
    WAL journal mode is enabled for safer concurrent reads.
    """
    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False},
        echo=False,
    )

    # Enable WAL mode for SQLite – required for background worker + dashboard coexistence
    @event.listens_for(engine, "connect")
    def set_wal_mode(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def init_db(db_url: str = DB_URL) -> None:
    """
    Create all tables if they do not exist.
    Safe to call multiple times – does not drop or truncate existing data.
    """
    engine = get_engine(db_url)
    Base.metadata.create_all(engine)


def get_session(db_url: str = DB_URL) -> Session:
    """Return a new SQLAlchemy Session. Caller is responsible for closing it."""
    from sqlalchemy.orm import sessionmaker

    engine = get_engine(db_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return SessionLocal()
