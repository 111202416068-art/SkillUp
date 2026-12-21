"""Endpoint kursus dan materi (course content)."""
from typing import List, Optional

from django.contrib.auth import get_user_model
from ninja import Router
from ninja.errors import HttpError

from core.models import Course, CourseContent

from . import permissions as perm
from .common import DEFAULT_LIMIT, delete_or_409, paginate, strip_nul
from .schemas import (ContentIn, ContentOut, CourseCreateIn, CourseIn, CourseOut,
                      CoursePage)

User = get_user_model()
router = Router(tags=["Courses"])

SORTS = {"id", "-id", "name", "-name", "price", "-price"}  # sama dengan API v2


@router.get("", response=CoursePage, auth=None, summary="Katalog kursus (publik)")
def list_courses(request, skip: int = 0, limit: int = DEFAULT_LIMIT,
                 search: Optional[str] = None, price: Optional[int] = None, sort: str = "id"):
    qs = Course.objects.select_related("teacher")
    if search:
        qs = qs.filter(name__icontains=strip_nul(search).strip())
    if price is not None:
        qs = qs.filter(price=price)
    return paginate(qs.order_by(sort if sort in SORTS else "id"), skip, limit)


@router.get("/{course_id}", response=CourseOut, auth=None, summary="Detail kursus (publik)")
def get_course(request, course_id: int):
    return perm.get_course(course_id)


@router.post("", response={201: CourseOut}, summary="Buat kursus (pengajar/admin)")
def create_course(request, data: CourseCreateIn):
    actor = request.auth
    perm.require_teacher(actor)
    teacher = actor
    if data.teacher_id is not None and data.teacher_id != actor.id:
        perm.require_staff(actor)  # hanya admin yang boleh membuat kursus atas nama pengajar lain
        teacher = User.objects.filter(pk=data.teacher_id, is_active=True).first()
        if teacher is None:
            raise HttpError(422, "teacher_id tidak ditemukan atau akun nonaktif")
    course = Course.objects.create(name=data.name, description=data.description,
                                   price=data.price, teacher=teacher)
    return 201, perm.get_course(course.id)


@router.put("/{course_id}", response=CourseOut, summary="Ubah kursus (pengajar pemilik/admin)")
def update_course(request, course_id: int, data: CourseIn):
    course = perm.get_course(course_id)
    perm.require_course_owner(request.auth, course)
    course.name, course.description, course.price = data.name, data.description, data.price
    course.save()
    return course


@router.delete("/{course_id}", response={204: None}, summary="Hapus kursus (pengajar pemilik/admin)")
def delete_course(request, course_id: int):
    course = perm.get_course(course_id)
    perm.require_course_owner(request.auth, course)
    delete_or_409(course, "Kursus masih memiliki materi atau peserta sehingga tidak bisa dihapus")
    return 204, None


# --------------------------------------------------------------------- materi
def _check_parent(course, parent_id, content=None):
    """Induk harus ada di kursus yang sama, bukan diri sendiri, dan tidak boleh membentuk siklus."""
    if parent_id is None:
        return
    parent = CourseContent.objects.filter(pk=parent_id, course_id=course).first()
    if parent is None:
        raise HttpError(422, "parent_id tidak ditemukan di kursus ini")
    if content is not None:
        node, hops = parent, 0
        while node is not None and hops < 100:
            if node.pk == content.pk:
                raise HttpError(422, "parent_id tidak valid: membentuk siklus")
            node = node.parent_id
            hops += 1


@router.get("/{course_id}/contents", response=List[ContentOut], summary="Daftar materi (peserta/pengajar/admin)")
def list_contents(request, course_id: int):
    course = perm.get_course(course_id)
    perm.require_course_viewer(request.auth, course)
    return CourseContent.objects.filter(course_id=course).order_by("id")


@router.post("/{course_id}/contents", response={201: ContentOut}, summary="Tambah materi (pengajar pemilik/admin)")
def create_content(request, course_id: int, data: ContentIn):
    course = perm.get_course(course_id)
    perm.require_course_owner(request.auth, course)
    _check_parent(course, data.parent_id)
    content = CourseContent.objects.create(
        course_id=course, name=data.name, description=data.description,
        video_url=data.video_url, parent_id_id=data.parent_id,
    )
    return 201, content
