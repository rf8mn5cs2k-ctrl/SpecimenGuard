"""
SpecimenGuard – Test A: Patient and Specimen Registration (Phase 1)

Tests covered:
  A1  Register a patient with valid data
  A2  Reject registration with missing full name
  A3  Reject registration with missing MRN
  A4  Reject duplicate MRN
  A5  Register multiple specimens for the same patient
  A6  Verify all Specimen IDs are unique
  A7  Verify Specimen ID format matches SG-YYYYMMDD-XXXXXX
  A8  Verify each specimen is linked to the correct patient
  A9  Verify the processing queue entry is created on registration
  A10 Verify list_patients returns all registered patients
  A11 Verify list_specimens returns only specimens for the filtered patient
  A12 Verify the system rejects a specimen with a non-existent patient MRN
  A13 Verify specimen requires a valid collection date
  A14 Verify specimen requires a valid collection time
  A15 Verify update_patient modifies allowed fields and writes audit log
  A16 Verify update_patient rejects disallowed fields
  A17 Verify validate_specimen_id_format accepts and rejects correctly
  A18 Verify get_queue_summary returns correct idle state
  A19 Verify queue_summary status changes after registration
"""

import os
import sys
import tempfile
import pytest

# ── Ensure project root is on path ────────────────────────────────────────────
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from core.database.models import init_db, get_session
from core.database.operations import (
    DuplicateMRNError,
    PatientNotFoundError,
    SpecimenNotFoundError,
    create_patient,
    create_specimen,
    get_patient_by_mrn,
    get_specimen_by_specimen_id,
    get_queue_status,
    list_patients,
    list_specimens,
    update_patient,
)
from core.registration.specimen import (
    generate_specimen_id,
    validate_specimen_id_format,
)
from core.registration.patient import validate_patient_input, validate_specimen_input
from core.queue.manager import get_queue_summary


# ═════════════════════════════════════════════════════════════════════════════
# Fixtures – isolated test database per test session
# ═════════════════════════════════════════════════════════════════════════════

@pytest.fixture(scope="module")
def test_db_url():
    """
    Create a temporary SQLite database for the test session.
    Deleted automatically after all tests in this module complete.
    """
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    db_url = f"sqlite:///{db_path}"
    init_db(db_url)
    yield db_url

    # Cleanup
    try:
        os.unlink(db_path)
    except OSError:
        pass


@pytest.fixture(scope="module")
def registered_patient(test_db_url):
    """A single patient registered once and shared across tests that need it."""
    return create_patient(
        full_name="Fatimah Al-Zahrani",
        mrn="TEST-MRN-001",
        date_of_birth="1990-03-15",
        gender="Female",
        department="Emergency Department",
        db_url=test_db_url,
    )


@pytest.fixture(scope="module")
def second_patient(test_db_url):
    """A second patient for multi-specimen and isolation tests."""
    return create_patient(
        full_name="Khalid Al-Otaibi",
        mrn="TEST-MRN-002",
        department="Cardiology",
        db_url=test_db_url,
    )


# ═════════════════════════════════════════════════════════════════════════════
# A1 – Register a patient with valid data
# ═════════════════════════════════════════════════════════════════════════════
def test_A1_register_valid_patient(registered_patient):
    """Patient registration succeeds with valid required fields."""
    p = registered_patient
    assert p.id is not None, "Patient must have a database-assigned ID"
    assert p.mrn == "TEST-MRN-001"
    assert p.full_name == "Fatimah Al-Zahrani"
    assert p.department == "Emergency Department"


# ═════════════════════════════════════════════════════════════════════════════
# A2 – Reject registration with missing full name
# ═════════════════════════════════════════════════════════════════════════════
def test_A2_reject_missing_full_name(test_db_url):
    """Registration must fail when full name is empty."""
    with pytest.raises(ValueError, match="full name is required"):
        create_patient(full_name="", mrn="MRN-NO-NAME", db_url=test_db_url)


# ═════════════════════════════════════════════════════════════════════════════
# A3 – Reject registration with missing MRN
# ═════════════════════════════════════════════════════════════════════════════
def test_A3_reject_missing_mrn(test_db_url):
    """Registration must fail when MRN is empty."""
    with pytest.raises(ValueError, match="MRN"):
        create_patient(full_name="Test Patient", mrn="", db_url=test_db_url)


# ═════════════════════════════════════════════════════════════════════════════
# A4 – Reject duplicate MRN
# ═════════════════════════════════════════════════════════════════════════════
def test_A4_reject_duplicate_mrn(registered_patient, test_db_url):
    """Registration must raise DuplicateMRNError for an existing MRN."""
    with pytest.raises(DuplicateMRNError):
        create_patient(
            full_name="Imposter Patient",
            mrn="TEST-MRN-001",  # already taken by registered_patient
            db_url=test_db_url,
        )


# ═════════════════════════════════════════════════════════════════════════════
# A5 – Register multiple specimens for the same patient
# ═════════════════════════════════════════════════════════════════════════════
def test_A5_multiple_specimens_same_patient(registered_patient, test_db_url):
    """A patient can have multiple specimens; all must be linked to the patient."""
    s1 = create_specimen(
        patient_mrn="TEST-MRN-001",
        specimen_type="Blood – EDTA",
        collection_date="2026-11-11",
        collection_time="08:00:00",
        db_url=test_db_url,
    )
    s2 = create_specimen(
        patient_mrn="TEST-MRN-001",
        specimen_type="Urine",
        collection_date="2026-11-11",
        collection_time="09:30:00",
        db_url=test_db_url,
    )
    s3 = create_specimen(
        patient_mrn="TEST-MRN-001",
        specimen_type="Blood – Serum",
        collection_date="2026-11-11",
        collection_time="11:00:00",
        db_url=test_db_url,
    )

    assert s1.patient_id == registered_patient.id
    assert s2.patient_id == registered_patient.id
    assert s3.patient_id == registered_patient.id

    # All three must be distinct DB rows
    assert s1.id != s2.id != s3.id


# ═════════════════════════════════════════════════════════════════════════════
# A6 – Verify all Specimen IDs are unique
# ═════════════════════════════════════════════════════════════════════════════
def test_A6_specimen_ids_are_unique(test_db_url):
    """Every specimen in the database must have a unique specimen_id."""
    specimens = list_specimens(db_url=test_db_url)
    ids = [s["specimen_id"] for s in specimens]
    assert len(ids) == len(set(ids)), (
        f"Duplicate Specimen IDs found: {[x for x in ids if ids.count(x) > 1]}"
    )


# ═════════════════════════════════════════════════════════════════════════════
# A7 – Verify Specimen ID format
# ═════════════════════════════════════════════════════════════════════════════
def test_A7_specimen_id_format(test_db_url):
    """All specimen IDs must match the SG-YYYYMMDD-XXXXXX format."""
    specimens = list_specimens(db_url=test_db_url)
    for s in specimens:
        sid = s["specimen_id"]
        assert validate_specimen_id_format(sid), (
            f"Specimen ID '{sid}' does not match expected format SG-YYYYMMDD-XXXXXX"
        )


# ═════════════════════════════════════════════════════════════════════════════
# A8 – Verify each specimen links to the correct patient
# ═════════════════════════════════════════════════════════════════════════════
def test_A8_specimen_links_correct_patient(test_db_url):
    """Specimens registered under TEST-MRN-001 must not appear under TEST-MRN-002."""
    specimens_p1 = list_specimens(patient_mrn="TEST-MRN-001", db_url=test_db_url)
    specimens_p2 = list_specimens(patient_mrn="TEST-MRN-002", db_url=test_db_url)

    ids_p1 = {s["specimen_id"] for s in specimens_p1}
    ids_p2 = {s["specimen_id"] for s in specimens_p2}

    assert ids_p1.isdisjoint(ids_p2), (
        f"Specimen IDs found in both patients: {ids_p1 & ids_p2}"
    )


# ═════════════════════════════════════════════════════════════════════════════
# A9 – Processing queue entry created on specimen registration
# ═════════════════════════════════════════════════════════════════════════════
def test_A9_queue_entry_created_on_registration(test_db_url):
    """Registering a specimen must automatically create a queue entry."""
    from core.database.models import ProcessingQueue, get_session

    specimen = create_specimen(
        patient_mrn="TEST-MRN-001",
        specimen_type="Sputum",
        collection_date="2026-11-11",
        collection_time="14:00:00",
        db_url=test_db_url,
    )

    session = get_session(test_db_url)
    try:
        queue_entry = (
            session.query(ProcessingQueue)
            .filter_by(specimen_id=specimen.id)
            .first()
        )
        assert queue_entry is not None, (
            f"No queue entry found for specimen {specimen.specimen_id}"
        )
        assert queue_entry.status == "waiting", (
            f"Expected status 'waiting', got '{queue_entry.status}'"
        )
    finally:
        session.close()


# ═════════════════════════════════════════════════════════════════════════════
# A10 – list_patients returns all registered patients
# ═════════════════════════════════════════════════════════════════════════════
def test_A10_list_patients_returns_all(registered_patient, second_patient, test_db_url):
    """list_patients must include all registered patients."""
    patients = list_patients(db_url=test_db_url)
    mrns = {p["mrn"] for p in patients}
    assert "TEST-MRN-001" in mrns, "TEST-MRN-001 missing from patient list"
    assert "TEST-MRN-002" in mrns, "TEST-MRN-002 missing from patient list"


# ═════════════════════════════════════════════════════════════════════════════
# A11 – list_specimens filters by patient MRN
# ═════════════════════════════════════════════════════════════════════════════
def test_A11_list_specimens_filters_by_patient(test_db_url):
    """list_specimens(patient_mrn=X) must return only specimens for patient X."""
    # Register a specimen under TEST-MRN-002
    s_p2 = create_specimen(
        patient_mrn="TEST-MRN-002",
        specimen_type="Blood – Heparin",
        collection_date="2026-11-11",
        collection_time="07:00:00",
        db_url=test_db_url,
    )

    specimens_p2 = list_specimens(patient_mrn="TEST-MRN-002", db_url=test_db_url)
    for s in specimens_p2:
        assert s["patient_mrn"] == "TEST-MRN-002", (
            f"Specimen {s['specimen_id']} has MRN {s['patient_mrn']}, expected TEST-MRN-002"
        )


# ═════════════════════════════════════════════════════════════════════════════
# A12 – Reject specimen with non-existent patient MRN
# ═════════════════════════════════════════════════════════════════════════════
def test_A12_reject_specimen_unknown_patient(test_db_url):
    """create_specimen must raise PatientNotFoundError for unknown MRN."""
    with pytest.raises(PatientNotFoundError):
        create_specimen(
            patient_mrn="MRN-DOES-NOT-EXIST-XYZ",
            specimen_type="Blood – EDTA",
            collection_date="2026-11-11",
            collection_time="08:00:00",
            db_url=test_db_url,
        )


# ═════════════════════════════════════════════════════════════════════════════
# A13 – Reject specimen with invalid collection date
# ═════════════════════════════════════════════════════════════════════════════
def test_A13_reject_invalid_collection_date(test_db_url):
    """create_specimen must fail when collection_date is malformed."""
    with pytest.raises(ValueError):
        create_specimen(
            patient_mrn="TEST-MRN-001",
            specimen_type="Urine",
            collection_date="not-a-date",
            collection_time="08:00:00",
            db_url=test_db_url,
        )


# ═════════════════════════════════════════════════════════════════════════════
# A14 – Reject specimen with empty collection time
# ═════════════════════════════════════════════════════════════════════════════
def test_A14_reject_missing_collection_time(test_db_url):
    """create_specimen must fail when collection_time is empty."""
    with pytest.raises(ValueError, match="time is required"):
        create_specimen(
            patient_mrn="TEST-MRN-001",
            specimen_type="Blood – EDTA",
            collection_date="2026-11-11",
            collection_time="",
            db_url=test_db_url,
        )


# ═════════════════════════════════════════════════════════════════════════════
# A15 – update_patient modifies allowed fields and writes audit log
# ═════════════════════════════════════════════════════════════════════════════
def test_A15_update_patient_allowed_fields(registered_patient, test_db_url):
    """update_patient must successfully update allowed fields."""
    updated = update_patient(
        mrn="TEST-MRN-001",
        updates={"department": "Oncology", "notes": "Updated note for test"},
        db_url=test_db_url,
    )
    assert updated.department == "Oncology"
    assert updated.notes == "Updated note for test"


def test_A15b_update_patient_audit_log_written(test_db_url):
    """An audit log entry must be written after update_patient."""
    from core.database.models import AuditLog, get_session

    update_patient(
        mrn="TEST-MRN-001",
        updates={"notes": "Second audit test"},
        db_url=test_db_url,
    )

    session = get_session(test_db_url)
    try:
        logs = (
            session.query(AuditLog)
            .filter_by(action="patient_updated", entity_id="TEST-MRN-001")
            .all()
        )
        assert len(logs) >= 1, "No audit log found for patient_updated action"
    finally:
        session.close()


# ═════════════════════════════════════════════════════════════════════════════
# A16 – update_patient rejects disallowed fields
# ═════════════════════════════════════════════════════════════════════════════
def test_A16_update_patient_rejects_mrn_change(test_db_url):
    """update_patient must raise ValueError if attempting to change the MRN."""
    with pytest.raises(ValueError, match="restricted"):
        update_patient(
            mrn="TEST-MRN-001",
            updates={"mrn": "DIFFERENT-MRN"},
            db_url=test_db_url,
        )


# ═════════════════════════════════════════════════════════════════════════════
# A17 – validate_specimen_id_format
# ═════════════════════════════════════════════════════════════════════════════
def test_A17_specimen_id_format_validation():
    """validate_specimen_id_format must accept valid and reject invalid formats."""
    # Valid
    assert validate_specimen_id_format("SG-20261111-AB3F7C") is True
    assert validate_specimen_id_format("SG-20000101-000000") is True
    assert validate_specimen_id_format("SG-20261111-ZZZZZZ") is True

    # Invalid
    assert validate_specimen_id_format("SG-2026111-AB3F7C") is False   # Short date
    assert validate_specimen_id_format("SG-20261111-AB3F") is False      # Short random
    assert validate_specimen_id_format("XX-20261111-AB3F7C") is False    # Wrong prefix
    assert validate_specimen_id_format("SG20261111AB3F7C") is False      # No dashes
    assert validate_specimen_id_format("") is False


# ═════════════════════════════════════════════════════════════════════════════
# A18 – Queue summary returns idle state when empty
# ═════════════════════════════════════════════════════════════════════════════
def test_A18_queue_idle_state_on_empty_db():
    """
    A freshly initialized DB with no specimens must report idle state.
    Uses a separate temporary database to guarantee isolation.
    """
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        fresh_db_path = f.name

    fresh_db_url = f"sqlite:///{fresh_db_path}"
    try:
        from core.database.models import get_engine
        engine = get_engine(fresh_db_url)
        from core.database.models import Base
        Base.metadata.create_all(engine)

        summary = get_queue_summary(db_url=fresh_db_url)
        assert summary["is_idle"] is True, (
            f"Expected idle=True on empty DB, got: {summary}"
        )
        assert "Waiting" in summary["status_message"], (
            f"Expected idle message to contain 'Waiting', got: {summary['status_message']}"
        )
    finally:
        # Dispose engine connections before removing file (required on Windows)
        try:
            engine.dispose()
        except Exception:
            pass
        # Also remove WAL and SHM sidecar files
        for suffix in ("", "-wal", "-shm"):
            try:
                os.unlink(fresh_db_path + suffix)
            except OSError:
                pass


# ═════════════════════════════════════════════════════════════════════════════
# A19 – Queue summary updates after specimen registration
# ═════════════════════════════════════════════════════════════════════════════
def test_A19_queue_status_after_registration(test_db_url):
    """After registering a specimen, queue_waiting must be > 0."""
    summary = get_queue_summary(db_url=test_db_url)
    # We've registered multiple specimens in previous tests
    total_in_queue = summary["waiting"] + summary["processing"] + summary["completed"]
    assert total_in_queue > 0, (
        "Expected queue to have entries after multiple specimen registrations"
    )


# ═════════════════════════════════════════════════════════════════════════════
# Validation layer unit tests (no database required)
# ═════════════════════════════════════════════════════════════════════════════

def test_validate_patient_input_valid():
    result = validate_patient_input("Ahmad Al-Rashidi", "MRN-VALID-001")
    assert result.is_valid is True
    assert result.errors == []


def test_validate_patient_input_empty_name():
    result = validate_patient_input("", "MRN-001")
    assert result.is_valid is False
    assert any("name" in e.lower() for e in result.errors)


def test_validate_patient_input_empty_mrn():
    result = validate_patient_input("Test Name", "")
    assert result.is_valid is False
    assert any("MRN" in e or "mrn" in e.lower() for e in result.errors)


def test_validate_patient_input_future_dob():
    result = validate_patient_input(
        "Test Name", "MRN-001", date_of_birth="2099-01-01"
    )
    assert result.is_valid is False
    assert any("future" in e.lower() for e in result.errors)


def test_validate_patient_input_invalid_dob_format():
    result = validate_patient_input(
        "Test Name", "MRN-001", date_of_birth="11/11/2000"
    )
    assert result.is_valid is False


def test_validate_specimen_input_valid():
    result = validate_specimen_input(
        specimen_type="Blood – EDTA",
        collection_date="2026-11-11",
        collection_time="08:30:00",
        volume_ml=5.0,
    )
    assert result.is_valid is True


def test_validate_specimen_input_missing_type():
    result = validate_specimen_input(
        specimen_type="",
        collection_date="2026-11-11",
        collection_time="08:30:00",
    )
    assert result.is_valid is False


def test_validate_specimen_input_bad_date():
    result = validate_specimen_input(
        specimen_type="Urine",
        collection_date="11-11-2026",  # Wrong format
        collection_time="08:30",
    )
    assert result.is_valid is False


def test_validate_specimen_input_negative_volume():
    result = validate_specimen_input(
        specimen_type="Blood – EDTA",
        collection_date="2026-11-11",
        collection_time="08:00",
        volume_ml=-2.0,
    )
    assert result.is_valid is False
    assert any("positive" in e.lower() for e in result.errors)


def test_generate_specimen_id_format():
    """Generated Specimen ID must always match the expected format."""
    for _ in range(20):
        sid = generate_specimen_id("2026-11-11")
        assert validate_specimen_id_format(sid), f"Generated ID failed format check: {sid}"


def test_generate_specimen_id_fallback_date():
    """generate_specimen_id must not crash on None or invalid date input."""
    sid_none = generate_specimen_id(None)
    assert validate_specimen_id_format(sid_none)

    sid_invalid = generate_specimen_id("not-a-date")
    assert validate_specimen_id_format(sid_invalid)
