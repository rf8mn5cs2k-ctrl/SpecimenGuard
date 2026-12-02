"""
SpecimenGuard – Specimen ID Generator

Generates unique specimen identifiers in the format:
    SG-YYYYMMDD-XXXXXX

Where:
    SG       = SpecimenGuard prefix
    YYYYMMDD = Collection date (ISO-8601, no separator)
    XXXXXX   = 6 random uppercase alphanumeric characters

Example: SG-20261111-A3BF7C

The uniqueness guarantee is enforced at the database level (UNIQUE constraint)
and by the collision-retry loop in database/operations.py.
"""

from __future__ import annotations

import random
import string
from datetime import datetime


def generate_specimen_id(collection_date: str | None = None) -> str:
    """
    Generate a Specimen ID.

    Args:
        collection_date: ISO-8601 date string (YYYY-MM-DD).
                         If None or invalid, today's date is used.

    Returns:
        A Specimen ID string, e.g. 'SG-20261111-A3BF7C'.
    """
    # Parse the collection date; fall back to today if unparseable
    date_part = _parse_date_part(collection_date)

    # 6 random uppercase alphanumeric characters
    alphabet = string.ascii_uppercase + string.digits
    random_part = "".join(random.choices(alphabet, k=6))

    return f"SG-{date_part}-{random_part}"


def _parse_date_part(date_str: str | None) -> str:
    """
    Convert 'YYYY-MM-DD' to 'YYYYMMDD'.
    Falls back to today's date if the input is missing or unparseable.
    """
    if date_str:
        try:
            parsed = datetime.strptime(date_str.strip(), "%Y-%m-%d")
            return parsed.strftime("%Y%m%d")
        except ValueError:
            pass
    return datetime.today().strftime("%Y%m%d")


def validate_specimen_id_format(specimen_id: str) -> bool:
    """
    Return True if the specimen_id matches the expected SG-YYYYMMDD-XXXXXX format.
    Used for validation in camera recognition (Phase 2).
    """
    import re

    pattern = r"^SG-\d{8}-[A-Z0-9]{6}$"
    return bool(re.match(pattern, specimen_id.strip()))
