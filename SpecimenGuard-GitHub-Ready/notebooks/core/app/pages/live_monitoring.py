"""
SpecimenGuard – Live Specimen Monitoring Page (§15 section 8)

Displays the real-time state of all specimens in the system:
Specimen ID, status, available data sources, latest sensor readings,
latest analysis result, risk category, and last update timestamp.
"""

import streamlit as st
import pandas as pd
from core.database.operations import list_specimens, get_queue_status
from core.sensors.simulator import get_latest_reading, SIMULATED_DISCLAIMER
from core.analysis.analyzer import get_analysis_history
from core.alerts.manager import list_alerts


RISK_COLORS = {
    "low": "🟢",
    "medium": "🟡",
    "high": "🔴",
    "inconclusive": "⚪",
}


def render():
    st.title("📡 Live Specimen Monitoring")
    st.caption(
        "Real-time view of all specimen states. "
        "Sensor data shown here is simulated."
    )
    st.warning(f"⚠️ {SIMULATED_DISCLAIMER}", icon="⚠️")
    st.markdown("---")

    # ── Load all specimens ────────────────────────────────────────────────────
    try:
        specimens = list_specimens()
        queue_stats = get_queue_status()
    except Exception as e:
        st.error(f"Could not load specimen data: {e}")
        return

    if not specimens:
        st.info(
            "🟢 System Active – Waiting for New Specimens or Sensor Readings.  \n"
            "No specimens registered yet. Register a specimen to begin monitoring."
        )
        return

    # ── Summary row ───────────────────────────────────────────────────────────
    total = len(specimens)
    status_counts = {}
    for s in specimens:
        st._data = status_counts.get(s["status"], 0) + 1 if False else None
        status_counts[s["status"]] = status_counts.get(s["status"], 0) + 1

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🧪 Total Specimens", total)
    c2.metric("⏳ Waiting", queue_stats.get("queue_waiting", 0))
    c3.metric("✅ Completed", queue_stats.get("queue_completed", 0))
    c4.metric("🔒 On Hold", status_counts.get("on_hold", 0))

    st.markdown("---")

    # ── Auto-refresh hint ─────────────────────────────────────────────────────
    if st.button("🔄 Refresh Monitoring View", key="refresh_live"):
        st.rerun()

    # ── Per-specimen cards ────────────────────────────────────────────────────
    for sp in specimens:
        _render_specimen_card(sp)


def _render_specimen_card(sp: dict):
    """Render monitoring card for one specimen."""
    sid = sp["specimen_id"]

    # Gather live data
    try:
        latest_sensor = get_latest_reading(sid)
    except Exception:
        latest_sensor = None

    try:
        analysis_history = get_analysis_history(sid)
        latest_analysis = analysis_history[0] if analysis_history else None
    except Exception:
        latest_analysis = None

    try:
        alerts = list_alerts(specimen_id_str=sid, limit=5)
        open_alerts = [a for a in alerts if a["review_status"] in ("pending_review", "under_review")]
    except Exception:
        open_alerts = []

    # Determine risk from latest analysis
    risk_level = "inconclusive"
    if latest_analysis and latest_analysis.get("raw_output"):
        import json
        try:
            raw = json.loads(latest_analysis["raw_output"])
        except Exception:
            raw = {}
    if latest_analysis:
        score = latest_analysis.get("risk_score")
        if score is not None:
            if score <= 0.2:
                risk_level = "low"
            elif score <= 0.6:
                risk_level = "medium"
            else:
                risk_level = "high"

    # Card header color based on status
    risk_icon = RISK_COLORS.get(risk_level, "⚪")
    alert_badge = f"  🔔 {len(open_alerts)} open alert(s)" if open_alerts else ""
    header = f"{risk_icon} `{sid}` — {sp['specimen_type']} | Status: **{sp['status']}**{alert_badge}"

    with st.expander(header, expanded=(sp["status"] == "on_hold" or bool(open_alerts))):
        col1, col2 = st.columns([2, 1])

        with col1:
            st.markdown(f"**Patient MRN:** {sp['patient_mrn']}  |  **Patient Name:** {sp['patient_name']}")
            st.markdown(f"**Collection:** {sp['collection_date']} {sp['collection_time']}")
            if sp.get("storage_condition"):
                st.markdown(f"**Storage:** {sp['storage_condition']}")
            if sp.get("transport_method"):
                st.markdown(f"**Transport:** {sp['transport_method']}")

        with col2:
            st.markdown(f"**Risk Level:** {risk_icon} `{risk_level.upper()}`")
            st.markdown(f"**Registered:** {sp.get('created_at', '—')[:19] if sp.get('created_at') else '—'}")

        # Latest sensor
        if latest_sensor:
            st.markdown("**Latest Simulated Sensor Reading:**")
            s_cols = st.columns(4)
            s_cols[0].metric("🌡️ Temp (°C)", latest_sensor.get("temperature_celsius", "—"))
            s_cols[1].metric("💧 Humidity (%)", latest_sensor.get("humidity_percent", "—"))
            s_cols[2].metric("🚚 Transport (min)", latest_sensor.get("transport_duration_minutes", "—"))
            s_cols[3].metric("🗄️ Storage (min)", latest_sensor.get("storage_duration_minutes", "—"))
            if latest_sensor.get("is_abnormal"):
                st.error("🚨 Last sensor reading is ABNORMAL (simulated)")
            ts = latest_sensor.get("reading_timestamp", "")
            if ts:
                st.caption(f"Reading time: {ts[:19]}")
        else:
            st.caption("📡 No sensor readings yet for this specimen.")

        # Latest analysis
        if latest_analysis:
            st.markdown("**Latest Analysis:**")
            st.caption(
                f"Model: {latest_analysis.get('model_name', '—')} | "
                f"Risk score: {latest_analysis.get('risk_score', '—')} | "
                f"At: {str(latest_analysis.get('predicted_at', '—'))[:19]}"
            )
        else:
            st.caption("🔬 No analysis run yet. Use **AI Agent** to process this specimen.")

        # Open alerts
        if open_alerts:
            st.markdown("**Open Alerts:**")
            for al in open_alerts:
                risk_ic = RISK_COLORS.get(al["risk_level"], "⚪")
                st.warning(
                    f"{risk_ic} `{al['alert_id']}` — {al['issue_type']} "
                    f"[{al['review_status']}]"
                )

        # Available data sources
        sources = ["registration"]
        if latest_sensor:
            sources.append("sensor (simulated)")
        if latest_analysis:
            sources.append("ai_analysis")
        st.caption(f"**Data sources available:** {', '.join(sources)}")
