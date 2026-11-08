"""Pembuat sertifikat PDF (A4 landscape) memakai reportlab."""
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]

INDIGO = colors.HexColor("#4f46e5")
SLATE = colors.HexColor("#0f172a")
GREY = colors.HexColor("#64748b")
GOLD = colors.HexColor("#b8923a")

LOGO_PATH = Path(settings.BASE_DIR) / "core" / "static" / "core" / "img" / "logo-udinus.png"


def tanggal_indonesia(dt):
    """Format tanggal ala Indonesia (zona Asia/Jakarta), contoh: 6 November 2026."""
    dt = dt.astimezone(ZoneInfo("Asia/Jakarta"))
    return f"{dt.day} {BULAN[dt.month - 1]} {dt.year}"


def _fit_font(text, font, size, max_width, min_size=14):
    """Kecilkan ukuran font sampai teks muat di lebar yang tersedia."""
    while size > min_size and stringWidth(text, font, size) > max_width:
        size -= 1
    return size


def build_certificate_pdf(*, student_name, course_name, teacher_name,
                          number, issued_at, verify_url):
    buf = BytesIO()
    width, height = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setTitle(f"Sertifikat {number}")
    c.setAuthor("SkillUp")

    # --- Bingkai ---
    c.setStrokeColor(INDIGO)
    c.setLineWidth(6)
    c.rect(18, 18, width - 36, height - 36)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.5)
    c.rect(30, 30, width - 60, height - 60)

    cx = width / 2

    # --- Logo ---
    y = height - 60
    if LOGO_PATH.exists():
        logo = ImageReader(str(LOGO_PATH))
        lw, lh = logo.getSize()
        target_h = 62
        target_w = target_h * lw / lh
        c.drawImage(logo, cx - target_w / 2, y - target_h, target_w, target_h,
                    mask="auto", preserveAspectRatio=True)
        y -= target_h + 10
    else:
        y -= 20

    # --- Judul ---
    c.setFillColor(INDIGO)
    c.setFont("Helvetica-Bold", 34)
    c.drawCentredString(cx, y - 28, "SERTIFIKAT PENYELESAIAN")
    y -= 52
    c.setFillColor(GREY)
    c.setFont("Helvetica", 12)
    c.drawCentredString(cx, y - 8, "SkillUp Course Platform  -  diberikan kepada")
    y -= 52

    # --- Nama siswa ---
    max_w = width - 160
    name_size = _fit_font(student_name, "Helvetica-Bold", 38, max_w)
    c.setFillColor(SLATE)
    c.setFont("Helvetica-Bold", name_size)
    c.drawCentredString(cx, y, student_name)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    line_w = min(max(stringWidth(student_name, "Helvetica-Bold", name_size) + 40, 260), max_w)
    c.line(cx - line_w / 2, y - 10, cx + line_w / 2, y - 10)
    y -= 40

    # --- Keterangan kursus ---
    c.setFillColor(GREY)
    c.setFont("Helvetica", 13)
    c.drawCentredString(cx, y, "telah berhasil menyelesaikan seluruh materi kursus")
    y -= 36
    course_size = _fit_font(course_name, "Helvetica-Bold", 26, max_w)
    c.setFillColor(INDIGO)
    c.setFont("Helvetica-Bold", course_size)
    c.drawCentredString(cx, y, course_name)

    # --- Footer: tanda tangan, tanggal, QR ---
    foot_y = 78
    c.setFillColor(SLATE)
    c.setFont("Helvetica", 11)
    c.drawCentredString(cx, foot_y + 34, f"Diterbitkan pada {tanggal_indonesia(issued_at)}")

    # Pengajar (kiri)
    left_x = 150
    c.setStrokeColor(SLATE)
    c.setLineWidth(0.8)
    c.line(left_x - 80, foot_y + 12, left_x + 80, foot_y + 12)
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(left_x, foot_y - 2, teacher_name)
    c.setFont("Helvetica", 9)
    c.setFillColor(GREY)
    c.drawCentredString(left_x, foot_y - 15, "Pengajar")

    # QR verifikasi (kanan)
    qr_size = 64
    qr_x = width - 150 - qr_size / 2
    widget = qr.QrCodeWidget(verify_url)
    x1, y1, x2, y2 = widget.getBounds()
    d = Drawing(qr_size, qr_size,
                transform=[qr_size / (x2 - x1), 0, 0, qr_size / (y2 - y1), 0, 0])
    d.add(widget)
    renderPDF.draw(d, c, qr_x, foot_y - 12)

    # Nomor & URL verifikasi (tengah bawah)
    c.setFillColor(GREY)
    c.setFont("Helvetica", 9)
    c.drawCentredString(cx, foot_y - 2, f"No. {number}")
    c.setFont("Helvetica", 8)
    c.drawCentredString(cx, foot_y - 14, f"Verifikasi: {verify_url}")

    c.showPage()
    c.save()
    return buf.getvalue()
