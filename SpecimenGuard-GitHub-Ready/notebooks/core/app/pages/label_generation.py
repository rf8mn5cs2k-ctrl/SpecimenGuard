"""
SpecimenGuard – Label Generation Page (Phase 2)
"""
import io
import streamlit as st
from core.database.operations import list_specimens
from core.labels.generator import label_to_bytes, qr_to_bytes, label_to_pdf


def render():
    st.title("🏷️ Specimen Label Generation")
    st.caption("Generate QR-coded printable labels. QR encodes ONLY the Specimen ID.")
    st.markdown("---")

    specimens = list_specimens()
    if not specimens:
        st.info("No specimens registered yet. Register a specimen first.")
        return

    options = {
        f"{s['specimen_id']}  —  {s['patient_name']}  ({s['specimen_type']})": s
        for s in specimens
    }
    choice = st.selectbox("Select Specimen", list(options.keys()))
    sp = options[choice]

    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("Label Preview")
        try:
            png_bytes = label_to_bytes(
                specimen_id=sp["specimen_id"],
                patient_name=sp["patient_name"],
                patient_mrn=sp["patient_mrn"],
                specimen_type=sp["specimen_type"],
                collection_date=sp["collection_date"],
                collection_time=sp["collection_time"],
                collector="—",
            )
            st.image(png_bytes, caption="Printable Label (85×54 mm)", width=420)
        except Exception as e:
            st.error(f"Label generation error: {e}")
            return

    with col2:
        st.subheader("QR Code")
        qr_bytes = qr_to_bytes(sp["specimen_id"])
        st.image(qr_bytes, caption=f"QR → {sp['specimen_id']}", width=160)
        st.caption("⚠️ QR contains **only** the Specimen ID — no patient PII.")

    st.markdown("---")
    st.subheader("Download")
    dcol1, dcol2 = st.columns(2)
    with dcol1:
        st.download_button(
            label="⬇️ Download Label (PNG)",
            data=png_bytes,
            file_name=f"label_{sp['specimen_id']}.png",
            mime="image/png",
        )
    with dcol2:
        try:
            pdf_bytes = label_to_pdf(
                specimen_id=sp["specimen_id"],
                patient_name=sp["patient_name"],
                patient_mrn=sp["patient_mrn"],
                specimen_type=sp["specimen_type"],
                collection_date=sp["collection_date"],
                collection_time=sp["collection_time"],
            )
            st.download_button(
                label="⬇️ Download Label (PDF)",
                data=pdf_bytes,
                file_name=f"label_{sp['specimen_id']}.pdf",
                mime="application/pdf",
            )
        except Exception as e:
            st.warning(f"PDF not available: {e}")

    st.markdown("---")
    st.subheader("📷 Camera Simulation — Upload Label Image")
    st.caption("Upload a photo of a specimen label to simulate barcode scanning.")
    uploaded = st.file_uploader("Upload label image", type=["png", "jpg", "jpeg"])
    if uploaded:
        img_bytes = uploaded.read()
        st.image(img_bytes, caption="Uploaded Image", width=320)

        from core.labels.generator import decode_qr_from_image
        decoded = decode_qr_from_image(img_bytes)

        if decoded:
            st.success(f"✅ QR/Barcode decoded: **{decoded}**")
            # Try to match with known specimens
            match = next((s for s in specimens if s["specimen_id"] == decoded), None)
            if match:
                st.success(f"✅ Matched specimen: **{match['specimen_id']}** — {match['patient_name']}")
                _save_camera_analysis(
                    specimen_id_str=decoded,
                    barcode_decoded=decoded,
                    match_status="match",
                    quality_status="ok",
                )
            else:
                st.warning(
                    f"⚠️ Decoded ID **{decoded}** does not match any registered specimen."
                )
        else:
            st.warning(
                "⚠️ Could not decode QR/Barcode from this image. "
                "**Label Recognition Inconclusive – Manual Verification Required.**"
            )
            if specimens:
                # Let user manually associate
                assoc = st.selectbox(
                    "Manually associate with specimen (if known):",
                    ["— Select —"] + [s["specimen_id"] for s in specimens],
                    key="manual_assoc",
                )
                if assoc != "— Select —":
                    _save_camera_analysis(
                        specimen_id_str=assoc,
                        barcode_decoded=None,
                        match_status="inconclusive",
                        quality_status="unreadable",
                    )
                    st.info(f"Recorded inconclusive scan for {assoc}.")


def _save_camera_analysis(
    specimen_id_str: str,
    barcode_decoded,
    match_status: str,
    quality_status: str,
):
    """Persist camera analysis result to DB."""
    try:
        from core.database.models import CameraAnalysis, Specimen, get_session
        session = get_session()
        try:
            sp = session.query(Specimen).filter_by(specimen_id=specimen_id_str).first()
            if sp:
                cam = CameraAnalysis(
                    specimen_id=sp.id,
                    barcode_decoded=barcode_decoded,
                    quality_status=quality_status,
                    recognition_status="decoded" if barcode_decoded else "failed",
                    match_status=match_status,
                    data_source="camera",
                )
                session.add(cam)
                session.commit()
        finally:
            session.close()
    except Exception:
        pass
