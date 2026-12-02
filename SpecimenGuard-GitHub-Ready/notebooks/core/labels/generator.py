"""
SpecimenGuard – Label & QR/Barcode Generator (Phase 2)

Generates:
  - QR code image (contains only the unique Specimen ID)
  - A printable label as a PNG image (no full patient PII in QR)
  - In-memory PDF label via ReportLab

Privacy rule: QR/Barcode encodes ONLY the specimen_id string.
"""

from __future__ import annotations

import io
import os
from datetime import datetime
from typing import Optional

import qrcode
from PIL import Image, ImageDraw, ImageFont

# ReportLab for PDF export
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas
    _REPORTLAB_OK = True
except ImportError:
    _REPORTLAB_OK = False

# pyzbar for decoding (used in camera simulation)
try:
    from pyzbar import pyzbar as _pyzbar
    _PYZBAR_OK = True
except ImportError:
    _PYZBAR_OK = False

# ---------------------------------------------------------------------------
# QR Code
# ---------------------------------------------------------------------------

def generate_qr_image(specimen_id: str) -> Image.Image:
    """
    Generate a QR code image containing ONLY the specimen_id.
    Returns a PIL Image.
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(specimen_id)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    return img


def qr_to_bytes(specimen_id: str) -> bytes:
    """Return QR image as PNG bytes (for Streamlit st.image or download)."""
    img = generate_qr_image(specimen_id)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Label image (PNG)
# ---------------------------------------------------------------------------

def _get_font(size: int) -> ImageFont.ImageFont:
    """Return a PIL font; falls back to default if system fonts unavailable."""
    try:
        # Try Windows system font
        return ImageFont.truetype("C:/Windows/Fonts/arial.ttf", size)
    except Exception:
        return ImageFont.load_default()


def generate_label_image(
    specimen_id: str,
    patient_name: str,
    patient_mrn: str,
    specimen_type: str,
    collection_date: str,
    collection_time: str,
    collector: str = "—",
) -> Image.Image:
    """
    Generate a printable label PNG (85 x 54 mm at 150 DPI ≈ 500 x 318 px).
    QR code encodes ONLY the specimen_id.
    """
    DPI = 150
    W = int(85 * DPI / 25.4)   # ~502 px
    H = int(54 * DPI / 25.4)   # ~319 px

    img = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(img)

    # Border
    draw.rectangle([2, 2, W - 3, H - 3], outline="black", width=2)

    # Fonts
    f_title = _get_font(13)
    f_body  = _get_font(11)
    f_small = _get_font(9)

    # Header band
    draw.rectangle([2, 2, W - 3, 30], fill="#1e3a5f")
    draw.text((8, 8), "SpecimenGuard", font=f_title, fill="white")
    draw.text((W - 100, 10), "SPECIMEN LABEL", font=f_small, fill="white")

    # QR code (right side)
    qr_img = generate_qr_image(specimen_id).resize((90, 90))
    img.paste(qr_img, (W - 100, H - 102))

    # Text fields (left side)
    y = 38
    line_h = 18
    fields = [
        ("Specimen ID:", specimen_id),
        ("Patient:",     patient_name),
        ("MRN:",         patient_mrn),
        ("Type:",        specimen_type),
        ("Collected:",   f"{collection_date}  {collection_time}"),
        ("Collector:",   collector),
    ]
    for label_txt, value_txt in fields:
        draw.text((8, y), label_txt, font=f_small, fill="#444444")
        draw.text((80, y), value_txt, font=f_body, fill="black")
        y += line_h

    # Footer disclaimer
    draw.text((8, H - 18), "Educational Prototype — Not for clinical use", font=f_small, fill="#888888")

    return img


def label_to_bytes(
    specimen_id: str,
    patient_name: str,
    patient_mrn: str,
    specimen_type: str,
    collection_date: str,
    collection_time: str,
    collector: str = "—",
) -> bytes:
    """Return label PNG as bytes."""
    img = generate_label_image(
        specimen_id, patient_name, patient_mrn,
        specimen_type, collection_date, collection_time, collector,
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# PDF label
# ---------------------------------------------------------------------------

def label_to_pdf(
    specimen_id: str,
    patient_name: str,
    patient_mrn: str,
    specimen_type: str,
    collection_date: str,
    collection_time: str,
    collector: str = "—",
) -> bytes:
    """Generate a simple PDF label; returns bytes. Requires ReportLab."""
    if not _REPORTLAB_OK:
        raise ImportError("reportlab is required for PDF export.")

    buf = io.BytesIO()
    W, H = 85 * mm, 54 * mm
    c = rl_canvas.Canvas(buf, pagesize=(W, H))

    # Header
    c.setFillColorRGB(0.12, 0.23, 0.37)
    c.rect(0, H - 15 * mm, W, 15 * mm, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(3 * mm, H - 10 * mm, "SpecimenGuard — SPECIMEN LABEL")

    # QR code embedded as PNG bytes
    qr_bytes = qr_to_bytes(specimen_id)
    qr_pil = Image.open(io.BytesIO(qr_bytes))
    qr_buf = io.BytesIO()
    qr_pil.save(qr_buf, format="PNG")
    qr_buf.seek(0)

    from reportlab.lib.utils import ImageReader
    c.drawImage(ImageReader(qr_buf), W - 30 * mm, 2 * mm, 27 * mm, 27 * mm)

    # Fields
    c.setFillColorRGB(0, 0, 0)
    c.setFont("Helvetica", 8)
    y = H - 20 * mm
    line = 5 * mm
    rows = [
        f"Specimen ID : {specimen_id}",
        f"Patient     : {patient_name}  (MRN: {patient_mrn})",
        f"Type        : {specimen_type}",
        f"Collected   : {collection_date}  {collection_time}",
        f"Collector   : {collector}",
    ]
    for row in rows:
        c.drawString(3 * mm, y, row)
        y -= line

    c.setFont("Helvetica-Oblique", 6)
    c.setFillColorRGB(0.5, 0.5, 0.5)
    c.drawString(3 * mm, 3 * mm, "Educational Prototype — Not for clinical use")

    c.showPage()
    c.save()
    buf.seek(0)
    return buf.read()


# ---------------------------------------------------------------------------
# QR decode (camera simulation helper)
# ---------------------------------------------------------------------------

def decode_qr_from_image(image_bytes: bytes) -> Optional[str]:
    """
    Attempt to decode a QR/barcode from uploaded image bytes.
    Returns the decoded string or None if not found.
    Requires pyzbar.
    """
    if not _PYZBAR_OK:
        return None
    try:
        pil_img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        results = _pyzbar.decode(pil_img)
        if results:
            return results[0].data.decode("utf-8")
    except Exception:
        pass
    return None
