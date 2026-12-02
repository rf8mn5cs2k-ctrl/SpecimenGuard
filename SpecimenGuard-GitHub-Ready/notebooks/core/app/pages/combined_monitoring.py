"""
SpecimenGuard – Combined Monitoring Page (§5 §15 section 7)

Combines Manual, Camera, and Sensor data for a selected specimen
into a single unified view, then passes it to the AI Agent.
"""

import streamlit as st
import json
from core.database.operations import list_specimens
from core.sensors.simulator import list_sensor_readings, SIMULATED_DISCLAIMER
from core.analysis.analyzer import get_analysis_history
from core.alerts.manager import list_alerts
from core.agent.agent import process_specimen


RISK_COLORS = {"low": "🟢", "medium": "🟡", "high": "🔴", "inconclusive": "⚪"}
SOURCE_LABELS = {
    "specimen_registration": "✅ Manual Registration",
    "sensor_readings": "🌡️ Sensor (Simulated)",
    "camera_ocr": "📷 Camera / OCR",
    "label_scan": "🏷️ Label Scan",
}


def render():
    st.title("🔗 Combined Monitoring")
    st.caption(
        "Combines Manual, Camera, and Sensor Mode data for a single specimen. "
        "Each data source is clearly labelled. "
        "Unavailable sources are reported — not fabricated."
    )
    st.markdown("---")

    # ── Select specimen ───────────────────────────────────────────────────────
    try:
        specimens = list_specimens()
    except Exception as e:
        st.error(f"Could not load specimens: {e}")
        return

    if not specimens:
        st.info("No specimens registered yet.")
        return

    options = {
        f"{s['specimen_id']}  —  {s['patient_name']}  ({s['specimen_type']})": s
        for s in specimens
    }
    choice = st.selectbox("Select Specimen", list(options.keys()), key="combined_sel")
    sp = options[choice]
    sid = sp["specimen_id"]

    st.markdown(f"**Specimen ID:** `{sid}`  |  **Status:** `{sp['status']}`")
    st.markdown("---")

    # ── Three columns: one per mode ───────────────────────────────────────────
    m_col, c_col, s_col = st.columns(3)

    with m_col:
        st.subheader("📋 Manual Mode")
        st.markdown(f"**Type:** {sp['specimen_type']}")
        st.markdown(f"**MRN:** {sp['patient_mrn']}")
        st.markdown(f"**Collection:** {sp['collection_date']} {sp['collection_time']}")
        st.markdown(f"**Storage:** {sp.get('storage_condition') or '—'}")
        st.markdown(f"**Transport:** {sp.get('transport_method') or '—'}")
        st.success("✅ Registration data available")

    with c_col:
        st.subheader("📷 Camera Mode")
        try:
            from core.database.models import CameraAnalysis, Specimen, get_session
            session = get_session()
            try:
                db_sp = session.query(Specimen).filter_by(specimen_id=sid).first()
                if db_sp:
                    cam = (
                        session.query(CameraAnalysis)
                        .filter_by(specimen_id=db_sp.id)
                        .order_by(CameraAnalysis.analyzed_at.desc())
                        .first()
                    )
                    if cam:
                        st.markdown(f"**Match status:** `{cam.match_status or '—'}`")
                        st.markdown(f"**Quality:** `{cam.quality_status or '—'}`")
                        st.markdown(f"**Recognition:** `{cam.recognition_status or '—'}`")
                        if cam.barcode_decoded:
                            st.markdown(f"**Decoded ID:** `{cam.barcode_decoded}`")
                        ts = cam.analyzed_at
                        if ts:
                            st.caption(f"Scanned: {str(ts)[:19]}")
                        if cam.match_status == "match":
                            st.success("✅ Label verified")
                        elif cam.match_status == "mismatch":
                            st.error("❌ Label mismatch detected")
                        else:
                            st.warning("⚠️ Label scan inconclusive")
                    else:
                        st.warning("⚠️ No label scan performed yet")
                        st.caption("Go to Camera Mode to scan the label.")
                else:
                    st.warning("⚠️ Specimen not found in DB")
            finally:
                session.close()
        except Exception as e:
            st.warning(f"⚠️ Camera data unavailable: {e}")

    with s_col:
        st.subheader("🌡️ Sensor Mode")
        st.caption(f"⚠️ {SIMULATED_DISCLAIMER}")
        try:
            readings = list_sensor_readings(sid, limit=5)
            if readings:
                latest = readings[0]
                st.markdown(f"**Temp:** {latest.get('temperature_celsius', '—')} °C")
                st.markdown(f"**Humidity:** {latest.get('humidity_percent', '—')} %")
                st.markdown(f"**Transport:** {latest.get('transport_duration_minutes', '—')} min")
                st.markdown(f"**Storage:** {latest.get('storage_duration_minutes', '—')} min")
                abnormal_count = sum(1 for r in readings if r.get("is_abnormal"))
                if abnormal_count:
                    st.error(f"🚨 {abnormal_count} abnormal reading(s) in last {len(readings)}")
                else:
                    st.success(f"✅ {len(readings)} reading(s) — all normal")
            else:
                st.warning("⚠️ No sensor readings recorded yet")
                st.caption("Go to Sensor Simulation to add readings.")
        except Exception as e:
            st.warning(f"⚠️ Sensor data unavailable: {e}")

    st.markdown("---")

    # ── AI Analysis Summary ───────────────────────────────────────────────────
    st.subheader("🤖 AI Analysis Summary")

    col_run, _ = st.columns([1, 3])
    with col_run:
        run_btn = st.button("▶️ Run / Re-run Agent", type="primary", key="combined_run_agent")

    if run_btn:
        with st.spinner("Processing..."):
            try:
                result = process_specimen(sid)
            except Exception as e:
                st.error(f"Agent error: {e}")
                return

        risk = result.get("risk_level", "inconclusive")
        icon = RISK_COLORS.get(risk, "⚪")
        if risk == "low":
            st.success(f"{icon} **Risk: LOW** — {result.get('explanation', '')}")
        elif risk == "medium":
            st.warning(f"{icon} **Risk: MEDIUM** — {result.get('explanation', '')}")
        elif risk == "high":
            st.error(f"{icon} **Risk: HIGH** — {result.get('explanation', '')}")
        else:
            st.info(f"{icon} **Risk: INCONCLUSIVE** — {result.get('explanation', '')}")

        st.markdown(f"**Recommended Action:** {result.get('recommended_action', '—')}")

        alerts_created = result.get("alerts_created", [])
        if alerts_created:
            st.markdown(f"**🔔 Alerts generated:** {', '.join(alerts_created)}")
            st.markdown("Review alerts on the **Alert Center** or **Human Review** page.")

    # ── Latest analysis history ───────────────────────────────────────────────
    try:
        history = get_analysis_history(sid)
        if history:
            latest_hist = history[0]
            score = latest_hist.get("risk_score")
            if score is not None:
                risk_hist = "low" if score <= 0.2 else ("medium" if score <= 0.6 else "high")
            else:
                risk_hist = "inconclusive"
            icon_hist = RISK_COLORS.get(risk_hist, "⚪")
            ts = str(latest_hist.get("predicted_at", ""))[:19]
            st.info(
                f"Last analysis: {icon_hist} **{risk_hist.upper()}** | "
                f"Model: {latest_hist.get('model_name', '—')} | "
                f"At: {ts}"
            )
    except Exception:
        pass

    # ── Open alerts ───────────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("🔔 Open Alerts for This Specimen")
    try:
        alerts = list_alerts(specimen_id_str=sid, limit=20)
        open_alerts = [a for a in alerts if a["review_status"] in ("pending_review", "under_review")]
        if open_alerts:
            for al in open_alerts:
                risk_ic = RISK_COLORS.get(al["risk_level"], "⚪")
                st.warning(
                    f"{risk_ic} `{al['alert_id']}` — {al['issue_type']} "
                    f"[{al['review_status']}]  |  {al.get('explanation', '')[:120]}"
                )
        else:
            st.success("✅ No open alerts for this specimen.")
    except Exception as e:
        st.warning(f"Could not load alerts: {e}")

    st.caption(
        "⚠️ Each data source is listed separately. "
        "Missing data is reported as unavailable — not fabricated."
    )
