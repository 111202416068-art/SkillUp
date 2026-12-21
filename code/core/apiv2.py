import time
from collections import defaultdict, deque
from typing import List, Optional
from django.shortcuts import get_object_or_404
from ninja import NinjaAPI, Schema
from ninja.errors import HttpError
from ninja_simple_jwt.auth.ninja_auth import HttpJwtAuth
from .models import Course, CourseMember, User

apiv2 = NinjaAPI(
    title="SimpleLMS API v2",
    version="2.0.0",
    urls_namespace="api_v2",
)
apiAuth = HttpJwtAuth()

# Throttling sederhana berbasis memori: maks 9 request sukses per 60 detik;
# request ke-10 dalam jendela waktu yang sama mengembalikan 429 "Too many requests."
THROTTLE_LIMIT = 9
THROTTLE_WINDOW_SECONDS = 60
_request_logs: dict[str, deque[float]] = defaultdict(deque)


def check_throttle(request) -> None:
    ident = str(getattr(request.user, "id", None) or request.META.get("REMOTE_ADDR", "anon"))
    now = time.monotonic()
    bucket = _request_logs[ident]
    while bucket and now - bucket[0] > THROTTLE_WINDOW_SECONDS:
        bucket.popleft()
    if len(bucket) >= THROTTLE_LIMIT:
        raise HttpError(429, "Too many requests.")
    bucket.append(now)


class TeacherOut(Schema):
    id: int
    username: str
    email: str


class CourseOut(Schema):
    id: int
    name: str
    description: str
    price: int
    image: Optional[str] = None
    teacher: TeacherOut

    @staticmethod
    def resolve_image(obj: Course) -> Optional[str]:
        return obj.image.url if obj.image else None


class CoursePagedOut(Schema):
    items: List[CourseOut]
    total: int
    per_page: int


@apiv2.get("/courses", auth=apiAuth, response=CoursePagedOut)
def list_courses(
    request,
    search: Optional[str] = None,
    price: Optional[int] = None,
    sort: Optional[str] = "id",
    skip: int = 0,
    limit: int = 5,
):
    check_throttle(request)
    get_object_or_404(User, pk=request.user.id)

    qs = Course.objects.select_related("teacher").all()

    if search:
        qs = qs.filter(name__icontains=search.replace("\x00", "").strip())

    if price is not None:
        qs = qs.filter(price=price)

    allowed_sorts = {
        "id": "id",
        "-id": "-id",
        "name": "name",
        "-name": "-name",
        "price": "price",
        "-price": "-price",
    }
    order_field = allowed_sorts.get(sort or "id", "id")
    qs = qs.order_by(order_field)

    total = qs.count()
    safe_skip = max(skip, 0)
    safe_limit = max(min(limit, 100), 1)
    items = list(qs[safe_skip : safe_skip + safe_limit])

    return {
        "items": items,
        "total": total,
        "per_page": safe_limit,
    }