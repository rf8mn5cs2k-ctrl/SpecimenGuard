"""
SpecimenGuard – AI Agent Page (Phase 5)
"""
import streamlit as st
from core.database.operations import list_specimens
from core.agent.agent import process_specimen, process_queue


RISK_COLORS = {
    "low": "🟢",
    "medium": "🟡",
    "high": "🔴",
    "inconclusive": "⚪",
}


def render():
    st.title("🤖 AI Agent — Specimen Processing")
    st.caption(
        "Rule-Based AI Agent. No external LLM API required. "
        "Agent coordinates analysis and generates alerts for human review."
    )
    st.markdown("---")

    tab1, tab2 = st.tabs(["▶️ Process Single Specimen", "⚡ Process All Waiting"])

    # ─── Tab 1: Single specimen ──────────────────────────────────────────
    with tab1:
        specimens = list_specimens()
        if not specimens:
            st.info("No specimens registered yet.")
            return

        options = {
            f"{s['specimen_id']}  —  {s['patient_name']}  ({s['status']})": s
            for s in specimens
        }
        choice = st.selectbox("Select Specimen to Process", list(options.keys()))
        sp = options[choice]

        st.markdown(
            f"**Specimen ID:** `{sp['specimen_id']}` | "
            f"**Type:** {sp['specimen_type']} | "
            f"**Status:** `{sp['status']}`"
        )

        if st.button("🚀 Run Agent Processing", type="primary"):
            with st.spinner("Agent processing..."):
                result = process_specimen(sp["specimen_id"])
            _display_result(result)

    # ─── Tab 2: Process queue ─────────────────────────────────────────────
    with tab2:
        st.markdown(
            "Process **all specimens** currently in *waiting* state in the queue. "
            "Each is processed independently — one error will not stop others."
        )
        if st.button("⚡ Process All Waiting Specimens", type="primary"):
            with st.spinner("Processing queue..."):
                summary = process_queue()
            st.success(summary.get("message", "Done."))
            for res in summary.get("results", []):
                with st.expander(
                    f"{RISK_COLORS.get(res.get('risk_level','?'), '⚪')} "
                    f"Specimen: {res.get('specimen_id','?')} — "
                    f"Risk: {res.get('risk_level','?').upper()}"
                ):
                    _display_result(res)


def _display_result(result: dict):
    risk = result.get("risk_level", "inconclusive")
    icon = RISK_COLORS.get(risk, "⚪")

    if result.get("error"):
        st.error(f"❌ Agent error: {result['error']}")

    # Risk badge
    colors = {"low": "success", "medium": "warning", "high": "error", "inconclusive": "info"}
    fn = getattr(st, colors.get(risk, "info"))
    fn(f"{icon} **Risk Level: {risk.upper()}**")

    st.markdown(f"**Explanation:** {result.get('explanation', '—')}")
    st.markdown(f"**Recommended Action:** {result.get('recommended_action', '—')}")

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Steps Completed", len(result.get("steps_completed", [])))
    with col2:
        st.metric("Alerts Created", len(result.get("alerts_created", [])))
    with col3:
        needs_review = result.get("requires_human_review", True)
        st.metric("Needs Human Review", "Yes" if needs_review else "No")

    if result.get("alerts_created"):
        st.markdown("**🔔 Alerts generated:**")
        for aid in result["alerts_created"]:
            st.code(aid)

    with st.expander("🔍 Full Agent Result"):
        import json
        clean = {k: v for k, v in result.items() if k != "analysis"}
        st.json(clean)

    # Analysis details
    analysis = result.get("analysis")
    if analysis and not analysis.get("is_inconclusive"):
        with st.expander("📊 Analysis Details"):
            if analysis.get("issues"):
                st.markdown("**Issues detected:**")
                for issue in analysis["issues"]:
                    st.markdown(f"- {issue}")
            if analysis.get("missing_data"):
                st.markdown("**Missing data:**")
                for m in analysis["missing_data"]:
                    st.markdown(f"- `{m}`")
            st.markdown(
                f"**Data sources used:** "
                f"{', '.join(analysis.get('data_sources_used', []))}"
            )
