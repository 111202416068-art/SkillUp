import jwt
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import IntegrityError
from django.db.models.deletion import RestrictedError
from django.shortcuts import get_object_or_404
from ninja import NinjaAPI, Schema
from ninja.errors import HttpError
from ninja.security import HttpBearer

from .models import User, Course
from .schemas import UserSchema, UserCreateSchema, UserUpdateSchema


class CourseIn(Schema):
    name: str
    description: str
    price: int

class CourseSchema(Schema):
    id: int
    name: str
    description: str
    price: int

    
# -----------------------------
# AUTH
# -----------------------------
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = 60


def create_access_token(user: User) -> str:
    payload = {
        "sub": str(user.id),
        "exp": datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=JWT_ALGORITHM)


class JWTAuth(HttpBearer):
    def authenticate(self, request, token):
        try:
            payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[JWT_ALGORITHM])
            return User.objects.get(id=int(payload["sub"]), is_active=True)
        except (jwt.PyJWTError, User.DoesNotExist, KeyError, ValueError):
            return None


class LoginSchema(Schema):
    username: str
    password: str


class TokenSchema(Schema):
    access_token: str
    token_type: str = "bearer"


apiv3 = NinjaAPI(
    title="SimpleLMS API v3",
    version="3.0.0",
    urls_namespace="apiv3",
    auth=JWTAuth(),
)


def require_self_or_staff(request, user_id: int):
    if request.auth.id != user_id and not request.auth.is_staff:
        raise HttpError(403, "Anda tidak punya akses")


def require_staff(request):
    if not request.auth.is_staff:
        raise HttpError(403, "Hanya admin yang boleh melakukan ini")


# -----------------------------
# LOGIN (publik)
# -----------------------------
@apiv3.post("/auth/login", response=TokenSchema, auth=None)
def login(request, data: LoginSchema):
    user = authenticate(username=data.username, password=data.password)
    if user is None:
        raise HttpError(401, "Username atau password salah")
    return {"access_token": create_access_token(user)}


@apiv3.get("/auth/me", response=UserSchema)
def me(request):
    return request.auth


# -----------------------------
# USERS
# -----------------------------
@apiv3.get("/users", response=list[UserSchema])
def get_users(request):
    require_staff(request)
    return User.objects.all()


@apiv3.get("/users/{id}", response=UserSchema)
def get_user(request, id: int):
    require_self_or_staff(request, id)
    return get_object_or_404(User, id=id)


@apiv3.post("/users", response=UserSchema)
def create_user(request, payload: UserCreateSchema):
    require_staff(request)
    data = payload.dict()
    if User.objects.filter(username__iexact=data["username"]).exists():
        raise HttpError(409, "Username sudah dipakai")
    password = data.pop("password", None)
    user = User(**data)
    if password:
        user.set_password(password)
    try:
        user.save()
    except IntegrityError:
        raise HttpError(409, "Username sudah dipakai")
    return user


@apiv3.put("/users/{id}", response=UserSchema)
def update_user(request, id: int, payload: UserUpdateSchema):
    require_self_or_staff(request, id)
    user = get_object_or_404(User, id=id)
    data = payload.dict(exclude_unset=True)
    password = data.pop("password", None)
    for attr, value in data.items():
        setattr(user, attr, value)
    if password:
        user.set_password(password)
    user.save()
    return user


@apiv3.delete("/users/{id}")
def delete_user(request, id: int):
    require_staff(request)
    user = get_object_or_404(User, id=id)
    try:
        user.delete()
    except RestrictedError:
        raise HttpError(409, "User masih menjadi pengajar atau peserta kursus sehingga tidak dapat dihapus")
    return {"message": "User berhasil dihapus"}


# -----------------------------
# COURSES
# -----------------------------
@apiv3.get("/courses", response=list[CourseSchema], auth=None)
def list_courses(request):
    return Course.objects.all()


@apiv3.get("/courses/{id}", response=CourseSchema, auth=None)
def get_course(request, id: int):
    return get_object_or_404(Course, pk=id)


@apiv3.post("/courses", response=CourseSchema)
def create_course(request, data: CourseIn):
    return Course.objects.create(
        name=data.name,
        description=data.description,
        price=data.price,
        teacher=request.auth,
    )


@apiv3.put("/courses/{id}", response=CourseSchema)
def update_course(request, id: int, data: CourseIn):
    course = get_object_or_404(Course, pk=id)
    if course.teacher_id != request.auth.id and not request.auth.is_staff:
        raise HttpError(403, "Hanya pengajar course ini yang boleh mengubah")

    course.name = data.name
    course.description = data.description
    course.price = data.price
    course.save()
    return course


@apiv3.delete("/courses/{id}")
def delete_course(request, id: int):
    course = get_object_or_404(Course, pk=id)
    if course.teacher_id != request.auth.id and not request.auth.is_staff:
        raise HttpError(403, "Hanya pengajar course ini yang boleh menghapus")

    try:
        course.delete()
    except RestrictedError:
        raise HttpError(409, "Kursus masih memiliki materi atau peserta sehingga tidak dapat dihapus")
    return {"success": True}