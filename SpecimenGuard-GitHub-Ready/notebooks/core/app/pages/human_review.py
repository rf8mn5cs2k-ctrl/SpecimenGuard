"""
SpecimenGuard – Human Review Page (Phase 6 §12)

Qualified laboratory staff review flagged specimens.
Every alert is reviewed independently.
Final decisions are always made by qualified personnel — never by the AI.
"""

import streamlit as st
import pandas as pd
from core.alerts.manager import (
    list_alerts,
    get_alert_detail,
    start_review,
    submit_review,
    get_alert_stats,
    VALID_OUTCOMES,
)

RISK_ICON = {"low": "🟢", "medium": "🟡", "high": "🔴", "inconclusive": "⚪"}
STATUS_ICON = {
    "pending_review": "🕐",
    "under_review": "🔍",
    "reviewed": "✅",
    "escalated": "🚨",
    "resolved": "✅",
}
OUTCOME_LABELS = {
    "confirmed_issue": "Confirmed Issue",
    "not_confirmed": "Not Confirmed",
    "requires_further_testing": "Requires Further Testing",
    "escalated": "Escalated for Additional Review",
}


def render():
    st.title("🩺 Human Review")
    st.caption(
        "A qualified laboratory staff member must review every flagged specimen. "
        "The AI system only supports — it never makes final clinical decisions."
    )
    st.markdown("---")

    # ── Summary stats ─────────────────────────────────────────────────────────
    try:
        stats = get_alert_stats()
    except Exception as e:
        st.error(f"Could not load alert stats: {e}")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("🕐 Pending Review", stats.get("pending_review", 0))
    c2.metric("🔍 Under Review", stats.get("under_review", 0))
    c3.metric("🔴 High Risk", stats.get("high_risk", 0))
    c4.metric("✅ Resolved", stats.get("resolved", 0))

    st.markdown("---")

    # ── Filter: show only pending + under_review by default ───────────────────
    with st.expander("🔎 Filter", expanded=True):
        fcol1, fcol2, fcol3 = st.columns(3)
        with fcol1:
            f_status = st.selectbox(
                "Review Status",
                ["pending_review", "under_review", "All", "escalated", "resolved"],
                index=0,
            )
        with fcol2:
            f_risk = st.selectbox(
                "Risk Level",
                ["All", "high", "medium", "low"],
                index=0,
            )
        with fcol3:
            f_specimen = st.text_input("Specimen ID (optional)", "")

    try:
        alerts = list_alerts(
            risk_level=None if f_risk == "All" else f_risk,
            review_status=None if f_status == "All" else f_status,
            specimen_id_str=f_specimen.strip() or None,
            limit=100,
        )
    except Exception as e:
        st.error(f"Could not load alerts: {e}")
        return

    if not alerts:
        st.info("No alerts match the current filters. All reviewed!")
        return

    st.markdown(f"**{len(alerts)} alert(s) require attention**")

    # ── Render each alert ─────────────────────────────────────────────────────
    for alert in alerts:
        risk_icon = RISK_ICON.get(alert["risk_level"], "⚪")
        status_icon = STATUS_ICON.get(alert["review_status"], "")
        header = (
            f"{risk_icon} `{alert['alert_id']}` | "
            f"Specimen: `{alert['specimen_id']}` | "
            f"{alert['issue_type']} | "
            f"{status_icon} {alert['review_status']}"
        )
        with st.expander(header, expanded=(alert["review_status"] == "pending_review")):
            _render_review_panel(alert)

    st.markdown("---")
    st.caption(
        "⚕️ This system does not make final clinical decisions. "
        "A qualified laboratory professional must confirm all alerts."
    )


def _render_review_panel(alert: dict):
    aid = alert["alert_id"]
    status = alert["review_status"]

    # ── Alert information ─────────────────────────────────────────────────────
    info_col, action_col = st.columns([3, 2])
    with info_col:
        st.markdown(f"**Explanation:** {alert['explanation']}")
        st.markdown(f"**Recommended Action:** {alert.get('recommended_action', '—')}")
        if alert.get("contributing_factors"):
            st.markdown(
                "**Contributing Factors:** "
                + ", ".join(str(f) for f in alert["contributing_factors"])
            )
        st.caption(
            f"Created: {alert.get('created_at', '—')} | "
            f"Source: {alert.get('detection_source', '—')} | "
            f"Patient ref: {alert.get('patient_reference', 'N/A')} | "
            f"Type: {alert.get('specimen_type', '—')}"
        )
    with action_col:
        risk = alert["risk_level"]
        st.markdown(f"**Risk:** {RISK_ICON.get(risk, '⚪')} `{risk.upper()}`")
        st.markdown(f"**Status:** `{status}`")
        if alert.get("confidence") is not None:
            st.markdown(f"**Confidence:** {alert['confidence']:.0%}")

    st.markdown("---")

    # ── Review actions ────────────────────────────────────────────────────────
    if status == "pending_review":
        reviewer = st.text_input(
            "Your name *",
            key=f"rev_name_start_{aid}",
            placeholder="Enter your name to start review",
        )
        if st.button("🔍 Start Review", key=f"btn_start_{aid}", type="primary"):
            if not reviewer.strip():
                st.warning("Please enter your name before starting the review.")
            else:
                try:
                    result = start_review(aid, reviewer.strip())
                    st.success(result["message"])
                    st.rerun()
                except Exception as e:
                    st.error(f"Error: {e}")

    elif status in ("under_review", "escalated"):
        reviewer = st.text_input(
            "Reviewer name *",
            key=f"rev_name_submit_{aid}",
            placeholder="Your name",
        )
        outcome = st.selectbox(
            "Review Outcome *",
            options=list(VALID_OUTCOMES),
            format_func=lambda x: OUTCOME_LABELS.get(x, x),
            key=f"outcome_{aid}",
        )
        notes = st.text_area(
            "Review Notes",
            key=f"notes_{aid}",
            placeholder="Describe your findings...",
            height=80,
        )
        escalated_to = ""
        if outcome == "escalated":
            escalated_to = st.text_input(
                "Escalate to (name / department)",
                key=f"esc_to_{aid}",
            )

        if st.button("✅ Submit Review", key=f"btn_submit_{aid}", type="primary"):
            if not reviewer.strip():
                st.warning("Please enter your name.")
            else:
                try:
                    result = submit_review(
                        alert_id_str=aid,
                        reviewer_name=reviewer.strip(),
                        outcome=outcome,
                        notes=notes,
                        escalated_to=escalated_to or None,
                    )
                    st.success(
                        f"Review submitted. Alert status updated to: **{result['new_status']}**"
                    )
                    st.rerun()
                except Exception as e:
                    st.error(f"Error submitting review: {e}")

    elif status in ("reviewed", "resolved"):
        try:
            full = get_alert_detail(aid)
            if full and full.get("reviews"):
                last = full["reviews"][-1]
                st.success(
                    f"✅ Reviewed by **{last.get('reviewer_name', '—')}** | "
                    f"Outcome: **{OUTCOME_LABELS.get(last['outcome'], last['outcome'])}** | "
                    f"{last.get('review_timestamp', '—')}"
                )
                if last.get("notes"):
                    st.markdown(f"**Notes:** {last['notes']}")
                if last.get("escalated_to"):
                    st.markdown(f"**Escalated to:** {last['escalated_to']}")
        except Exception:
            pass
