"""
SpecimenGuard – Specimen Viewer Page

Displays all registered specimens with filtering by patient MRN.
"""

import streamlit as st
import pandas as pd

from core.database.operations import list_patients, list_specimens


def render():
    st.title("📋 Specimen Viewer")
    st.caption("Browse and filter all registered specimens.")
    st.markdown("---")

    # ── Filter options ────────────────────────────────────────────────────────
    st.subheader("Filter")
    col1, col2 = st.columns([2, 1])

    with col1:
        try:
            patients = list_patients()
        except Exception as e:
            st.error(f"Could not load patient list: {e}")
            return

        patient_filter_options = ["All Patients"] + [
            f"{p['mrn']} – {p['full_name']}" for p in patients
        ]
        patient_filter = st.selectbox("Filter by Patient", options=patient_filter_options)

    with col2:
        status_filter = st.selectbox(
            "Filter by Status",
            options=["All", "registered", "queued", "processing", "completed", "rejected", "on_hold"],
        )

    # ── Load specimens ────────────────────────────────────────────────────────
    try:
        if patient_filter == "All Patients":
            specimens = list_specimens()
        else:
            selected_mrn = patient_filter.split(" – ")[0]
            specimens = list_specimens(patient_mrn=selected_mrn)
    except Exception as e:
        st.error(f"Could not load specimens: {e}")
        return

    # Apply status filter
    if status_filter != "All":
        specimens = [s for s in specimens if s.get("status") == status_filter]

    st.markdown("---")
    st.subheader(f"Specimens ({len(specimens)} found)")

    if not specimens:
        st.info(
            "No specimens found for the selected filter.  \n"
            "Register specimens on the **Specimen Registration** page."
        )
        return

    df = pd.DataFrame(specimens)

    display_cols = [
        "specimen_id", "patient_mrn", "patient_name", "specimen_type",
        "collection_date", "collection_time", "collection_location",
        "storage_condition", "transport_method", "shift_type",
        "volume_ml", "status", "created_at",
    ]
    available = [c for c in display_cols if c in df.columns]
    df_display = df[available].rename(columns={
        "specimen_id": "Specimen ID",
        "patient_mrn": "Patient MRN",
        "patient_name": "Patient Name",
        "specimen_type": "Type",
        "collection_date": "Collection Date",
        "collection_time": "Collection Time",
        "collection_location": "Location",
        "storage_condition": "Storage",
        "transport_method": "Transport",
        "shift_type": "Shift",
        "volume_ml": "Volume (mL)",
        "status": "Status",
        "created_at": "Registered At",
    })
    st.dataframe(df_display, use_container_width=True, hide_index=True)

    # ── Specimen detail expander ──────────────────────────────────────────────
    st.markdown("---")
    st.subheader("Specimen Details")
    specimen_ids = [s["specimen_id"] for s in specimens]
    selected_id = st.selectbox("Select a Specimen ID to view details", options=specimen_ids)

    if selected_id:
        specimen_detail = next((s for s in specimens if s["specimen_id"] == selected_id), None)
        if specimen_detail:
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"**Specimen ID:** `{specimen_detail['specimen_id']}`")
                st.markdown(f"**Patient MRN:** {specimen_detail['patient_mrn']}")
                st.markdown(f"**Patient Name:** {specimen_detail['patient_name']}")
                st.markdown(f"**Type:** {specimen_detail['specimen_type']}")
                st.markdown(f"**Status:** {specimen_detail['status']}")
                st.markdown(f"**Collection Date:** {specimen_detail['collection_date']}")
                st.markdown(f"**Collection Time:** {specimen_detail['collection_time']}")
            with col_b:
                st.markdown(f"**Location:** {specimen_detail.get('collection_location') or '—'}")
                st.markdown(f"**Storage:** {specimen_detail.get('storage_condition') or '—'}")
                st.markdown(f"**Transport:** {specimen_detail.get('transport_method') or '—'}")
                st.markdown(f"**Shift:** {specimen_detail.get('shift_type') or '—'}")
                st.markdown(f"**Volume (mL):** {specimen_detail.get('volume_ml') or '—'}")
                st.markdown(f"**Registered At:** {specimen_detail.get('created_at') or '—'}")

            if specimen_detail.get("handling_notes"):
                st.markdown(f"**Handling Notes:** {specimen_detail['handling_notes']}")
            if specimen_detail.get("additional_notes"):
                st.markdown(f"**Additional Notes:** {specimen_detail['additional_notes']}")
