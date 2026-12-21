"""API final SkillUp (v4). Semua endpoint wajib login kecuali yang diberi auth=None."""
from ninja import NinjaAPI

from . import auth, certificates, courses, learning, users
from .auth import JWTAuth

apiv4 = NinjaAPI(
    title="SkillUp LMS API",
    version="4.0.0",
    urls_namespace="apiv4",
    auth=JWTAuth(),  # aman secara default: endpoint publik harus menulis auth=None secara eksplisit
    description=(
        "REST API SkillUp. Alur: POST /auth/register -> POST /auth/sign-in -> "
        "kirim header `Authorization: Bearer <access>`. Access token 15 menit; "
        "perpanjang dengan POST /auth/token-refresh."
    ),
)

apiv4.add_router("/auth", auth.router)
apiv4.add_router("/users", users.router)
apiv4.add_router("/courses", courses.router)
apiv4.add_router("", learning.router)
apiv4.add_router("", certificates.router)
