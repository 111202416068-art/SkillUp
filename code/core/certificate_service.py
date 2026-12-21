"""Logika sertifikat yang dipakai bersama oleh portal (HTML) dan API v4."""
from pathlib import Path

from django.db.models import Count, Max
from django.utils import timezone

from .certificates import build_certificate_pdf
from .models import ContentCompletion


def _name(user):
    return user.get_full_name() or user.username


def signature_path(course):
    """Path file tanda tangan pengajar jika ada dan benar-benar ada di disk."""
    if not course.signature:
        return None
    try:
        path = Path(course.signature.path)
    except (ValueError, NotImplementedError):
        return None
    return str(path) if path.exists() else None


def render_pdf(cert, verify_url):
    m = cert.member
    done = ContentCompletion.objects.filter(member=m).aggregate(n=Count("id"), last=Max("completed_at"))
    return build_certificate_pdf(
        student_name=_name(m.user_id),
        course_name=m.course_id.name,
        teacher_name=_name(m.course_id.teacher),
        number=cert.number,
        issued_at=cert.issued_at,
        verify_url=verify_url,
        signature_path=signature_path(m.course_id),
        materials_done=done["n"],
        completed_at=done["last"],
    )


def revoke(cert, by_user, reason):
    """Cabut sertifikat. Pemanggil harus sudah memeriksa hak akses dan status."""
    cert.status = cert.STATUS_REVOKED
    cert.revoked_at = timezone.now()
    cert.revoked_by = by_user
    cert.revoked_reason = reason
    cert.save(update_fields=["status", "revoked_at", "revoked_by", "revoked_reason"])
    return cert


def qr_svg(url):
    """QR code sebagai SVG inline untuk pratinjau HTML (None jika library qrcode tidak ada)."""
    try:
        import qrcode
        from qrcode.image.svg import SvgPathImage
    except ImportError:
        return None
    from io import BytesIO
    buf = BytesIO()
    qrcode.make(url, image_factory=SvgPathImage, box_size=10, border=0).save(buf)
    return buf.getvalue().decode()


def preview_context(cert, verify_url):
    """Data tambahan untuk halaman pratinjau sertifikat (selaras dengan PDF)."""
    from .certificates import tanggal_indonesia
    m = cert.member
    done = ContentCompletion.objects.filter(member=m).aggregate(n=Count("id"), last=Max("completed_at"))
    return {
        "signature_url": m.course_id.signature.url if signature_path(m.course_id) else None,
        "qr_svg": qr_svg(verify_url),
        "materials_done": done["n"],
        "completed_date": tanggal_indonesia(done["last"]) if done["last"] else None,
    }
