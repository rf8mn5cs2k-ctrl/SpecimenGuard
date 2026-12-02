"""
SpecimenGuard – Patient Registration Page

Allows authorized staff to register a new patient with validated inputs.
Prevents duplicate MRNs. Maintains audit trail.
"""

import streamlit as st
from core.database.operations import (
    DuplicateMRNError,
    create_patient,
    list_patients,
)
from core.registration.patient import validate_patient_input
from core.config import DEPARTMENTS
import pandas as pd


def render():
    st.title("👤 Patient Registration")
    st.caption("Register a new patient. All fields marked * are required.")
    st.markdown("---")

    # ── Registration form ─────────────────────────────────────────────────────
    with st.form("patient_registration_form", clear_on_submit=False):
        st.subheader("Patient Information")

        col1, col2 = st.columns(2)
        with col1:
            full_name = st.text_input(
                "Full Name *",
                placeholder="e.g. Ahmad Al-Rashidi",
                max_chars=128,
            )
        with col2:
            mrn = st.text_input(
                "Medical Record Number (MRN) *",
                placeholder="e.g. MRN-2026-001234",
                max_chars=64,
                help="Unique identifier for this patient. Letters, digits, hyphens, underscores only.",
            )

        col3, col4 = st.columns(2)
        with col3:
            date_of_birth = st.text_input(
                "Date of Birth (optional)",
                placeholder="YYYY-MM-DD",
                max_chars=10,
            )
        with col4:
            gender = st.selectbox(
                "Gender (optional)",
                options=["", "Male", "Female", "Other", "Prefer not to say"],
                index=0,
            )

        department = st.selectbox(
            "Department / Collection Location (optional)",
            options=[""] + DEPARTMENTS,
            index=0,
        )

        contact_number = st.text_input(
            "Contact Number (optional)",
            placeholder="e.g. +966-50-123-4567",
            max_chars=32,
        )

        notes = st.text_area(
            "Notes (optional)",
            placeholder="Any relevant patient notes...",
            max_chars=500,
            height=80,
        )

        submitted = st.form_submit_button(
            "✅ Register Patient", use_container_width=True, type="primary"
        )

    # ── Form submission ───────────────────────────────────────────────────────
    if submitted:
        # Client-side validation first
        validation = validate_patient_input(
            full_name=full_name,
            mrn=mrn,
            date_of_birth=date_of_birth or None,
            gender=gender or None,
            department=department or None,
        )

        if not validation.is_valid:
            st.error("Please fix the following errors before registering:")
            for err in validation.errors:
                st.warning(f"• {err}")
        else:
            try:
                patient = create_patient(
                    full_name=full_name.strip(),
                    mrn=mrn.strip(),
                    date_of_birth=date_of_birth.strip() if date_of_birth else None,
                    gender=gender if gender else None,
                    department=department if department else None,
                    contact_number=contact_number.strip() if contact_number else None,
                    notes=notes.strip() if notes else None,
                )
                st.success(
                    f"✅ Patient registered successfully!  \n"
                    f"**Name:** {patient.full_name}  \n"
                    f"**MRN:** {patient.mrn}  \n"
                    f"**Internal ID:** {patient.id}"
                )
                # Store the last registered MRN in session for specimen registration
                st.session_state["last_registered_mrn"] = patient.mrn

            except DuplicateMRNError as e:
                st.error(f"❌ Duplicate MRN: {e}")
            except ValueError as e:
                st.error(f"❌ Validation error: {e}")
            except Exception as e:
                st.error(f"❌ Unexpected error during registration: {e}")

    st.markdown("---")

    # ── Existing patients list ────────────────────────────────────────────────
    st.subheader("Registered Patients")
    try:
        patients = list_patients()
    except Exception as e:
        st.error(f"Could not load patient list: {e}")
        return

    if not patients:
        st.info("No patients registered yet.")
    else:
        st.caption(f"Total: {len(patients)} patient(s)")
        df = pd.DataFrame(patients)
        display_cols = [
            "mrn", "full_name", "date_of_birth", "gender",
            "department", "specimen_count", "created_at"
        ]
        available = [c for c in display_cols if c in df.columns]
        df_display = df[available].rename(columns={
            "mrn": "MRN",
            "full_name": "Full Name",
            "date_of_birth": "Date of Birth",
            "gender": "Gender",
            "department": "Department",
            "specimen_count": "Specimens",
            "created_at": "Registered At",
        })
        st.dataframe(df_display, use_container_width=True, hide_index=True)
