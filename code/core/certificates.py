"""Pembuat sertifikat PDF (A4 landscape) memakai reportlab.

Font (OFL) ada di core/static/core/fonts; jika hilang dipakai font bawaan PDF sebagai cadangan.
"""
import math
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
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

BULAN = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
         "Agustus", "September", "Oktober", "November", "Desember"]

INDIGO = colors.HexColor("#3730a3")
INDIGO_SOFT = colors.HexColor("#4f46e5")
SLATE = colors.HexColor("#0f172a")
GREY = colors.HexColor("#64748b")
GOLD = colors.HexColor("#b8923a")
GOLD_LIGHT = colors.HexColor("#e6c978")
PAPER = colors.HexColor("#fffdf7")

STATIC = Path(settings.BASE_DIR) / "core" / "static" / "core"
LOGO_PATH = STATIC / "img" / "logo-udinus.png"
FONT_DIR = STATIC / "fonts"


def _register(alias, filename, fallback):
    path = FONT_DIR / filename
    try:
        if alias not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(alias, str(path)))
        return alias
    except Exception:  # berkas hilang/rusak
        return fallback


F_BODY = _register("SU-Lato", "Lato-Regular.ttf", "Helvetica")
F_BODY_BOLD = _register("SU-Lato-Bold", "Lato-Bold.ttf", "Helvetica-Bold")
F_SCRIPT = _register("SU-GreatVibes", "GreatVibes-Regular.ttf", "Times-Italic")
F_SERIF = _register("SU-Playfair", "PlayfairDisplay.ttf", "Times-Bold")
FAUX_BOLD = F_SERIF == "SU-Playfair"  # Playfair variable dipakai bobot Regular; tebalkan dengan garis tipis


def tanggal_indonesia(dt):
    """Format tanggal ala Indonesia (zona Asia/Jakarta), contoh: 6 November 2026."""
    dt = dt.astimezone(ZoneInfo("Asia/Jakarta"))
    return f"{dt.day} {BULAN[dt.month - 1]} {dt.year}"


def _fit_font(text, font, size, max_width, min_size=14):
    """Kecilkan ukuran font sampai teks muat di lebar yang tersedia."""
    while size > min_size and stringWidth(text, font, size) > max_width:
        size -= 1
    return size


def _spaced(c, cx, y, text, font, size, color, spacing=0.0, bold_stroke=0.0):
    """Teks rata tengah dengan jarak antarhuruf (dan opsi penebalan semu)."""
    width = stringWidth(text, font, size) + spacing * (len(text) - 1)
    c.saveState()  # jarak huruf / mode tebal tidak boleh bocor ke teks berikutnya
    t = c.beginText()
    t.setFont(font, size)
    t.setFillColor(color)
    t.setCharSpace(spacing)
    t.setTextOrigin(cx - width / 2, y)
    if bold_stroke:
        c.setStrokeColor(color)
        c.setLineWidth(bold_stroke)
        t.setTextRenderMode(2)
    t.textOut(text)
    c.drawText(t)
    c.restoreState()
    return width


def _diamond(c, x, y, r, fill):
    p = c.beginPath()
    p.moveTo(x, y + r); p.lineTo(x + r, y); p.lineTo(x, y - r); p.lineTo(x - r, y); p.close()
    c.setFillColor(fill)
    c.drawPath(p, fill=1, stroke=0)


def _corner(c, x, y, sx, sy):
    """Ornamen sudut: busur ganda + berlian kecil. (sx, sy) = arah ke dalam halaman."""
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    for r in (34, 24):
        c.arc(x - r * (1 if sx > 0 else -1) + 0, y - r * (1 if sy > 0 else -1) + 0,
              x + r * (1 if sx > 0 else -1), y + r * (1 if sy > 0 else -1),
              startAng=(0 if sx > 0 else 90) if sy > 0 else (270 if sx > 0 else 180), extent=90)
    _diamond(c, x + 9 * sx, y + 9 * sy, 3.2, GOLD)


def _seal(c, cx, cy, r=33):
    """Segel emas dengan bintang dan pita."""
    # pita
    c.setFillColor(INDIGO)
    for dx in (-13, 13):
        p = c.beginPath()
        p.moveTo(cx + dx - 9, cy - r + 14); p.lineTo(cx + dx + 9, cy - r + 14)
        p.lineTo(cx + dx + 9 + (5 if dx > 0 else -5), cy - r - 20); p.lineTo(cx + dx, cy - r - 12)
        p.lineTo(cx + dx - 9 + (5 if dx > 0 else -5), cy - r - 20); p.close()
        c.drawPath(p, fill=1, stroke=0)
    # lingkaran bergerigi
    c.setFillColor(GOLD)
    p = c.beginPath()
    n = 28
    for i in range(n * 2):
        ang = math.pi * i / n
        rad = r if i % 2 == 0 else r - 3.2
        x, y = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
        p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
    p.close()
    c.drawPath(p, fill=1, stroke=0)
    c.setFillColor(GOLD_LIGHT)
    c.circle(cx, cy, r - 7, fill=1, stroke=0)
    c.setStrokeColor(PAPER)
    c.setLineWidth(1)
    c.circle(cx, cy, r - 10, fill=0, stroke=1)
    # bintang
    c.setFillColor(INDIGO)
    p = c.beginPath()
    for i in range(10):
        ang = math.pi / 2 + math.pi * i / 5
        rad = 15 if i % 2 == 0 else 6.5
        x, y = cx + rad * math.cos(ang), cy + 3 + rad * math.sin(ang)
        p.moveTo(x, y) if i == 0 else p.lineTo(x, y)
    p.close()
    c.drawPath(p, fill=1, stroke=0)
    _spaced(c, cx, cy - 17, "VERIFIED", F_BODY_BOLD, 6.2, INDIGO, spacing=1.2)


def build_certificate_pdf(*, student_name, course_name, teacher_name,
                          number, issued_at, verify_url, signature_path=None,
                          materials_done=None, completed_at=None):
    buf = BytesIO()
    width, height = landscape(A4)
    c = canvas.Canvas(buf, pagesize=(width, height))
    c.setTitle(f"Sertifikat {number}")
    c.setAuthor("SkillUp")
    c.setSubject(f"Sertifikat penyelesaian kursus {course_name}")
    cx = width / 2

    # --- Kertas, watermark, bingkai ---
    c.setFillColor(PAPER)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.saveState()
    c.setFillColor(INDIGO, alpha=0.05)  # alpha harus lewat setFillColor, kalau tidak tertimpa
    c.translate(cx, height / 2 - 40)
    c.rotate(24)
    c.setFont(F_SERIF, 150)
    c.drawCentredString(0, 0, "SKILLUP")
    c.restoreState()

    c.setStrokeColor(INDIGO)
    c.setLineWidth(5)
    c.rect(18, 18, width - 36, height - 36)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    c.rect(28, 28, width - 56, height - 56)
    c.setLineWidth(0.5)
    c.rect(33, 33, width - 66, height - 66)
    for (x, y, sx, sy) in ((28, 28, 1, 1), (width - 28, 28, -1, 1), (28, height - 28, 1, -1), (width - 28, height - 28, -1, -1)):
        _corner(c, x, y, sx, sy)

    # --- Kepala: logo + merek ---
    if LOGO_PATH.exists():
        logo = ImageReader(str(LOGO_PATH))
        lw, lh = logo.getSize()
        th = 50
        tw = th * lw / lh
        c.drawImage(logo, cx - tw / 2, height - 52 - th, tw, th, mask="auto", preserveAspectRatio=True)
    _spaced(c, cx, height - 118, "SKILLUP COURSE PLATFORM", F_BODY_BOLD, 9, GOLD, spacing=3.2)

    # --- Judul ---
    _spaced(c, cx, height - 164, "SERTIFIKAT", F_SERIF, 46, INDIGO, spacing=7, bold_stroke=0.9 if FAUX_BOLD else 0)
    _spaced(c, cx, height - 188, "PENYELESAIAN KURSUS", F_BODY_BOLD, 11, GREY, spacing=4.2)
    c.setFillColor(GREY)
    c.setFont(F_BODY, 12)
    c.drawCentredString(cx, height - 222, "Dengan bangga diberikan kepada")

    # --- Nama penerima ---
    max_w = width - 200
    size = _fit_font(student_name, F_SCRIPT, 58, max_w, min_size=28)
    c.setFillColor(SLATE)
    c.setFont(F_SCRIPT, size)
    c.drawCentredString(cx, height - 272, student_name)
    line_w = min(max(stringWidth(student_name, F_SCRIPT, size) + 60, 300), max_w)
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.9)
    c.line(cx - line_w / 2, height - 284, cx - 8, height - 284)
    c.line(cx + 8, height - 284, cx + line_w / 2, height - 284)
    _diamond(c, cx, height - 284, 3.5, GOLD)

    # --- Keterangan kursus ---
    c.setFillColor(GREY)
    c.setFont(F_BODY, 13)
    c.drawCentredString(cx, height - 314, "telah berhasil menyelesaikan seluruh materi kursus")
    csize = _fit_font(course_name, F_SERIF, 27, width - 220, min_size=15)
    _spaced(c, cx, height - 350, course_name, F_SERIF, csize, INDIGO_SOFT, bold_stroke=0.5 if FAUX_BOLD else 0)
    bits = []
    if materials_done:
        bits.append(f"{materials_done} materi pembelajaran")
    if completed_at:
        bits.append(f"diselesaikan pada {tanggal_indonesia(completed_at)}")
    if bits:
        c.setFillColor(GREY)
        c.setFont(F_BODY, 10.5)
        c.drawCentredString(cx, height - 374, "  \u2022  ".join(bits))

    # --- Footer: tanda tangan | segel | QR ---
    y0 = 78
    left_x, right_x = 175, width - 175

    if signature_path:  # gambar tanda tangan resmi pengajar (diunggah pengajar/admin)
        try:
            sig = ImageReader(str(signature_path))
            sw, sh = sig.getSize()
            scale = min(160 / sw, 48 / sh)
            c.drawImage(sig, left_x - sw * scale / 2, y0 + 42, sw * scale, sh * scale, mask="auto")
        except Exception:  # file rusak/hilang: tetap terbitkan PDF dengan garis kosong
            pass
    c.setStrokeColor(SLATE)
    c.setLineWidth(0.8)
    c.line(left_x - 85, y0 + 38, left_x + 85, y0 + 38)
    nsize = _fit_font(teacher_name, F_BODY_BOLD, 12, 190, min_size=8)
    c.setFillColor(SLATE)
    c.setFont(F_BODY_BOLD, nsize)
    c.drawCentredString(left_x, y0 + 22, teacher_name)
    c.setFillColor(GREY)
    c.setFont(F_BODY, 9.5)
    c.drawCentredString(left_x, y0 + 9, "Pengajar")

    _seal(c, cx, y0 + 62)
    c.setFillColor(SLATE)
    c.setFont(F_BODY, 10)
    c.drawCentredString(cx, y0 - 8, f"Diterbitkan pada {tanggal_indonesia(issued_at)}")

    qr_size = 76
    widget = qr.QrCodeWidget(verify_url)
    x1, y1, x2, y2 = widget.getBounds()
    d = Drawing(qr_size, qr_size, transform=[qr_size / (x2 - x1), 0, 0, qr_size / (y2 - y1), 0, 0])
    d.add(widget)
    renderPDF.draw(d, c, right_x - qr_size / 2, y0 + 22)
    c.setFillColor(GREY)
    c.setFont(F_BODY, 8)
    c.drawCentredString(right_x, y0 + 11, "Pindai untuk verifikasi keaslian")
    c.setFillColor(SLATE)
    c.setFont("Courier", 7.4)
    c.drawCentredString(right_x, y0, number)

    c.setFillColor(GREY)
    c.setFont(F_BODY, 7.6)
    c.drawCentredString(cx, 46, f"Keaslian sertifikat ini dapat diperiksa di {verify_url}")

    c.showPage()
    c.save()
    return buf.getvalue()
