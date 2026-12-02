# SpecimenGuard Configuration
#
# All configurable values live here.
# Values that must not be inventednor treated as clinical thresholds are
# clearly marked. Sensor thresholds added in Phase 4 will be documented
# as "demonstration settings, not validated clinical limits."

import os
from dotenv import load_dotenv

load_dotenv()

# ── Database ──────────────────────────────────────────────────────────────────
DB_PATH: str = os.getenv("DB_PATH", "specimenguard.db")

# ── Application metadata ──────────────────────────────────────────────────────
APP_NAME: str = "SpecimenGuard"
APP_VERSION: str = "0.1.0-phase1"
APP_DESCRIPTION: str = (
    "AI-Powered Laboratory Specimen Monitoring, Identification, "
    "Error Prediction & Alert Management System — Educational Prototype"
)

# ── Specimen ID format ─────────────────────────────────────────────────────────
# Format: SG-YYYYMMDD-XXXXXX  (date + 6 random uppercase alphanumeric chars)
SPECIMEN_ID_PREFIX: str = "SG"
SPECIMEN_ID_RANDOM_LENGTH: int = 6

# ── Processing queue ──────────────────────────────────────────────────────────
QUEUE_POLL_INTERVAL_SECONDS: int = 5  # How often the idle check refreshes

# ── Specimen types (extensible) ───────────────────────────────────────────────
SPECIMEN_TYPES: list[str] = [
    "Blood – Whole Blood",
    "Blood – Serum",
    "Blood – Plasma",
    "Blood – EDTA",
    "Blood – Citrate",
    "Blood – Heparin",
    "Urine",
    "CSF (Cerebrospinal Fluid)",
    "Stool",
    "Swab",
    "Tissue Biopsy",
    "Sputum",
    "Other",
]

# ── Departments (extensible) ──────────────────────────────────────────────────
DEPARTMENTS: list[str] = [
    "Emergency Department",
    "Intensive Care Unit (ICU)",
    "Cardiology",
    "Oncology",
    "Pediatrics",
    "Obstetrics & Gynecology",
    "Surgery",
    "Internal Medicine",
    "Neurology",
    "Outpatient Clinic",
    "Laboratory",
    "Other",
]

# ── Storage conditions (extensible) ──────────────────────────────────────────
STORAGE_CONDITIONS: list[str] = [
    "Room Temperature",
    "Refrigerated (2–8°C)",
    "Frozen (−20°C)",
    "Frozen (−80°C)",
    "Protected from Light",
    "On Ice",
    "Unknown / Not Specified",
]

# ── Transport methods (extensible) ────────────────────────────────────────────
TRANSPORT_METHODS: list[str] = [
    "Hand-carried",
    "Pneumatic Tube System",
    "Transport Vehicle",
    "Courier",
    "Unknown / Not Specified",
]

# ── Shift types (extensible) ──────────────────────────────────────────────────
SHIFT_TYPES: list[str] = [
    "Morning (06:00–14:00)",
    "Afternoon (14:00–22:00)",
    "Night (22:00–06:00)",
    "Unknown",
]

# ── User roles ────────────────────────────────────────────────────────────────
ROLES: list[str] = ["nurse", "lab_staff", "admin"]
DEFAULT_ADMIN_USERNAME: str = "admin"
