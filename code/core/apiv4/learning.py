"""Alur belajar: detail materi, enrollment, progres, komentar."""
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from core.models import Certificate, Comment, ContentCompletion, CourseMember
from core.portal import progress_for

from . import permissions as perm
from .common import DEFAULT_LIMIT, delete_or_409, paginate
from .courses import _check_parent
from .schemas import (CommentIn, CommentOut, CommentPage, ContentIn, ContentOut,
                      MemberOut, MemberPage, ProgressOut)

router = Router(tags=["Learning"])


# ------------------------------------------------------------ detail materi
@router.get("/contents/{content_id}", response=ContentOut, summary="Detail materi")
def get_content(request, content_id: int):
    content = perm.get_content(content_id)
    perm.require_course_viewer(request.auth, content.course_id)
    return content


@router.put("/contents/{content_id}", response=ContentOut, summary="Ubah materi (pengajar pemilik/admin)")
def update_content(request, content_id: int, data: ContentIn):
    content = perm.get_content(content_id)
    course = content.course_id
    perm.require_course_owner(request.auth, course)
    _check_parent(course, data.parent_id, content=content)
    content.name, content.description = data.name, data.description
    content.video_url, content.parent_id_id = data.video_url, data.parent_id
    content.save()
    return content


@router.delete("/contents/{content_id}", response={204: None}, summary="Hapus materi (pengajar pemilik/admin)")
def delete_content(request, content_id: int):
    content = perm.get_content(content_id)
    perm.require_course_owner(request.auth, content.course_id)
    delete_or_409(content, "Materi masih memiliki sub-materi; hapus sub-materinya dulu")
    return 204, None


# --------------------------------------------------------------- enrollment
def member_out(m):
    """Ubah CourseMember (yang sudah dilewatkan progress_for) menjadi dict MemberOut."""
    return {
        "id": m.id, "course_id": m.course_id_id, "course_name": m.course_id.name,
        "user_id": m.user_id_id, "username": m.user_id.username, "roles": m.roles,
        "joined_at": m.created_at, "total_contents": m.total, "completed_contents": m.done,
        "percent": m.percent, "complete": m.complete,
        "certificate_number": m.cert.number if m.cert else None,
    }


def members_out(members):
    return [member_out(m) for m in progress_for(members)]


def _member_qs():
    return CourseMember.objects.select_related("course_id", "user_id", "certificate")


@router.post("/courses/{course_id}/enroll", response={201: MemberOut}, summary="Daftar ke kursus (sebagai siswa)")
def enroll(request, course_id: int):
    course = perm.get_course(course_id)
    user = request.auth
    if course.teacher_id == user.id:
        perm.forbidden("Anda pengajar kursus ini, tidak bisa mendaftar sebagai siswa")
    if CourseMember.objects.filter(course_id=course, user_id=user).exists():
        raise HttpError(409, "Anda sudah terdaftar di kursus ini")
    try:
        with transaction.atomic():
            member = CourseMember.objects.create(course_id=course, user_id=user, roles="std")
    except IntegrityError:  # dua request bersamaan; dijaga UniqueConstraint di database
        raise HttpError(409, "Anda sudah terdaftar di kursus ini")
    return 201, members_out([_member_qs().get(pk=member.pk)])[0]


@router.get("/me/courses", response=MemberPage, summary="Kursus yang saya ikuti + progres")
def my_courses(request, skip: int = 0, limit: int = DEFAULT_LIMIT):
    qs = _member_qs().filter(user_id=request.auth).order_by("id")
    return paginate(qs, skip, limit, mapper=members_out)


@router.get("/courses/{course_id}/members", response=MemberPage, summary="Peserta kursus (pengajar pemilik/admin)")
def course_members(request, course_id: int, skip: int = 0, limit: int = DEFAULT_LIMIT):
    course = perm.get_course(course_id)
    perm.require_course_owner(request.auth, course)
    qs = _member_qs().filter(course_id=course).order_by("id")
    return paginate(qs, skip, limit, mapper=members_out)


# ------------------------------------------------------------------- progres
def _student_member(user, content):
    member = perm.membership_of(user, content.course_id)
    if member is None:
        perm.forbidden("Anda belum terdaftar di kursus ini")
    if member.roles != "std":
        perm.forbidden("Hanya siswa yang punya progres belajar")
    return member


def _progress(member):
    (member,) = progress_for([member])
    done_ids = list(ContentCompletion.objects.filter(member=member)
                    .order_by("content_id").values_list("content_id", flat=True))
    return {
        "course_id": member.course_id_id, "total_contents": member.total,
        "completed_contents": member.done, "percent": member.percent,
        "complete": member.complete, "completed_content_ids": done_ids,
        "certificate_number": member.cert.number if member.cert else None,
    }


@router.post("/contents/{content_id}/complete", response=ProgressOut, summary="Tandai materi selesai (siswa)")
def complete_content(request, content_id: int):
    content = perm.get_content(content_id)
    member = _student_member(request.auth, content)
    ContentCompletion.objects.get_or_create(member=member, content=content)  # idempoten
    return _progress(member)


@router.delete("/contents/{content_id}/complete", response=ProgressOut, summary="Batalkan tanda selesai (siswa)")
def uncomplete_content(request, content_id: int):
    content = perm.get_content(content_id)
    member = _student_member(request.auth, content)
    if Certificate.objects.filter(member=member).exists():
        raise HttpError(409, "Sertifikat sudah terbit, jadi tanda selesai tidak bisa dibatalkan")
    ContentCompletion.objects.filter(member=member, content=content).delete()
    return _progress(member)


@router.get("/courses/{course_id}/progress", response=ProgressOut, summary="Progres saya di sebuah kursus")
def course_progress(request, course_id: int):
    course = perm.get_course(course_id)
    member = perm.membership_of(request.auth, course)
    if member is None:
        perm.forbidden("Anda belum terdaftar di kursus ini")
    return _progress(member)


# ------------------------------------------------------------------ komentar
@router.get("/contents/{content_id}/comments", response=CommentPage, summary="Komentar sebuah materi")
def list_comments(request, content_id: int, skip: int = 0, limit: int = DEFAULT_LIMIT):
    content = perm.get_content(content_id)
    perm.require_course_viewer(request.auth, content.course_id)
    qs = Comment.objects.filter(content_id=content).select_related("member_id__user_id").order_by("id")
    return paginate(qs, skip, limit)


@router.post("/contents/{content_id}/comments", response={201: CommentOut}, summary="Tulis komentar (peserta kursus)")
def create_comment(request, content_id: int, data: CommentIn):
    content = perm.get_content(content_id)
    member = perm.membership_of(request.auth, content.course_id)
    if member is None:
        perm.forbidden("Hanya peserta kursus yang boleh berkomentar")
    comment = Comment.objects.create(content_id=content, member_id=member, comment=data.comment)
    return 201, Comment.objects.select_related("member_id__user_id").get(pk=comment.pk)


@router.delete("/comments/{comment_id}", response={204: None}, summary="Hapus komentar (penulis, pengajar pemilik, admin)")
def delete_comment(request, comment_id: int):
    comment = get_object_or_404(
        Comment.objects.select_related("member_id", "content_id__course_id"), pk=comment_id)
    user = request.auth
    is_author = comment.member_id.user_id_id == user.id
    is_owner = comment.content_id.course_id.teacher_id == user.id
    if not (is_author or is_owner or user.is_staff):
        perm.forbidden("Anda tidak boleh menghapus komentar ini")
    comment.delete()
    return 204, None
