"""
SpecimenGuard – Specimen Registration Page

Allows staff to register a specimen linked to an existing patient.
Auto-generates a unique Specimen ID. Adds to the processing queue.
"""

import streamlit as st
from datetime import date, datetime

from core.database.operations import (
    PatientNotFoundError,
    create_specimen,
    list_patients,
)
from core.registration.patient import validate_specimen_input
from core.config import (
    DEPARTMENTS,
    SHIFT_TYPES,
    SPECIMEN_TYPES,
    STORAGE_CONDITIONS,
    TRANSPORT_METHODS,
)
import pandas as pd


def render():
    st.title("🧪 Specimen Registration")
    st.caption(
        "Register a new specimen. A unique Specimen ID is generated automatically."
    )
    st.markdown("---")

    # ── Patient selector ──────────────────────────────────────────────────────
    st.subheader("Step 1: Select Patient")
    try:
        patients = list_patients()
    except Exception as e:
        st.error(f"Could not load patient list: {e}")
        return

    if not patients:
        st.warning(
            "No patients are registered yet.  \n"
            "Please register a patient first using the **Patient Registration** page."
        )
        return

    # Build a display list: "MRN – Full Name"
    patient_options = {
        f"{p['mrn']} – {p['full_name']}": p["mrn"]
        for p in patients
    }

    # Pre-select last registered patient if available
    default_key = None
    last_mrn = st.session_state.get("last_registered_mrn")
    if last_mrn:
        for label, mrn in patient_options.items():
            if mrn == last_mrn:
                default_key = label
                break

    patient_options_list = list(patient_options.keys())
    default_index = (
        patient_options_list.index(default_key)
        if default_key and default_key in patient_options_list
        else 0
    )

    selected_patient_label = st.selectbox(
        "Select Patient *",
        options=patient_options_list,
        index=default_index,
    )
    selected_mrn = patient_options[selected_patient_label]

    st.markdown("---")
    st.subheader("Step 2: Specimen Details")

    with st.form("specimen_registration_form", clear_on_submit=False):

        col1, col2 = st.columns(2)
        with col1:
            specimen_type = st.selectbox(
                "Specimen Type *",
                options=SPECIMEN_TYPES,
                index=0,
            )
        with col2:
            collection_location = st.selectbox(
                "Collection Location (optional)",
                options=[""] + DEPARTMENTS,
                index=0,
            )

        col3, col4 = st.columns(2)
        with col3:
            collection_date = st.date_input(
                "Collection Date *",
                value=date.today(),
                min_value=date(2000, 1, 1),
                max_value=date.today(),
            )
        with col4:
            collection_time = st.time_input(
                "Collection Time *",
                value=datetime.now().time(),
            )

        col5, col6 = st.columns(2)
        with col5:
            shift_type = st.selectbox(
                "Shift (optional)",
                options=[""] + SHIFT_TYPES,
                index=0,
            )
        with col6:
            volume_ml_str = st.text_input(
                "Volume (mL, optional)",
                placeholder="e.g. 5.0",
                max_chars=8,
            )

        col7, col8 = st.columns(2)
        with col7:
            storage_condition = st.selectbox(
                "Storage Condition (optional)",
                options=[""] + STORAGE_CONDITIONS,
                index=0,
            )
        with col8:
            transport_method = st.selectbox(
                "Transport Method (optional)",
                options=[""] + TRANSPORT_METHODS,
                index=0,
            )

        handling_notes = st.text_area(
            "Handling Notes (optional)",
            placeholder="Any special handling instructions...",
            height=80,
            max_chars=500,
        )
        additional_notes = st.text_area(
            "Additional Notes (optional)",
            placeholder="Any other relevant notes...",
            height=80,
            max_chars=500,
        )

        submitted = st.form_submit_button(
            "✅ Register Specimen", use_container_width=True, type="primary"
        )

    # ── Submission ────────────────────────────────────────────────────────────
    if submitted:
        cdate_str = collection_date.strftime("%Y-%m-%d")
        ctime_str = collection_time.strftime("%H:%M:%S")

        # Parse optional volume
        volume_ml = None
        if volume_ml_str and volume_ml_str.strip():
            try:
                volume_ml = float(volume_ml_str.strip())
            except ValueError:
                st.error("❌ Volume must be a numeric value (e.g. 5.0).")
                return

        # Validate
        validation = validate_specimen_input(
            specimen_type=specimen_type,
            collection_date=cdate_str,
            collection_time=ctime_str,
            volume_ml=volume_ml,
        )

        if not validation.is_valid:
            st.error("Please fix the following errors:")
            for err in validation.errors:
                st.warning(f"• {err}")
        else:
            try:
                specimen = create_specimen(
                    patient_mrn=selected_mrn,
                    specimen_type=specimen_type,
                    collection_date=cdate_str,
                    collection_time=ctime_str,
                    collection_location=collection_location if collection_location else None,
                    volume_ml=volume_ml,
                    storage_condition=storage_condition if storage_condition else None,
                    transport_method=transport_method if transport_method else None,
                    shift_type=shift_type if shift_type else None,
                    handling_notes=handling_notes.strip() if handling_notes else None,
                    additional_notes=additional_notes.strip() if additional_notes else None,
                )
                st.success(
                    f"✅ Specimen registered successfully!  \n"
                    f"**Specimen ID:** `{specimen.specimen_id}`  \n"
                    f"**Patient MRN:** {selected_mrn}  \n"
                    f"**Type:** {specimen.specimen_type}  \n"
                    f"**Status:** {specimen.status}  \n"
                    f"The specimen has been added to the processing queue."
                )
                st.session_state["last_registered_specimen_id"] = specimen.specimen_id

            except PatientNotFoundError as e:
                st.error(f"❌ Patient not found: {e}")
            except ValueError as e:
                st.error(f"❌ Validation error: {e}")
            except Exception as e:
                st.error(f"❌ Unexpected error: {e}")
