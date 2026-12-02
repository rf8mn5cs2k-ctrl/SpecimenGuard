"""
SpecimenGuard – Specimen Analysis Page (§15 section 9)

Run rule-based AI analysis on a selected specimen.
Displays issues, risk level, contributing factors, missing data,
data sources used, and recommended action.
"""

import streamlit as st
import json
from core.database.operations import list_specimens
from core.analysis.analyzer import analyze_specimen, get_analysis_history
from core.sensors.simulator import list_sensor_readings, SIMULATED_DISCLAIMER


RISK_COLORS = {"low": "🟢", "medium": "🟡", "high": "🔴", "inconclusive": "⚪"}


def render():
    st.title("🔬 Specimen Analysis")
    st.caption(
        "Rule-based analysis of specimen data. "
        "Results are decision-support only — not a clinical diagnosis."
    )
    st.markdown("---")

    # ── Select specimen ───────────────────────────────────────────────────────
    try:
        specimens = list_specimens()
    except Exception as e:
        st.error(f"Could not load specimens: {e}")
        return

    if not specimens:
        st.info("No specimens registered yet. Register a specimen first.")
        return

    options = {
        f"{s['specimen_id']}  —  {s['patient_name']}  ({s['specimen_type']})  [{s['status']}]": s
        for s in specimens
    }
    choice = st.selectbox("Select Specimen to Analyse", list(options.keys()))
    sp = options[choice]
    sid = sp["specimen_id"]

    st.markdown(
        f"**Specimen ID:** `{sid}` | "
        f"**Type:** {sp['specimen_type']} | "
        f"**Status:** `{sp['status']}`"
    )

    # ── Show available data sources ───────────────────────────────────────────
    with st.expander("📋 Specimen Data Sources Available"):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown(f"**Patient MRN:** {sp['patient_mrn']}")
            st.markdown(f"**Collection Date:** {sp['collection_date']}")
            st.markdown(f"**Collection Time:** {sp['collection_time']}")
            st.markdown(f"**Storage Condition:** {sp.get('storage_condition') or '— (not recorded)'}")
            st.markdown(f"**Transport Method:** {sp.get('transport_method') or '— (not recorded)'}")
        with col2:
            # Sensor readings count
            try:
                readings = list_sensor_readings(sid, limit=50)
                st.markdown(f"**Simulated Sensor Readings:** {len(readings)}")
                if readings:
                    latest = readings[0]
                    st.markdown(f"**Latest Temp:** {latest.get('temperature_celsius', '—')} °C")
                    abnormal_count = sum(1 for r in readings if r.get("is_abnormal"))
                    st.markdown(f"**Abnormal Readings:** {abnormal_count} / {len(readings)}")
                    st.caption(f"⚠️ {SIMULATED_DISCLAIMER}")
            except Exception:
                st.markdown("**Sensor Readings:** unavailable")

    st.markdown("---")

    # ── Run Analysis ──────────────────────────────────────────────────────────
    if st.button("▶️ Run Analysis Now", type="primary", key="run_analysis_btn"):
        with st.spinner("Analysing specimen..."):
            try:
                result = analyze_specimen(sid)
            except Exception as e:
                st.error(f"Analysis error: {e}")
                return

        _display_analysis_result(result)

    # ── Analysis History ──────────────────────────────────────────────────────
    st.markdown("---")
    st.subheader("📜 Analysis History")
    try:
        history = get_analysis_history(sid)
    except Exception as e:
        st.error(f"Could not load history: {e}")
        return

    if not history:
        st.info("No analysis has been run for this specimen yet.")
    else:
        for i, entry in enumerate(history):
            raw = entry.get("raw_output", {})
            if isinstance(raw, str):
                try:
                    raw = json.loads(raw)
                except Exception:
                    raw = {}
            issues = raw.get("issues", [])
            score = entry.get("risk_score")
            if score is not None:
                risk = "low" if score <= 0.2 else ("medium" if score <= 0.6 else "high")
            else:
                risk = "inconclusive"
            icon = RISK_COLORS.get(risk, "⚪")
            ts = str(entry.get("predicted_at", ""))[:19]
            with st.expander(f"{icon} Analysis #{i + 1} — {ts} | Model: {entry.get('model_name', '—')}"):
                st.markdown(f"**Risk Score:** {score}")
                st.markdown(f"**Risk Level:** {icon} `{risk.upper()}`")
                if issues:
                    st.markdown("**Issues:**")
                    for iss in issues:
                        st.markdown(f"- {iss}")
                sources = entry.get("data_sources_used", [])
                if isinstance(sources, str):
                    try:
                        sources = json.loads(sources)
                    except Exception:
                        sources = []
                st.markdown(f"**Data sources used:** {', '.join(sources) if sources else '—'}")
                missing = entry.get("missing_features", [])
                if isinstance(missing, str):
                    try:
                        missing = json.loads(missing)
                    except Exception:
                        missing = []
                if missing:
                    st.markdown(f"**Missing data:** {', '.join(missing)}")


def _display_analysis_result(result: dict):
    """Render a full analysis result."""
    risk = result.get("risk_level", "inconclusive")
    icon = RISK_COLORS.get(risk, "⚪")

    # Risk badge
    if risk == "low":
        st.success(f"{icon} **Risk Level: LOW** — No significant issues detected.")
    elif risk == "medium":
        st.warning(f"{icon} **Risk Level: MEDIUM** — Potential issue detected.")
    elif risk == "high":
        st.error(f"{icon} **Risk Level: HIGH** — Significant issue requires priority review.")
    else:
        st.info(f"{icon} **Risk Level: INCONCLUSIVE** — Insufficient data for assessment.")

    st.markdown(f"**Explanation:** {result.get('explanation', '—')}")
    st.markdown(f"**Recommended Action:** {result.get('recommended_action', '—')}")

    col1, col2 = st.columns(2)
    with col1:
        issues = result.get("issues", [])
        if issues:
            st.markdown("**Issues detected:**")
            for iss in issues:
                st.markdown(f"- ⚠️ {iss}")
        else:
            st.markdown("**Issues detected:** ✅ None")

        factors = result.get("contributing_factors", [])
        if factors:
            st.markdown("**Contributing factors:** " + ", ".join(factors))

    with col2:
        missing = result.get("missing_data", [])
        if missing:
            st.markdown("**Missing data:**")
            for m in missing:
                st.markdown(f"- `{m}`")
        else:
            st.markdown("**Missing data:** None")

        sources = result.get("data_sources_used", [])
        st.markdown("**Data sources used:** " + (", ".join(sources) if sources else "—"))

    if result.get("is_inconclusive"):
        st.info(
            "ℹ️ Inconclusive – Manual Verification Required. "
            "Add sensor readings and perform a label scan for a complete assessment."
        )
