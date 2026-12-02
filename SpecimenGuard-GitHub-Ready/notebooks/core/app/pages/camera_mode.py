"""
SpecimenGuard – Camera Mode Page (Phase 2 §3)

Simulates camera functionality via image upload.
No physical camera is available. Architecture is ready for future real camera integration.
Implements: image upload, QR/Barcode decode, OCR (placeholder), label quality checks,
match against registered specimens, manual verification for inconclusive scans.
"""

import streamlit as st
import io
from core.database.operations import list_specimens
from core.labels.generator import decode_qr_from_image, qr_to_bytes
from core.registration.specimen import validate_specimen_id_format


def render():
    st.title("📷 Camera Mode — Label Scanning")
    st.info(
        "📷 **Simulated Camera Mode** — No physical camera is connected. "
        "Upload an image of a specimen label to simulate barcode scanning and OCR. "
        "The architecture is designed to accept a real camera feed in the future."
    )
    st.markdown("---")

    # ── Load all specimens for matching ───────────────────────────────────────
    try:
        specimens = list_specimens()
    except Exception as e:
        st.error(f"Could not load specimens: {e}")
        return

    specimen_map = {s["specimen_id"]: s for s in specimens}

    # ── Tabs: Upload vs Manual Entry ──────────────────────────────────────────
    tab1, tab2 = st.tabs(["📤 Upload Label Image", "✏️ Manual Specimen ID Entry"])

    with tab1:
        _upload_tab(specimens, specimen_map)

    with tab2:
        _manual_tab(specimens, specimen_map)

    st.markdown("---")
    st.caption(
        "⚠️ Camera Mode uses simulated image processing. "
        "OCR and barcode recognition results must be verified by laboratory staff. "
        "Never associate an uncertain label with a specimen automatically."
    )


# ─── Upload tab ───────────────────────────────────────────────────────────────

def _upload_tab(specimens: list, specimen_map: dict):
    st.subheader("Upload a Specimen Label Image")

    if not specimens:
        st.warning("No specimens registered yet. Register a specimen first.")
        return

    uploaded = st.file_uploader(
        "Upload label image (PNG / JPG / JPEG)",
        type=["png", "jpg", "jpeg"],
        key="camera_upload",
    )
    if not uploaded:
        st.caption("Waiting for image upload...")
        return

    img_bytes = uploaded.read()

    # Preview
    col_img, col_result = st.columns([1, 1])
    with col_img:
        st.subheader("Uploaded Image")
        st.image(img_bytes, caption=f"File: {uploaded.name}", width="stretch")

    with col_result:
        st.subheader("Scan Result")

        # ── QR / Barcode decode ───────────────────────────────────────────────
        decoded_id = decode_qr_from_image(img_bytes)

        if decoded_id:
            st.success(f"✅ QR/Barcode decoded: **`{decoded_id}`**")

            # Validate format
            if not validate_specimen_id_format(decoded_id):
                st.warning(
                    f"⚠️ Decoded value **`{decoded_id}`** does not match "
                    "the expected Specimen ID format (SG-YYYYMMDD-XXXXXX). "
                    "Manual verification required."
                )
                _save_camera_analysis(decoded_id, decoded_id, "mismatch", "ok")
                return

            # Match against database
            match = specimen_map.get(decoded_id)
            if match:
                st.success(f"✅ Specimen matched: **`{match['specimen_id']}`**")
                st.markdown(f"**Patient MRN:** {match['patient_mrn']}")
                st.markdown(f"**Type:** {match['specimen_type']}")
                st.markdown(f"**Status:** {match['status']}")
                _save_camera_analysis(decoded_id, decoded_id, "match", "ok")
            else:
                st.error(
                    f"❌ ID **`{decoded_id}`** does not match any registered specimen. "
                    "Manual verification required."
                )
                _save_camera_analysis(decoded_id, decoded_id, "mismatch", "ok")

        else:
            # Could not decode
            st.warning(
                "⚠️ Could not decode QR/Barcode from this image.  \n"
                "**Label Recognition Inconclusive – Manual Verification Required.**"
            )

            # Image quality hints
            _assess_image_quality(img_bytes)

            # Manual association
            st.markdown("---")
            st.markdown("**Manual Association** (if specimen identity is known):")
            assoc = st.selectbox(
                "Associate with specimen:",
                options=["— Select specimen —"] + [s["specimen_id"] for s in specimens],
                key="cam_manual_assoc",
            )
            if assoc != "— Select specimen —":
                if st.button("📌 Record Inconclusive Scan", key="cam_record_inc"):
                    _save_camera_analysis(
                        assoc,
                        barcode_decoded=None,
                        match_status="inconclusive",
                        quality_status="unreadable",
                    )
                    st.info(
                        f"Inconclusive scan recorded for **`{assoc}`**. "
                        "Manual review required."
                    )


# ─── Manual tab ───────────────────────────────────────────────────────────────

def _manual_tab(specimens: list, specimen_map: dict):
    st.subheader("Manual Specimen ID Verification")
    st.caption(
        "If a physical label scan is not possible, enter the Specimen ID manually "
        "to retrieve and verify the specimen record."
    )

    if not specimens:
        st.warning("No specimens registered yet.")
        return

    manual_id = st.text_input(
        "Enter Specimen ID",
        placeholder="e.g. SG-20261201-ABCDEF",
        max_chars=32,
        key="manual_id_input",
    )

    if st.button("🔍 Look Up Specimen", key="manual_lookup_btn"):
        if not manual_id.strip():
            st.warning("Please enter a Specimen ID.")
            return

        sid = manual_id.strip().upper()
        if not validate_specimen_id_format(sid):
            st.error(
                f"**`{sid}`** is not a valid Specimen ID format. "
                "Expected: SG-YYYYMMDD-XXXXXX"
            )
            return

        match = specimen_map.get(sid)
        if match:
            st.success(f"✅ Specimen found: **`{match['specimen_id']}`**")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Patient MRN:** {match['patient_mrn']}")
                st.markdown(f"**Patient Name:** {match['patient_name']}")
                st.markdown(f"**Type:** {match['specimen_type']}")
            with col2:
                st.markdown(f"**Status:** {match['status']}")
                st.markdown(f"**Collection Date:** {match['collection_date']}")
                st.markdown(f"**Collection Time:** {match['collection_time']}")
            _save_camera_analysis(sid, sid, "match", "ok")
        else:
            st.error(
                f"❌ No specimen found with ID **`{sid}`**.  \n"
                "Verify the ID is correct. Manual review required."
            )


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _assess_image_quality(img_bytes: bytes):
    """Provide basic image quality hints."""
    try:
        from PIL import Image
        import io as _io
        pil_img = Image.open(_io.BytesIO(img_bytes)).convert("RGB")
        w, h = pil_img.size
        hints = []
        if w < 200 or h < 200:
            hints.append("Image resolution is very low — try a higher-quality image.")
        import numpy as np
        arr = np.array(pil_img.convert("L"))
        mean_brightness = float(arr.mean())
        if mean_brightness < 50:
            hints.append("Image appears very dark — improve lighting.")
        elif mean_brightness > 230:
            hints.append("Image appears overexposed — reduce glare.")
        if hints:
            for h_txt in hints:
                st.caption(f"💡 {h_txt}")
        else:
            st.caption("💡 Image quality appears acceptable — barcode may be absent or damaged.")
    except Exception:
        st.caption("💡 Could not assess image quality. Ensure the image is a valid PNG or JPG.")


def _save_camera_analysis(
    specimen_id_str: str,
    barcode_decoded,
    match_status: str,
    quality_status: str,
):
    """Persist camera analysis result to DB silently."""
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
