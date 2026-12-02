"""
SpecimenGuard – Patient Registration Validation

Input validation logic for patient registration forms.
Validation runs before any database operation.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PatientValidationResult:
    """Holds the result of patient input validation."""
    is_valid: bool
    errors: list[str] = field(default_factory=list)


def validate_patient_input(
    full_name: str | None,
    mrn: str | None,
    date_of_birth: str | None = None,
    gender: str | None = None,
    department: str | None = None,
) -> PatientValidationResult:
    """
    Validate patient registration input.

    Returns a PatientValidationResult with is_valid=True if all checks pass,
    or is_valid=False with a populated errors list if any check fails.
    """
    errors: list[str] = []

    # ── Full name ─────────────────────────────────────────────────────────────
    name = (full_name or "").strip()
    if not name:
        errors.append("Patient full name is required.")
    elif len(name) < 2:
        errors.append("Patient name must be at least 2 characters.")
    elif len(name) > 128:
        errors.append("Patient name must not exceed 128 characters.")
    elif re.search(r"[<>&\"']", name):
        errors.append("Patient name contains invalid characters.")

    # ── MRN ───────────────────────────────────────────────────────────────────
    mrn_val = (mrn or "").strip()
    if not mrn_val:
        errors.append("Medical Record Number (MRN) is required.")
    elif len(mrn_val) < 3:
        errors.append("MRN must be at least 3 characters.")
    elif len(mrn_val) > 64:
        errors.append("MRN must not exceed 64 characters.")
    elif not re.match(r"^[A-Za-z0-9\-_]+$", mrn_val):
        errors.append(
            "MRN may only contain letters, digits, hyphens, and underscores."
        )

    # ── Date of birth (optional) ──────────────────────────────────────────────
    if date_of_birth:
        dob = date_of_birth.strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", dob):
            errors.append(
                "Date of birth must be in YYYY-MM-DD format (e.g. 1985-04-23)."
            )
        else:
            try:
                from datetime import datetime, date

                parsed = datetime.strptime(dob, "%Y-%m-%d").date()
                today = date.today()
                if parsed > today:
                    errors.append("Date of birth cannot be in the future.")
                if parsed.year < 1900:
                    errors.append("Date of birth year must be 1900 or later.")
            except ValueError:
                errors.append("Date of birth is not a valid calendar date.")

    # ── Gender (optional) ─────────────────────────────────────────────────────
    if gender:
        allowed_genders = {"Male", "Female", "Other", "Prefer not to say"}
        if gender.strip() not in allowed_genders:
            errors.append(
                f"Gender must be one of: {', '.join(sorted(allowed_genders))}."
            )

    return PatientValidationResult(is_valid=len(errors) == 0, errors=errors)


def validate_specimen_input(
    specimen_type: str | None,
    collection_date: str | None,
    collection_time: str | None,
    volume_ml: float | str | None = None,
) -> PatientValidationResult:
    """
    Validate specimen registration input.

    Returns a PatientValidationResult (reused dataclass) with errors.
    """
    errors: list[str] = []

    # ── Specimen type ─────────────────────────────────────────────────────────
    if not (specimen_type or "").strip():
        errors.append("Specimen type is required.")

    # ── Collection date ───────────────────────────────────────────────────────
    cdate = (collection_date or "").strip()
    if not cdate:
        errors.append("Collection date is required.")
    elif not re.match(r"^\d{4}-\d{2}-\d{2}$", cdate):
        errors.append("Collection date must be in YYYY-MM-DD format.")
    else:
        try:
            from datetime import datetime, date, timedelta

            parsed = datetime.strptime(cdate, "%Y-%m-%d").date()
            today = date.today()
            if parsed > today + timedelta(days=1):
                errors.append("Collection date cannot be more than 1 day in the future.")
            if parsed.year < 2000:
                errors.append("Collection date year must be 2000 or later.")
        except ValueError:
            errors.append("Collection date is not a valid calendar date.")

    # ── Collection time ───────────────────────────────────────────────────────
    ctime = (collection_time or "").strip()
    if not ctime:
        errors.append("Collection time is required.")
    elif not re.match(r"^\d{2}:\d{2}(:\d{2})?$", ctime):
        errors.append("Collection time must be in HH:MM or HH:MM:SS format.")
    else:
        try:
            parts = ctime.split(":")
            h, m = int(parts[0]), int(parts[1])
            if not (0 <= h <= 23 and 0 <= m <= 59):
                errors.append("Collection time contains an invalid hour or minute.")
        except (ValueError, IndexError):
            errors.append("Collection time is not a valid time.")

    # ── Volume (optional) ─────────────────────────────────────────────────────
    if volume_ml is not None and volume_ml != "":
        try:
            vol = float(volume_ml)
            if vol <= 0:
                errors.append("Specimen volume must be a positive number.")
            if vol > 1000:
                errors.append("Specimen volume seems unrealistically large (> 1000 mL).")
        except (ValueError, TypeError):
            errors.append("Specimen volume must be a numeric value.")

    return PatientValidationResult(is_valid=len(errors) == 0, errors=errors)
