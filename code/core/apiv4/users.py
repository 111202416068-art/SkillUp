"""Endpoint user. Admin: semua. User biasa: hanya dirinya sendiri."""
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.errors import HttpError

from . import permissions as perm
from .common import DEFAULT_LIMIT, delete_or_409, paginate
from .schemas import UserOut, UserPage, UserPatchIn

User = get_user_model()
router = Router(tags=["Users"])


@router.get("", response=UserPage, summary="Daftar user (admin)")
def list_users(request, skip: int = 0, limit: int = DEFAULT_LIMIT):
    perm.require_staff(request.auth)
    return paginate(User.objects.order_by("id"), skip, limit)


@router.get("/{user_id}", response=UserOut, summary="Detail user (diri sendiri atau admin)")
def get_user(request, user_id: int):
    perm.require_self_or_staff(request.auth, user_id)
    return get_object_or_404(User, pk=user_id)


@router.patch("/{user_id}", response=UserOut, summary="Ubah profil user (diri sendiri atau admin)")
def patch_user(request, user_id: int, data: UserPatchIn):
    actor = request.auth
    perm.require_self_or_staff(actor, user_id)
    user = get_object_or_404(User, pk=user_id)
    changes = data.dict(exclude_unset=True)

    if "is_active" in changes:
        perm.require_staff(actor)  # user biasa tidak boleh mengubah status aktif
        if user.id == actor.id and changes["is_active"] is False:
            raise HttpError(400, "Tidak bisa menonaktifkan akun sendiri")
    if changes.get("email") and User.objects.filter(email__iexact=changes["email"]).exclude(pk=user.pk).exists():
        raise HttpError(409, "Email sudah terdaftar")

    for field, value in changes.items():
        if value is not None:
            setattr(user, field, value)
    user.save()
    return user


@router.delete("/{user_id}", response={204: None}, summary="Hapus user (admin)")
def delete_user(request, user_id: int):
    perm.require_staff(request.auth)
    if user_id == request.auth.id:
        raise HttpError(400, "Tidak bisa menghapus akun sendiri")
    user = get_object_or_404(User, pk=user_id)
    delete_or_409(user, "User masih menjadi pengajar atau peserta kursus; nonaktifkan saja (is_active=false)")
    return 204, None
