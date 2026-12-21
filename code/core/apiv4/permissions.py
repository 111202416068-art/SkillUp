"""Aturan hak akses (authorization) API v4 - satu tempat, dipakai semua endpoint.

Role di SkillUp:
  - admin   : user.is_staff
  - teacher : is_staff ATAU menjadi pengajar minimal satu kursus (sama dengan portal)
  - student : user yang terdaftar sebagai CourseMember di sebuah kursus
"""
from django.shortcuts import get_object_or_404
from ninja.errors import HttpError

from core.models import Course, CourseContent, CourseMember
from core.portal import is_teacher


def forbidden(message="Anda tidak punya akses ke resource ini"):
    raise HttpError(403, message)


def require_staff(user):
    if not user.is_staff:
        forbidden("Hanya admin yang boleh melakukan ini")


def require_self_or_staff(user, user_id):
    if user.id != user_id and not user.is_staff:
        forbidden()


def require_teacher(user):
    if not is_teacher(user):
        forbidden("Hanya pengajar atau admin yang boleh melakukan ini")


def require_course_owner(user, course):
    if course.teacher_id != user.id and not user.is_staff:
        forbidden("Hanya pengajar kursus ini atau admin yang boleh melakukan ini")


def get_course(course_id):
    return get_object_or_404(Course.objects.select_related("teacher"), pk=course_id)


def get_content(content_id):
    return get_object_or_404(CourseContent.objects.select_related("course_id"), pk=content_id)


def membership_of(user, course):
    return CourseMember.objects.filter(course_id=course, user_id=user).first()


def require_course_viewer(user, course):
    """Boleh melihat isi kursus: pengajar pemilik, admin, atau peserta terdaftar.

    Mengembalikan CourseMember milik user (None untuk pengajar/admin non-peserta).
    """
    member = membership_of(user, course)
    if member is None and course.teacher_id != user.id and not user.is_staff:
        forbidden("Anda belum terdaftar di kursus ini")
    return member
