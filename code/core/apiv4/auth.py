"""Autentikasi API v4: JWT (access + refresh) memakai token dari django-ninja-simple-jwt.

Keputusan desain:
  * Hak akses TIDAK dibaca dari klaim di dalam token (bisa kedaluwarsa/usang), tetapi
    dari database pada setiap request. User yang dinonaktifkan langsung ditolak.
  * Refresh juga memeriksa user masih aktif dan membuat klaim baru dari database.
  * Logout: `jti` access + refresh token dicatat di tabel BlacklistedToken dan ditolak
    sampai token itu kedaluwarsa. Access token sengaja pendek (15 menit).
"""
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.signals import user_logged_in
from django.core.exceptions import ValidationError as DjangoValidationError
from datetime import datetime, timezone as dt_timezone

from django.db import IntegrityError, transaction
from jwt import PyJWTError
from ninja import Router
from ninja.errors import HttpError
from ninja.security import HttpBearer
from core.models import BlacklistedToken
from ninja_simple_jwt.jwt.token_operations import (
    TokenTypes, decode_token, get_access_token_for_user, get_refresh_token_for_user,
)

from .schemas import (AccessOut, ChangePasswordIn, MeOut, MessageOut, RefreshIn,
                      RegisterIn, SignInIn, TokenOut, UserOut)

User = get_user_model()


def _active_user_from_claims(payload):
    try:
        return User.objects.filter(pk=payload.get("user_id"), is_active=True).first()
    except (TypeError, ValueError):
        return None


def _is_revoked(payload):
    return BlacklistedToken.objects.filter(jti=payload.get("jti", "")).exists()


def _revoke(payload, user):
    expires = datetime.fromtimestamp(payload["exp"], tz=dt_timezone.utc)
    BlacklistedToken.objects.get_or_create(
        jti=payload["jti"],
        defaults={"token_type": str(payload.get("token_type", "")), "user": user, "expires_at": expires},
    )


class JWTAuth(HttpBearer):
    """Mengembalikan User dari database (bisa dibaca di `request.auth`) atau None -> 401."""

    def authenticate(self, request, token):
        try:
            payload = decode_token(token, token_type=TokenTypes.ACCESS, verify=True)
        except PyJWTError:
            return None
        if _is_revoked(payload):
            return None
        user = _active_user_from_claims(payload)
        if user is not None:
            request.user = user
            request.jwt_payload = payload  # dipakai /auth/logout untuk mencabut access token ini
        return user


def check_password_strength(password, user=None):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise HttpError(422, " ".join(exc.messages))


router = Router(tags=["Auth"])


@router.post("/register", response={201: UserOut}, auth=None, summary="Daftar akun baru (siswa)")
def register(request, data: RegisterIn):
    """Membuat akun biasa (bukan admin/staff). Aturan:
    - username 5-150 karakter, unik (tidak peka huruf besar/kecil)
    - password minimal 8 karakter, mengandung huruf dan angka, lolos validator Django
    - email valid dan unik
    """
    if User.objects.filter(username__iexact=data.username).exists():
        raise HttpError(409, "Username sudah dipakai")
    if User.objects.filter(email__iexact=data.email).exists():
        raise HttpError(409, "Email sudah terdaftar")
    candidate = User(username=data.username, email=data.email,
                     first_name=data.first_name, last_name=data.last_name)
    check_password_strength(data.password, candidate)
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=data.username, email=data.email, password=data.password,
                first_name=data.first_name, last_name=data.last_name,
            )
    except IntegrityError:
        raise HttpError(409, "Username sudah dipakai")
    return 201, user


@router.post("/sign-in", response=TokenOut, auth=None, summary="Login, dapatkan access & refresh token")
def sign_in(request, data: SignInIn):
    user = authenticate(request, username=data.username, password=data.password)
    if user is None:  # termasuk akun nonaktif
        raise HttpError(401, "Username atau password salah")
    user_logged_in.send(sender=user.__class__, request=request, user=user)
    access, _ = get_access_token_for_user(user)
    refresh, _ = get_refresh_token_for_user(user)
    return {"access": access, "refresh": refresh}


@router.post("/token-refresh", response=AccessOut, auth=None, summary="Tukar refresh token dengan access token baru")
def token_refresh(request, data: RefreshIn):
    try:
        payload = decode_token(data.refresh, token_type=TokenTypes.REFRESH, verify=True)
    except PyJWTError:
        raise HttpError(401, "Refresh token tidak valid atau sudah kedaluwarsa")
    user = _active_user_from_claims(payload)
    if user is None or _is_revoked(payload):
        raise HttpError(401, "Refresh token tidak valid atau sudah kedaluwarsa")
    access, _ = get_access_token_for_user(user)
    return {"access": access}


@router.post("/logout", response=MessageOut, summary="Logout: cabut access & refresh token")
def logout(request, data: RefreshIn):
    """Mencabut access token yang dipakai pada request ini DAN refresh token di body.
    Setelah itu keduanya ditolak (401) walau belum kedaluwarsa."""
    user = request.auth
    try:
        refresh = decode_token(data.refresh, token_type=TokenTypes.REFRESH, verify=True)
    except PyJWTError:
        raise HttpError(400, "Refresh token tidak valid atau sudah kedaluwarsa")
    if refresh.get("user_id") != user.id:
        raise HttpError(400, "Refresh token bukan milik Anda")
    _revoke(refresh, user)
    _revoke(request.jwt_payload, user)
    return {"detail": "Berhasil keluar. Access dan refresh token sudah dicabut."}


@router.get("/me", response=MeOut, summary="Profil & role user yang sedang login")
def me(request):
    return request.auth


@router.post("/change-password", response=MessageOut, summary="Ganti password sendiri")
def change_password(request, data: ChangePasswordIn):
    user = request.auth
    if not user.check_password(data.old_password):
        raise HttpError(400, "Password lama salah")
    check_password_strength(data.new_password, user)
    user.set_password(data.new_password)
    user.save(update_fields=["password"])
    return {"detail": "Password berhasil diubah"}
