"""
SpecimenGuard – Alert Center Page (Phase 6)
"""
import streamlit as st
import pandas as pd
from core.alerts.manager import (
    list_alerts, get_alert_detail, get_alert_stats,
    start_review, submit_review, VALID_OUTCOMES,
)

RISK_ICON = {"low": "🟢", "medium": "🟡", "high": "🔴", "inconclusive": "⚪"}
STATUS_ICON = {
    "pending_review": "🕐",
    "under_review": "🔍",
    "reviewed": "✅",
    "escalated": "🚨",
    "resolved": "✅",
}


def render():
    st.title("🔔 Alert Center")
    st.caption(
        "Every alert is independent. Reviewing one alert does not affect others. "
        "Final decisions are always made by qualified laboratory staff."
    )
    st.markdown("---")

    # ── Stats ────────────────────────────────────────────────────────────
    stats = get_alert_stats()
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Alerts", stats["total"])
    c2.metric("🕐 Pending", stats["pending_review"])
    c3.metric("🔍 Under Review", stats["under_review"])
    c4.metric("🔴 High Risk", stats["high_risk"])
    c5.metric("✅ Resolved", stats["resolved"])

    st.markdown("---")

    # ── Filters ──────────────────────────────────────────────────────────
    with st.expander("🔎 Filter Alerts", expanded=True):
        fcol1, fcol2, fcol3 = st.columns(3)
        with fcol1:
            f_risk = st.selectbox(
                "Risk Level",
                ["All", "high", "medium", "low", "inconclusive"],
            )
        with fcol2:
            f_status = st.selectbox(
                "Review Status",
                ["All", "pending_review", "under_review", "reviewed", "escalated", "resolved"],
            )
        with fcol3:
            f_specimen = st.text_input("Specimen ID (optional)", "")

    alerts = list_alerts(
        risk_level=None if f_risk == "All" else f_risk,
        review_status=None if f_status == "All" else f_status,
        specimen_id_str=f_specimen.strip() or None,
        limit=200,
    )

    if not alerts:
        st.info("No alerts match the current filters.")
        return

    st.markdown(f"**{len(alerts)} alert(s) found**")

    # ── Alert table ───────────────────────────────────────────────────────
    for alert in alerts:
        risk_icon = RISK_ICON.get(alert["risk_level"], "⚪")
        status_icon = STATUS_ICON.get(alert["review_status"], "")
        header = (
            f"{risk_icon} `{alert['alert_id']}` | "
            f"Specimen: `{alert['specimen_id']}` | "
            f"{alert['issue_type']} | "
            f"{status_icon} {alert['review_status']}"
        )
        with st.expander(header):
            _render_alert_card(alert)

    st.markdown("---")
    st.caption(
        "⚕️ This system does not make final clinical decisions. "
        "A qualified laboratory professional must review and confirm all alerts."
    )


def _render_alert_card(alert: dict):
    col1, col2 = st.columns([3, 1])
    with col1:
        st.markdown(f"**Explanation:** {alert['explanation']}")
        st.markdown(f"**Recommended Action:** {alert.get('recommended_action', '—')}")
        if alert.get("contributing_factors"):
            st.markdown(
                "**Contributing Factors:** " +
                ", ".join(alert["contributing_factors"])
            )
        st.caption(
            f"Created: {alert['created_at']} | "
            f"Source: {alert['detection_source']} | "
            f"Patient ref: {alert.get('patient_reference','N/A')}"
        )
    with col2:
        risk = alert["risk_level"]
        icon = RISK_ICON.get(risk, "⚪")
        st.markdown(f"**Risk:** {icon} `{risk.upper()}`")
        st.markdown(f"**Status:** `{alert['review_status']}`")

    # Review actions
    st.markdown("---")
    status = alert["review_status"]
    aid = alert["alert_id"]

    if status == "pending_review":
        reviewer = st.text_input(
            "Your name", key=f"reviewer_start_{aid}",
            placeholder="Enter your name to start review"
        )
        if st.button(f"🔍 Start Review", key=f"start_{aid}"):
            if not reviewer.strip():
                st.warning("Please enter your name.")
            else:
                try:
                    r = start_review(aid, reviewer.strip())
                    st.success(r["message"])
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

    elif status in ("under_review", "escalated"):
        full = get_alert_detail(aid)
        reviewer2 = st.text_input(
            "Reviewer name", key=f"reviewer_submit_{aid}",
            placeholder="Your name"
        )
        outcome = st.selectbox(
            "Outcome", list(VALID_OUTCOMES), key=f"outcome_{aid}"
        )
        notes = st.text_area("Review notes", key=f"notes_{aid}")
        escalated_to = ""
        if outcome == "escalated":
            escalated_to = st.text_input(
                "Escalate to (name/dept)", key=f"esc_{aid}"
            )
        if st.button("✅ Submit Review", key=f"submit_{aid}", type="primary"):
            if not reviewer2.strip():
                st.warning("Please enter your name.")
            else:
                try:
                    r = submit_review(
                        alert_id_str=aid,
                        reviewer_name=reviewer2.strip(),
                        outcome=outcome,
                        notes=notes,
                        escalated_to=escalated_to or None,
                    )
                    st.success(
                        f"Review submitted. Alert status: {r['new_status']}"
                    )
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

    elif status in ("reviewed", "resolved"):
        full = get_alert_detail(aid)
        if full and full.get("reviews"):
            last = full["reviews"][-1]
            st.success(
                f"✅ Reviewed by **{last['reviewer_name']}** on "
                f"{last['review_timestamp']} | "
                f"Outcome: **{last['outcome']}**"
            )
            if last.get("notes"):
                st.markdown(f"Notes: {last['notes']}")
