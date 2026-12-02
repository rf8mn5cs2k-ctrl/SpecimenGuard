"""
SpecimenGuard – System Status Page

Displays queue state, idle/active status, and recent system events.
Implements the required idle state message from §10 of the specification.
"""

import streamlit as st
import pandas as pd
from core.queue.manager import get_queue_summary, IDLE_MESSAGE
from core.database.operations import get_recent_system_events


def render():
    st.title("⚙️ System Status")
    st.caption("Processing queue status and recent system events.")
    st.markdown("---")

    # ── Queue summary ─────────────────────────────────────────────────────────
    try:
        summary = get_queue_summary()
    except Exception as e:
        st.error(f"Could not load queue status: {e}")
        return

    # Status message – exact wording required by §10
    if summary.get("is_idle"):
        st.info(f"🟢 {IDLE_MESSAGE}")
    elif summary.get("processing", 0) > 0:
        st.success(f"⚙️ {summary.get('status_message', 'System Active')}")
    else:
        st.warning(f"⏳ {summary.get('status_message', 'System Active')}")

    st.markdown("---")
    st.subheader("Queue Breakdown")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("⏳ Waiting", summary.get("waiting", 0))
    col2.metric("⚙️ Processing", summary.get("processing", 0))
    col3.metric("✅ Completed", summary.get("completed", 0))
    col4.metric("❌ Failed", summary.get("failed", 0))

    st.markdown("---")
    st.subheader("Background Worker")
    st.info(
        "ℹ️ The AI Agent processes specimens on-demand via the **AI Agent** page. "
        "An independent background worker that runs continuously can be enabled "
        "in a production deployment. Use the **AI Agent → Process All Waiting** "
        "button to process the queue manually at any time."
    )

    st.markdown("---")
    st.subheader("Recent System Events")
    try:
        events = get_recent_system_events(limit=20)
    except Exception as e:
        st.error(f"Could not load system events: {e}")
        return

    if not events:
        st.caption("No system events recorded yet.")
    else:
        df = pd.DataFrame(events)
        severity_map = {"info": "🔵", "warning": "🟡", "error": "🔴"}

        def _fmt_severity(s):
            return f"{severity_map.get(s, '')} {s}"

        if "severity" in df.columns:
            df["severity"] = df["severity"].apply(_fmt_severity)

        display_cols = ["timestamp", "severity", "event_type", "message", "entity_type", "entity_id"]
        available = [c for c in display_cols if c in df.columns]
        st.dataframe(df[available], use_container_width=True, hide_index=True)

    st.markdown("---")
    st.caption(
        "⚠️ SpecimenGuard is an educational and research prototype. "
        "Not for clinical use."
    )
