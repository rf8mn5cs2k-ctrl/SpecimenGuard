"""
SpecimenGuard – Model Performance Page (§15 section 13)

Displays honest information about the analysis model currently in use.
No fabricated accuracy or performance metrics are shown.
Only actual measured metrics from real data are acceptable.
"""

import streamlit as st
import json
from core.database.operations import list_specimens, get_queue_status
from core.analysis.analyzer import get_analysis_history, THRESHOLDS


def render():
    st.title("📊 Model Performance")
    st.caption(
        "Transparent information about the analysis model. "
        "No fabricated statistics. Only verified metrics from actual data."
    )
    st.markdown("---")

    # ── Current model info ────────────────────────────────────────────────────
    st.subheader("Current Analysis Model")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Model Name:** `rule_based_v1`")
        st.markdown("**Model Type:** Rule-Based Decision Engine")
        st.markdown("**Version:** 1.0")
        st.markdown("**External API Required:** No")
        st.markdown("**Training Dataset:** N/A (rule-based)")
    with col2:
        st.markdown("**Thresholds source:** Configurable demonstration settings")
        st.markdown("**Clinical validation:** Not performed")
        st.markdown(
            "**Disclaimer:** This model is for educational and research purposes only. "
            "It has not been validated for clinical use."
        )

    # ── Demonstration thresholds ──────────────────────────────────────────────
    with st.expander("⚙️ Current Demonstration Thresholds (not validated clinical limits)"):
        st.json(THRESHOLDS)
        st.caption(
            "These are configurable demonstration settings. "
            "They are NOT validated clinical or laboratory reference values. "
            "Do not use these thresholds to make clinical decisions."
        )

    st.markdown("---")

    # ── Actual usage statistics from DB ───────────────────────────────────────
    st.subheader("Actual Analysis Statistics")
    st.caption("Computed from analysis records stored in the database.")

    try:
        specimens = list_specimens()
        queue = get_queue_status()
    except Exception as e:
        st.error(f"Could not load data: {e}")
        return

    total_specimens = len(specimens)
    total_analyses = 0
    risk_counts = {"low": 0, "medium": 0, "high": 0, "inconclusive": 0}

    for sp in specimens:
        try:
            history = get_analysis_history(sp["specimen_id"])
            total_analyses += len(history)
            for entry in history:
                score = entry.get("risk_score")
                if score is None:
                    risk_counts["inconclusive"] += 1
                elif score <= 0.2:
                    risk_counts["low"] += 1
                elif score <= 0.6:
                    risk_counts["medium"] += 1
                else:
                    risk_counts["high"] += 1
        except Exception:
            continue

    col1, col2, col3, col4, col5 = st.columns(5)
    col1.metric("🧪 Specimens", total_specimens)
    col2.metric("🔬 Analyses Run", total_analyses)
    col3.metric("🟢 Low Risk", risk_counts["low"])
    col4.metric("🟡 Medium Risk", risk_counts["medium"])
    col5.metric("🔴 High Risk", risk_counts["high"])

    if total_analyses > 0:
        st.markdown("**Risk Distribution (from actual runs):**")

        import plotly.graph_objects as go
        labels = ["Low Risk", "Medium Risk", "High Risk", "Inconclusive"]
        values = [
            risk_counts["low"],
            risk_counts["medium"],
            risk_counts["high"],
            risk_counts["inconclusive"],
        ]
        colors = ["#22c55e", "#f0a500", "#ef4444", "#94a3b8"]
        # Remove zero entries
        filtered = [(l, v, c) for l, v, c in zip(labels, values, colors) if v > 0]
        if filtered:
            fl, fv, fc = zip(*filtered)
            fig = go.Figure(
                go.Pie(
                    labels=list(fl),
                    values=list(fv),
                    marker_colors=list(fc),
                    hole=0.4,
                    textinfo="label+value+percent",
                )
            )
            fig.update_layout(
                height=320,
                margin=dict(t=20, b=20, l=20, r=20),
            )
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info(
            "No analysis records yet. "
            "Run the AI Agent on specimens to generate data."
        )

    st.markdown("---")

    # ── What this model does NOT do ───────────────────────────────────────────
    st.subheader("Model Limitations")
    st.warning(
        "**This model does NOT:**\n"
        "- Diagnose medical conditions\n"
        "- Replace qualified laboratory professionals\n"
        "- Make final clinical decisions\n"
        "- Report validated clinical accuracy, precision, or recall\n"
        "- Predict hemolysis, contamination, or clotting from sensor data alone\n\n"
        "**Accuracy, precision, recall, and F1-score will only be reported "
        "when a suitable labelled dataset is available and proper evaluation is performed.**\n\n"
        "Current rule-based model: results depend entirely on completeness of input data "
        "and configured thresholds."
    )

    st.markdown("---")
    st.subheader("Synthetic Data Notice")
    st.info(
        "Any demonstration or test data used in this system is clearly labelled as:\n\n"
        "*Synthetic Demonstration Data — Not derived from real clinical records. "
        "Do not use for clinical conclusions.*"
    )

    st.caption(
        "⚠️ SpecimenGuard is an educational and research prototype. "
        "Not for clinical use."
    )
