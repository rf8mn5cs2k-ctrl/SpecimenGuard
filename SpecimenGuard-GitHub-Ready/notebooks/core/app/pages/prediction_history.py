"""
SpecimenGuard – Prediction History Page (§15 section 12)

Browse all analysis/prediction records across all specimens.
Displays model name, risk score, contributing factors, data sources,
missing data, and timestamp.
"""

import streamlit as st
import pandas as pd
import json
from core.database.operations import list_specimens
from core.analysis.analyzer import get_analysis_history


RISK_COLORS = {"low": "🟢", "medium": "🟡", "high": "🔴", "inconclusive": "⚪"}


def _risk_from_score(score):
    if score is None:
        return "inconclusive"
    if score <= 0.2:
        return "low"
    if score <= 0.6:
        return "medium"
    return "high"


def render():
    st.title("📈 Prediction History")
    st.caption(
        "All analysis results are stored and linked to their specimens. "
        "No results are overwritten. Rule-based model only — no fabricated statistics."
    )
    st.markdown("---")

    # ── Load all specimens ────────────────────────────────────────────────────
    try:
        specimens = list_specimens()
    except Exception as e:
        st.error(f"Could not load specimens: {e}")
        return

    if not specimens:
        st.info("No specimens registered yet.")
        return

    # ── Filter ────────────────────────────────────────────────────────────────
    with st.expander("🔎 Filter", expanded=True):
        fcol1, fcol2 = st.columns(2)
        with fcol1:
            filter_all = st.checkbox("Show all specimens", value=True)
        with fcol2:
            if not filter_all:
                options = {
                    f"{s['specimen_id']} — {s['patient_name']}": s["specimen_id"]
                    for s in specimens
                }
                selected_sid = st.selectbox("Select Specimen", list(options.keys()))
                filter_sids = [options[selected_sid]]
            else:
                filter_sids = [s["specimen_id"] for s in specimens]

    # ── Collect all prediction records ───────────────────────────────────────
    all_rows = []
    for sp in specimens:
        if sp["specimen_id"] not in filter_sids:
            continue
        try:
            history = get_analysis_history(sp["specimen_id"])
        except Exception:
            continue
        for entry in history:
            raw = entry.get("raw_output", {})
            if isinstance(raw, str):
                try:
                    raw = json.loads(raw)
                except Exception:
                    raw = {}
            issues = raw.get("issues", [])
            factors = raw.get("contributing_factors", [])
            missing = entry.get("missing_features", [])
            if isinstance(missing, str):
                try:
                    missing = json.loads(missing)
                except Exception:
                    missing = []
            sources = entry.get("data_sources_used", [])
            if isinstance(sources, str):
                try:
                    sources = json.loads(sources)
                except Exception:
                    sources = []
            risk = _risk_from_score(entry.get("risk_score"))
            all_rows.append({
                "Specimen ID": sp["specimen_id"],
                "Patient": sp["patient_name"],
                "Risk Level": f"{RISK_COLORS.get(risk, '⚪')} {risk.upper()}",
                "Risk Score": entry.get("risk_score"),
                "Model": entry.get("model_name", "—"),
                "Issues Count": len(issues),
                "Issues": "; ".join(issues) if issues else "None",
                "Contributing Factors": ", ".join(factors) if factors else "—",
                "Data Sources": ", ".join(sources) if sources else "—",
                "Missing Data": ", ".join(missing) if missing else "None",
                "Analysed At": str(entry.get("predicted_at", ""))[:19],
            })

    if not all_rows:
        st.info(
            "No analysis records found. "
            "Run the AI Agent on a specimen to generate predictions."
        )
        return

    st.markdown(f"**{len(all_rows)} prediction record(s)**")

    df = pd.DataFrame(all_rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # ── Detailed per-record expanders ─────────────────────────────────────────
    st.markdown("---")
    st.subheader("Detailed Records")
    for i, row in enumerate(all_rows):
        with st.expander(
            f"{row['Risk Level']} | `{row['Specimen ID']}` — {row['Analysed At']}",
            expanded=False,
        ):
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Specimen:** `{row['Specimen ID']}`")
                st.markdown(f"**Patient:** {row['Patient']}")
                st.markdown(f"**Risk Level:** {row['Risk Level']}")
                st.markdown(f"**Risk Score:** {row['Risk Score']}")
                st.markdown(f"**Model:** {row['Model']}")
            with col2:
                st.markdown(f"**Issues:** {row['Issues']}")
                st.markdown(f"**Contributing Factors:** {row['Contributing Factors']}")
                st.markdown(f"**Data Sources:** {row['Data Sources']}")
                st.markdown(f"**Missing Data:** {row['Missing Data']}")

    st.markdown("---")
    st.caption(
        "⚠️ Prediction history is for decision support only. "
        "Risk scores are from the rule-based model — not validated clinical metrics."
    )
