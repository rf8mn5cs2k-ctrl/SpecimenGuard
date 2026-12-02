"""
SpecimenGuard – User & Administration Settings Page (§14 §15 section 15)

Role-based access management, system configuration, and audit log viewer.
In Phase 1–6, full multi-user concurrency is not enforced at the UI level.
Single-user prototype — documented limitation per §14.
"""

import streamlit as st
import pandas as pd
import json
from core.config import (
    APP_NAME, APP_VERSION,
    SPECIMEN_TYPES, DEPARTMENTS, STORAGE_CONDITIONS,
    TRANSPORT_METHODS, SHIFT_TYPES, ROLES,
)
from core.database.operations import get_recent_system_events
from core.analysis.analyzer import THRESHOLDS


def render():
    st.title("👤 User & Administration Settings")
    st.caption(
        "System configuration, demonstration settings, and audit log. "
        "Full multi-user authentication is a future enhancement — documented limitation."
    )
    st.markdown("---")

    tab1, tab2, tab3, tab4 = st.tabs([
        "📋 System Info",
        "⚙️ Demo Settings",
        "📜 Audit Log",
        "👥 User Roles (Info)",
    ])

    # ── Tab 1: System information ─────────────────────────────────────────────
    with tab1:
        st.subheader("System Information")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Application:** {APP_NAME}")
            st.markdown(f"**Version:** {APP_VERSION}")
            st.markdown("**Database:** SQLite (local)")
            st.markdown("**Framework:** Streamlit")
            st.markdown("**AI Model:** Rule-Based v1 (no external API)")
        with col2:
            st.markdown("**Camera:** Simulated (image upload)")
            st.markdown("**Sensors:** Simulated")
            st.markdown("**Clinical Status:** Educational / Research Prototype")
            st.markdown("**Not for clinical use**")

        st.markdown("---")
        st.subheader("Active Configuration")
        st.markdown("**Available Specimen Types:**")
        st.markdown("  ".join(f"`{t}`" for t in SPECIMEN_TYPES))
        st.markdown("**Available Departments:**")
        st.markdown("  ".join(f"`{d}`" for d in DEPARTMENTS))
        st.markdown("**Storage Conditions:**")
        st.markdown("  ".join(f"`{s}`" for s in STORAGE_CONDITIONS))
        st.markdown("**Transport Methods:**")
        st.markdown("  ".join(f"`{m}`" for m in TRANSPORT_METHODS))

    # ── Tab 2: Demonstration settings ─────────────────────────────────────────
    with tab2:
        st.subheader("Demonstration Thresholds")
        st.warning(
            "These are configurable DEMONSTRATION settings only. "
            "They are NOT validated clinical or laboratory reference values. "
            "Do not use these values to make clinical decisions."
        )
        st.markdown("**Current Sensor Thresholds:**")
        st.json(THRESHOLDS)
        st.caption(
            "To change thresholds, edit `core/analysis/analyzer.py` → `THRESHOLDS` "
            "and `core/sensors/simulator.py` → `DEMO_THRESHOLDS`."
        )

        st.markdown("---")
        st.subheader("Disclaimer Texts")
        st.info(
            "**Sensor disclaimer:**  \n"
            "_SIMULATED SENSOR DATA – NOT A REAL HARDWARE MEASUREMENT_"
        )
        st.info(
            "**Synthetic data disclaimer:**  \n"
            "_Synthetic Demonstration Data — Not derived from real clinical records. "
            "Do not use for clinical conclusions._"
        )
        st.info(
            "**Inconclusive result message:**  \n"
            "_Insufficient Data – Risk Assessment Inconclusive._"
        )
        st.info(
            "**Idle state message:**  \n"
            "_System Active – Waiting for New Specimens or Sensor Readings._"
        )

    # ── Tab 3: Audit log ──────────────────────────────────────────────────────
    with tab3:
        st.subheader("Recent System Events & Audit Log")
        try:
            events = get_recent_system_events(limit=50)
        except Exception as e:
            st.error(f"Could not load events: {e}")
            return

        if not events:
            st.info("No system events recorded yet.")
        else:
            df = pd.DataFrame(events)
            severity_map = {"info": "🔵", "warning": "🟡", "error": "🔴"}

            if "severity" in df.columns:
                df["severity"] = df["severity"].apply(
                    lambda s: f"{severity_map.get(s, '')} {s}"
                )
            display_cols = [
                "timestamp", "severity", "event_type",
                "message", "entity_type", "entity_id",
            ]
            available = [c for c in display_cols if c in df.columns]
            st.dataframe(df[available], use_container_width=True, hide_index=True)
            st.caption(f"Showing last {len(events)} events.")

    # ── Tab 4: User roles info ─────────────────────────────────────────────────
    with tab4:
        st.subheader("Role-Based Access — Specification")
        st.info(
            "**Limitation notice:** Full multi-user authentication and session management "
            "are planned for a future phase. The current prototype does not enforce "
            "user login for all operations. All actions are logged in the audit trail."
        )
        st.markdown("---")

        roles_data = [
            {
                "Role": "🏥 Nurse",
                "Permissions": (
                    "Register patients and specimens, "
                    "generate and print labels, "
                    "upload specimen images, "
                    "view relevant specimen information"
                ),
            },
            {
                "Role": "🔬 Laboratory Staff",
                "Permissions": (
                    "Review specimen alerts, "
                    "add review notes, "
                    "update review statuses, "
                    "inspect specimen monitoring results"
                ),
            },
            {
                "Role": "⚙️ Administrator",
                "Permissions": (
                    "Manage users and permissions, "
                    "configure system settings, "
                    "view audit logs, "
                    "manage monitoring settings"
                ),
            },
        ]
        for role in roles_data:
            with st.expander(role["Role"]):
                st.markdown(role["Permissions"])

        st.markdown("---")
        st.subheader("Security Requirements (Specification §14)")
        st.markdown(
            "- Authentication required for protected operations  \n"
            "- Patient-identifiable information is protected  \n"
            "- Full patient details are not exposed in general alerts  \n"
            "- User inputs are validated before database operations  \n"
            "- Passwords are stored as secure hashes (bcrypt) — never plain text  \n"
            "- Important actions are recorded in the audit log  \n"
            "- Demonstration data uses fictional / anonymized records  \n"
        )

    st.markdown("---")
    st.caption(
        "⚠️ SpecimenGuard is an educational and research prototype. "
        "Not for clinical use."
    )
