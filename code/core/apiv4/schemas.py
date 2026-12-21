"""Schema request/response API v4."""
import re
from datetime import datetime
from typing import List, Optional

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from ninja import Schema
from pydantic import Field, field_validator

from core.portal import full_name, is_teacher

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.@+-]{5,150}$")
PASSWORD_RE = re.compile(r"^(?=.*[A-Za-z])(?=.*\d).+$")


def _valid_email(value: str) -> str:
    try:
        validate_email(value)
    except DjangoValidationError:
        raise ValueError("Format email tidak valid")
    return value.strip().lower()


def _valid_password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password minimal terdiri dari 8 karakter")
    if not PASSWORD_RE.match(value):
        raise ValueError("Password harus mengandung huruf dan angka")
    return value


class InSchema(Schema):
    """Dasar semua schema INPUT. PostgreSQL menolak karakter NUL (0x00) di string, yang kalau lolos
    menjadi error 500; di sini ditolak lebih awal sebagai 422."""

    @field_validator("*", mode="after")
    @classmethod
    def no_nul_characters(cls, v):
        if isinstance(v, str) and "\x00" in v:
            raise ValueError("Teks tidak boleh mengandung karakter NUL (0x00)")
        return v


class MessageOut(Schema):
    detail: str


# ---------------------------------------------------------------- auth & user
class RegisterIn(InSchema):
    username: str
    password: str
    email: str
    first_name: str = Field("", max_length=150)
    last_name: str = Field("", max_length=150)

    @field_validator("username")
    @classmethod
    def check_username(cls, v):
        if not USERNAME_RE.match(v):
            raise ValueError("Username 5-150 karakter: huruf, angka, dan . _ @ + -")
        return v

    @field_validator("password")
    @classmethod
    def check_password(cls, v):
        return _valid_password(v)

    @field_validator("email")
    @classmethod
    def check_email(cls, v):
        return _valid_email(v)


class SignInIn(InSchema):
    username: str
    password: str


class TokenOut(Schema):
    access: str
    refresh: str
    token_type: str = "bearer"


class RefreshIn(InSchema):
    refresh: str


class AccessOut(Schema):
    access: str
    token_type: str = "bearer"


class ChangePasswordIn(InSchema):
    old_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v):
        return _valid_password(v)


class UserOut(Schema):
    id: int
    username: str
    email: str
    first_name: str
    last_name: str
    is_staff: bool
    is_active: bool
    date_joined: datetime


class MeOut(UserOut):
    is_teacher: bool

    @staticmethod
    def resolve_is_teacher(obj):
        return is_teacher(obj)


class UserPatchIn(InSchema):
    """Hanya field ini yang bisa diubah lewat API. is_staff TIDAK ada di sini
    sehingga tidak ada jalan menaikkan hak akses lewat API."""
    first_name: Optional[str] = Field(None, max_length=150)
    last_name: Optional[str] = Field(None, max_length=150)
    email: Optional[str] = None
    is_active: Optional[bool] = None  # khusus admin

    @field_validator("email")
    @classmethod
    def check_email(cls, v):
        return None if v is None else _valid_email(v)


class UserPage(Schema):
    items: List[UserOut]
    total: int
    per_page: int


class PersonOut(Schema):
    id: int
    username: str
    full_name: str

    @staticmethod
    def resolve_full_name(obj):
        return full_name(obj)


# --------------------------------------------------------------------- course
class CourseIn(InSchema):
    name: str = Field(..., min_length=1, max_length=100)
    description: str = Field("-", max_length=20000)
    price: int = Field(10000, ge=0, le=1_000_000_000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Nama kursus tidak boleh kosong")
        return v


class CourseCreateIn(CourseIn):
    teacher_id: Optional[int] = None  # hanya admin yang boleh mengisi


class CourseOut(Schema):
    id: int
    name: str
    description: str
    price: int
    teacher: PersonOut
    created_at: datetime
    updated_at: datetime


class CoursePage(Schema):
    items: List[CourseOut]
    total: int
    per_page: int


# -------------------------------------------------------------------- content
class ContentIn(InSchema):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = Field("-", max_length=20000)
    video_url: Optional[str] = Field(None, max_length=200)
    parent_id: Optional[int] = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Judul konten tidak boleh kosong")
        return v

    @field_validator("video_url")
    @classmethod
    def check_url(cls, v):
        if v and not re.match(r"^https?://", v):
            raise ValueError("video_url harus diawali http:// atau https://")
        return v or None


class ContentOut(Schema):
    id: int
    course_id: int
    parent_id: Optional[int] = None
    name: str
    description: str
    video_url: Optional[str] = None
    created_at: datetime

    @staticmethod
    def resolve_course_id(obj):
        return obj.course_id_id

    @staticmethod
    def resolve_parent_id(obj):
        return obj.parent_id_id


# -------------------------------------------------------- enrollment/progress
class MemberOut(Schema):
    id: int
    course_id: int
    course_name: str
    user_id: int
    username: str
    roles: str
    joined_at: datetime
    total_contents: int
    completed_contents: int
    percent: int
    complete: bool
    certificate_number: Optional[str] = None


class MemberPage(Schema):
    items: List[MemberOut]
    total: int
    per_page: int


class ProgressOut(Schema):
    course_id: int
    total_contents: int
    completed_contents: int
    percent: int
    complete: bool
    completed_content_ids: List[int]
    certificate_number: Optional[str] = None


# -------------------------------------------------------------------- comment
class CommentIn(InSchema):
    comment: str = Field(..., min_length=1, max_length=2000)

    @field_validator("comment")
    @classmethod
    def strip_comment(cls, v):
        v = v.strip()
        if not v:
            raise ValueError("Komentar tidak boleh kosong")
        return v


class CommentOut(Schema):
    id: int
    content_id: int
    user: PersonOut
    comment: str
    created_at: datetime

    @staticmethod
    def resolve_content_id(obj):
        return obj.content_id_id

    @staticmethod
    def resolve_user(obj):
        return obj.member_id.user_id


class CommentPage(Schema):
    items: List[CommentOut]
    total: int
    per_page: int


# ---------------------------------------------------------------- sertifikat
class CertificateOut(Schema):
    number: str
    status: str
    course_id: int
    course_name: str
    student_name: str
    teacher_name: str
    issued_at: datetime
    verify_url: str


class CertificatePage(Schema):
    items: List[CertificateOut]
    total: int
    per_page: int


class CertificateVerifyOut(Schema):
    """Data publik hasil verifikasi. Sengaja tanpa email/username/id."""
    valid: bool
    status: str
    number: str
    student_name: str
    course_name: str
    teacher_name: str
    issued_at: datetime


class RevokeIn(InSchema):
    reason: str = Field(..., min_length=3, max_length=200)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, v):
        v = v.strip()
        if len(v) < 3:
            raise ValueError("Alasan pencabutan minimal 3 karakter")
        return v
