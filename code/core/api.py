from typing import List
from django.shortcuts import get_object_or_404
from ninja import NinjaAPI, Schema
from ninja.errors import HttpError
from ninja_simple_jwt.auth.ninja_auth import HttpJwtAuth
from ninja_simple_jwt.auth.views.api import mobile_auth_router
from .models import Comment, Course, CourseContent, CourseMember, User

api = NinjaAPI(
    title="SimpleLMS JWT API",
    version="1.0.0",
    urls_namespace="api_jwt",
)
api.add_router("/auth/", mobile_auth_router)
apiAuth = HttpJwtAuth()


class CourseMemberOut(Schema):
    id: int
    course_id: int
    user_id: int


class CommentIn(Schema):
    content_id: int
    comment: str


@api.get("/mycourses/", auth=apiAuth, response=List[CourseMemberOut])
def getMyCourses(request):
    user = get_object_or_404(User, pk=request.user.id)
    return CourseMember.objects.filter(user_id=user).select_related("course_id", "user_id")


@api.post("/course/{id}/enroll/", auth=apiAuth, response=CourseMemberOut)
def courseEnrollment(request, id: int):
    user = get_object_or_404(User, pk=request.user.id)
    course = get_object_or_404(Course, pk=id)
    enrollment, _ = CourseMember.objects.get_or_create(user_id=user, course_id=course)
    return enrollment


@api.post("/comments/", auth=apiAuth)
def postComment(request, data: CommentIn):
    user = get_object_or_404(User, pk=request.user.id)
    content = CourseContent.objects.filter(id=data.content_id).first()
    if content is None:
        raise HttpError(404, "CourseContent tidak ditemukan")

    coursemember = CourseMember.objects.filter(
        user_id=user, course_id=content.course_id
    ).first()
    if coursemember:
        Comment.objects.create(
            comment=data.comment,
            member_id=coursemember,
            content_id=content,
        )
        return {"message": "berhasil"}

    return {"message": "tidak boleh komentar di sini"}