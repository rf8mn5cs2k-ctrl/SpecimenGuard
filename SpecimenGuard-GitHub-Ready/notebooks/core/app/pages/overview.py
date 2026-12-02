"""
SpecimenGuard – Overview Dashboard Page

Displays system-wide statistics: patient count, specimen count,
queue state, alert summary, and idle message when no specimens are queued.
"""

import streamlit as st
import plotly.graph_objects as go
import pandas as pd

from core.database.operations import get_queue_status, get_recent_system_events
from core.alerts.manager import get_alert_stats


def render():
    st.title("📊 Overview Dashboard")
    st.caption(
        "SpecimenGuard — Educational & Research Prototype | "
        "Not for clinical use."
    )
    st.markdown("---")

    # ── Fetch live stats ──────────────────────────────────────────────────────
    try:
        stats = get_queue_status()
        alert_stats = get_alert_stats()
        events = get_recent_system_events(limit=10)
    except Exception as e:
        st.error(f"Could not load dashboard statistics: {e}")
        return

    # ── System status banner ──────────────────────────────────────────────────
    status_msg = stats.get("system_status", "")
    if "Processing" in status_msg:
        st.success(f"⚙️ {status_msg}")
    elif "Waiting" in status_msg and stats.get("queue_waiting", 0) > 0:
        st.warning(f"⏳ {status_msg}")
    else:
        st.info(f"🟢 {status_msg}")

    st.markdown("---")

    # ── KPI metrics row 1: patients & specimens ───────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("👥 Total Patients", stats.get("total_patients", 0))
    with col2:
        st.metric("🧪 Total Specimens", stats.get("total_specimens", 0))
    with col3:
        st.metric("⏳ Awaiting Processing", stats.get("queue_waiting", 0))
    with col4:
        st.metric("✅ Completed", stats.get("queue_completed", 0))

    # ── KPI metrics row 2: alerts ─────────────────────────────────────────────
    st.markdown("### Alert Summary")
    ac1, ac2, ac3, ac4, ac5 = st.columns(5)
    ac1.metric("🔔 Total Alerts", alert_stats.get("total", 0))
    ac2.metric("🕐 Pending Review", alert_stats.get("pending_review", 0))
    ac3.metric("🔍 Under Review", alert_stats.get("under_review", 0))
    ac4.metric("🔴 High Risk", alert_stats.get("high_risk", 0))
    ac5.metric("✅ Resolved", alert_stats.get("resolved", 0))

    # ── Queue breakdown ───────────────────────────────────────────────────────
    st.markdown("### Processing Queue")
    q_waiting = stats.get("queue_waiting", 0)
    q_processing = stats.get("queue_processing", 0)
    q_completed = stats.get("queue_completed", 0)
    q_failed = stats.get("queue_failed", 0)

    if q_waiting == 0 and q_processing == 0 and q_completed == 0 and q_failed == 0:
        st.info(
            "No specimens have been registered yet.  \n"
            "Use **Patient Registration** to add a patient, then **Specimen Registration** "
            "to register a specimen."
        )
    else:
        col_a, col_b, col_c, col_d = st.columns(4)
        col_a.metric("⏳ Waiting", q_waiting)
        col_b.metric("⚙️ Processing", q_processing)
        col_c.metric("✅ Completed", q_completed)
        col_d.metric("❌ Failed", q_failed)

        # Donut chart
        if q_waiting + q_processing + q_completed + q_failed > 0:
            labels = ["Waiting", "Processing", "Completed", "Failed"]
            values = [q_waiting, q_processing, q_completed, q_failed]
            colors = ["#f0a500", "#3b82d4", "#22c55e", "#ef4444"]
            fig = go.Figure(
                go.Pie(
                    labels=labels,
                    values=values,
                    marker_colors=colors,
                    hole=0.5,
                    textinfo="label+value",
                )
            )
            fig.update_layout(
                title="Queue Distribution",
                height=320,
                showlegend=True,
                margin=dict(t=40, b=20, l=20, r=20),
            )
            st.plotly_chart(fig, use_container_width=True)

    # ── Recent system events ──────────────────────────────────────────────────
    st.markdown("### Recent System Events")
    if not events:
        st.caption("No system events recorded yet.")
    else:
        df = pd.DataFrame(events)
        display_cols = ["timestamp", "severity", "event_type", "message"]
        available = [c for c in display_cols if c in df.columns]
        st.dataframe(df[available], use_container_width=True, hide_index=True)

    st.markdown("---")
    st.caption(
        "⚠️ SpecimenGuard is an educational and research prototype. "
        "It must not replace qualified laboratory personnel or make final clinical decisions."
    )
