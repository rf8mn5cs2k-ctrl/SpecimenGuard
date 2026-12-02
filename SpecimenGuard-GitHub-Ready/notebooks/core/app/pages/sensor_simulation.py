"""
SpecimenGuard – Sensor Simulation Page (Phase 3)
"""
import streamlit as st
import pandas as pd
from core.database.operations import list_specimens
from core.sensors.simulator import (
    generate_simulated_reading,
    save_sensor_reading,
    list_sensor_readings,
    SIMULATED_DISCLAIMER,
    DEMO_THRESHOLDS,
)


def render():
    st.title("🌡️ Sensor Simulation")
    st.warning(f"⚠️ {SIMULATED_DISCLAIMER}", icon="⚠️")
    st.markdown("---")

    specimens = list_specimens()
    if not specimens:
        st.info("No specimens registered yet.")
        return

    options = {
        f"{s['specimen_id']}  —  {s['patient_name']}": s
        for s in specimens
    }
    choice = st.selectbox("Select Specimen", list(options.keys()))
    sp = options[choice]
    sid = sp["specimen_id"]

    st.markdown(f"**Specimen:** `{sid}` | Type: {sp['specimen_type']}")
    st.markdown("---")

    # --- Input form ---
    st.subheader("Add Simulated Sensor Reading")
    with st.form("sensor_form"):
        scenario = st.selectbox(
            "Scenario",
            ["normal", "abnormal_temp", "abnormal_time", "random", "custom"],
            help="Choose a preset or enter custom values.",
        )

        # Pre-fill from scenario
        if scenario != "custom":
            preset = generate_simulated_reading(scenario)
        else:
            preset = {"temperature_celsius": 5.0, "humidity_percent": 50.0,
                      "transport_duration_minutes": 30.0, "storage_duration_minutes": 120.0}

        col1, col2 = st.columns(2)
        with col1:
            temp = st.number_input(
                "Temperature (°C)",
                value=float(preset["temperature_celsius"]),
                step=0.1, format="%.1f",
            )
            humidity = st.number_input(
                "Humidity (%)",
                value=float(preset["humidity_percent"]),
                min_value=0.0, max_value=100.0, step=0.5,
            )
        with col2:
            transport = st.number_input(
                "Transport Duration (min)",
                value=float(preset["transport_duration_minutes"]),
                min_value=0.0, step=1.0,
            )
            storage = st.number_input(
                "Storage Duration (min)",
                value=float(preset["storage_duration_minutes"]),
                min_value=0.0, step=1.0,
            )
        notes = st.text_input("Notes (optional)", "")
        submitted = st.form_submit_button("💾 Save Sensor Reading")

    if submitted:
        try:
            result = save_sensor_reading(
                specimen_id_str=sid,
                temperature_celsius=temp,
                humidity_percent=humidity,
                transport_duration_minutes=transport,
                storage_duration_minutes=storage,
                notes=notes,
            )
            if result["is_abnormal"]:
                st.error("🚨 ABNORMAL reading detected based on demonstration thresholds.")
            else:
                st.success("✅ Normal reading saved.")
            st.caption(f"⚠️ {SIMULATED_DISCLAIMER}")
        except Exception as e:
            st.error(f"Error saving reading: {e}")

    # --- Thresholds info ---
    with st.expander("ℹ️ Demonstration Thresholds (not validated clinical limits)"):
        st.json(DEMO_THRESHOLDS)
        st.caption("These are configurable DEMONSTRATION settings only.")

    st.markdown("---")
    # --- History ---
    st.subheader("📜 Sensor Reading History")
    readings = list_sensor_readings(sid, limit=50)
    if not readings:
        st.info("No sensor readings recorded for this specimen yet.")
    else:
        df = pd.DataFrame(readings)
        display_cols = [
            "reading_timestamp", "temperature_celsius", "humidity_percent",
            "transport_duration_minutes", "storage_duration_minutes", "is_abnormal",
        ]
        available = [c for c in display_cols if c in df.columns]

        def _highlight(row):
            color = "background-color: #ffd6d6" if row["is_abnormal"] else ""
            return [color] * len(row)

        st.dataframe(
            df[available].style.apply(_highlight, axis=1),
            use_container_width=True,
            hide_index=True,
        )
        st.caption(f"⚠️ {SIMULATED_DISCLAIMER}")
