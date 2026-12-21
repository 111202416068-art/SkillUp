"""Helper bersama untuk API v4: pagination dan penghapusan aman."""
from django.db.models.deletion import ProtectedError, RestrictedError
from ninja.errors import HttpError

DEFAULT_LIMIT = 10
MAX_LIMIT = 100
MAX_SKIP = 1_000_000_000  # OFFSET Postgres bertipe bigint; nilai di luar rentang -> error 500


def strip_nul(text):
    """Hapus karakter NUL dari parameter query/path (Postgres menolaknya)."""
    return text.replace("\x00", "") if isinstance(text, str) else text


def paginate(qs, skip=0, limit=DEFAULT_LIMIT, mapper=None):
    """Format kontrak bersama (sama dengan API v2): items, total, per_page.

    `qs` HARUS sudah di-order_by agar urutan halaman stabil.
    `mapper` (opsional) dipanggil sekali dengan list item halaman ini.
    """
    skip = min(max(skip, 0), MAX_SKIP)
    limit = max(min(limit, MAX_LIMIT), 1)
    total = qs.count()
    items = list(qs[skip: skip + limit])
    if mapper:
        items = mapper(items)
    return {"items": items, "total": total, "per_page": limit}


def delete_or_409(obj, message):
    """Hapus objek; jika masih dirujuk data lain (RESTRICT/PROTECT) balas 409, bukan 500."""
    try:
        obj.delete()
    except (RestrictedError, ProtectedError):
        raise HttpError(409, message)
