"""Sertifikat: klaim, lihat, unduh PDF, verifikasi publik, pencabutan."""
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from ninja import Router
from ninja.errors import HttpError

from core import certificate_service
from core.models import Certificate, CourseMember
from core.portal import full_name, progress_for

from . import permissions as perm
from .common import DEFAULT_LIMIT, paginate, strip_nul
from .schemas import (CertificateOut, CertificatePage, CertificateVerifyOut,
                      MessageOut, RevokeIn)

router = Router(tags=["Certificates"])


def _qs():
    return Certificate.objects.select_related("member__user_id", "member__course_id__teacher")


def _verify_url(request, cert):
    """Alamat halaman verifikasi publik (sama dengan yang ada di QR code PDF)."""
    return request.build_absolute_uri(reverse("verify_certificate", args=[cert.number]))


def _out(request, cert):
    m = cert.member
    return {
        "number": cert.number, "status": cert.status,
        "course_id": m.course_id_id, "course_name": m.course_id.name,
        "student_name": full_name(m.user_id), "teacher_name": full_name(m.course_id.teacher),
        "issued_at": cert.issued_at, "verify_url": _verify_url(request, cert),
    }


def _viewable(user, cert):
    """Pemilik, pengajar kursus tsb, atau admin (aturan sama dengan portal)."""
    m = cert.member
    if user.id not in (m.user_id_id, m.course_id.teacher_id) and not user.is_staff:
        perm.forbidden("Anda tidak berhak mengakses sertifikat ini")


@router.post("/courses/{course_id}/certificate", response={201: CertificateOut},
             summary="Klaim sertifikat (siswa yang sudah menyelesaikan semua materi)")
def claim_certificate(request, course_id: int):
    """Sertifikat hanya terbit jika 100% materi selesai, hanya untuk siswa, dan hanya sekali."""
    course = perm.get_course(course_id)
    member = CourseMember.objects.filter(course_id=course, user_id=request.auth).first()
    if member is None:
        perm.forbidden("Anda belum terdaftar di kursus ini")
    if member.roles != "std":
        perm.forbidden("Sertifikat hanya untuk siswa")
    (member,) = progress_for([member])
    if member.cert is not None:
        raise HttpError(409, "Sertifikat untuk kursus ini sudah pernah diterbitkan")
    if not member.complete:
        perm.forbidden(f"Selesaikan semua materi dulu ({member.done} dari {member.total} selesai)")
    try:
        with transaction.atomic():
            cert = Certificate.objects.create(member=member, number=Certificate.make_number(member))
    except IntegrityError:  # dua klaim bersamaan; dijaga OneToOne di database
        raise HttpError(409, "Sertifikat untuk kursus ini sudah pernah diterbitkan")
    return 201, _out(request, _qs().get(pk=cert.pk))


@router.get("/me/certificates", response=CertificatePage, summary="Sertifikat milik saya")
def my_certificates(request, skip: int = 0, limit: int = DEFAULT_LIMIT):
    qs = _qs().filter(member__user_id=request.auth).order_by("id")
    return paginate(qs, skip, limit, mapper=lambda items: [_out(request, c) for c in items])


@router.get("/certificates/verify/{number}", response=CertificateVerifyOut, auth=None,
            summary="Verifikasi keaslian sertifikat (publik)")
def verify_certificate(request, number: str):
    cert = _qs().filter(number=strip_nul(number)).first()
    if cert is None:
        raise HttpError(404, "Sertifikat tidak ditemukan")
    m = cert.member
    return {
        "valid": not cert.is_revoked, "status": cert.status, "number": cert.number,
        "student_name": full_name(m.user_id), "course_name": m.course_id.name,
        "teacher_name": full_name(m.course_id.teacher), "issued_at": cert.issued_at,
    }


@router.get("/certificates/{number}", response=CertificateOut, summary="Detail sertifikat")
def get_certificate(request, number: str):
    cert = get_object_or_404(_qs(), number=strip_nul(number))
    _viewable(request.auth, cert)
    return _out(request, cert)


@router.get("/certificates/{number}/pdf", summary="Unduh sertifikat (PDF)", response={200: None})
def certificate_pdf(request, number: str):
    cert = get_object_or_404(_qs(), number=strip_nul(number))
    _viewable(request.auth, cert)
    if cert.is_revoked:
        perm.forbidden("Sertifikat ini sudah dicabut dan tidak bisa diunduh")
    pdf = certificate_service.render_pdf(cert, _verify_url(request, cert))
    resp = HttpResponse(pdf, content_type="application/pdf")
    resp["Content-Disposition"] = f'attachment; filename="sertifikat-{cert.number}.pdf"'
    return resp


@router.post("/certificates/{number}/revoke", response=MessageOut,
             summary="Cabut sertifikat (pengajar pemilik kursus / admin)")
def revoke_certificate(request, number: str, data: RevokeIn):
    cert = get_object_or_404(_qs(), number=strip_nul(number))
    perm.require_course_owner(request.auth, cert.member.course_id)
    if cert.is_revoked:
        raise HttpError(409, "Sertifikat sudah dicabut sebelumnya")
    certificate_service.revoke(cert, request.auth, data.reason)
    return {"detail": f"Sertifikat {cert.number} dicabut"}
