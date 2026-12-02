"""
SpecimenGuard – Streamlit Application Entry Point

Run with:
    py -m streamlit run app/main.py

Navigation covers all 15 required dashboard sections per §15 of the specification.
"""

import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

_APP_DIR = os.path.dirname(os.path.abspath(__file__))
if _APP_DIR not in sys.path:
    sys.path.insert(0, _APP_DIR)

import streamlit as st
from core.database.models import init_db

st.set_page_config(
    page_title="SpecimenGuard",
    page_icon="🧪",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def initialize_database():
    init_db()
    return True


initialize_database()

# ── Sidebar navigation ─────────────────────────────────────────────────────────
st.sidebar.title("🧪 SpecimenGuard")
st.sidebar.caption("AI-Powered Laboratory Specimen Management")
st.sidebar.markdown("---")

# §15: 15 required dashboard sections
PAGES = {
    "📊 Overview Dashboard":          "overview",
    "👤 Patient Registration":        "patient_registration",
    "🧪 Specimen Registration":       "specimen_registration",
    "🏷️ Label Generation":           "label_generation",
    "📷 Camera Mode":                 "camera_mode",
    "🌡️ Sensor Simulation":          "sensor_simulation",
    "🔗 Combined Monitoring":         "combined_monitoring",
    "📡 Live Specimen Monitoring":    "live_monitoring",
    "🔬 Specimen Analysis":           "specimen_analysis",
    "🔔 Alert Center":                "alert_center",
    "🩺 Human Review":                "human_review",
    "📈 Prediction History":          "prediction_history",
    "📊 Model Performance":           "model_performance",
    "⚙️ System Status":              "system_status",
    "👤 User & Admin Settings":       "admin_settings",
}

# Specimen viewer is accessible via the sidebar as a utility page
UTILITY_PAGES = {
    "📋 Specimen Viewer":             "specimen_viewer",
    "🤖 AI Agent":                    "agent_processing",
}

if "current_page" not in st.session_state:
    st.session_state.current_page = "overview"

st.sidebar.markdown("**Main Navigation**")
for label, page_key in PAGES.items():
    if st.sidebar.button(label, key=f"nav_{page_key}", use_container_width=True):
        st.session_state.current_page = page_key

st.sidebar.markdown("---")
st.sidebar.markdown("**Tools**")
for label, page_key in UTILITY_PAGES.items():
    if st.sidebar.button(label, key=f"nav_{page_key}", use_container_width=True):
        st.session_state.current_page = page_key

st.sidebar.markdown("---")
st.sidebar.caption(
    "Educational & Research Prototype  \n"
    "Not for clinical use."
)

# ── Page router ───────────────────────────────────────────────────────────────
page = st.session_state.current_page

if page == "overview":
    from pages import overview; overview.render()
elif page == "patient_registration":
    from pages import patient_registration; patient_registration.render()
elif page == "specimen_registration":
    from pages import specimen_registration; specimen_registration.render()
elif page == "label_generation":
    from pages import label_generation; label_generation.render()
elif page == "camera_mode":
    from pages import camera_mode; camera_mode.render()
elif page == "sensor_simulation":
    from pages import sensor_simulation; sensor_simulation.render()
elif page == "combined_monitoring":
    from pages import combined_monitoring; combined_monitoring.render()
elif page == "live_monitoring":
    from pages import live_monitoring; live_monitoring.render()
elif page == "specimen_analysis":
    from pages import specimen_analysis; specimen_analysis.render()
elif page == "alert_center":
    from pages import alert_center; alert_center.render()
elif page == "human_review":
    from pages import human_review; human_review.render()
elif page == "prediction_history":
    from pages import prediction_history; prediction_history.render()
elif page == "model_performance":
    from pages import model_performance; model_performance.render()
elif page == "system_status":
    from pages import system_status; system_status.render()
elif page == "admin_settings":
    from pages import admin_settings; admin_settings.render()
elif page == "specimen_viewer":
    from pages import specimen_viewer; specimen_viewer.render()
elif page == "agent_processing":
    from pages import agent_processing; agent_processing.render()
else:
    st.error(f"Unknown page: {page}")
