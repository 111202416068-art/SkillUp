"""Input ekstrem yang tidak boleh menghasilkan error 500 (khususnya di PostgreSQL).

Beberapa kasus (angka di luar rentang integer, karakter NUL) lolos di SQLite tetapi meledak di PostgreSQL,
jadi tes ini penting dijalankan juga di PostgreSQL.
"""
import json

from django.conf import settings
from django.test import override_settings

from core.models import Course
from core.test_apiv4 import ApiV4Base

HUGE = "99999999999999999999999"
# Silk (profiler, hanya ada saat DEBUG) sendiri crash bila path mengandung NUL; itu bukan kode API,
# dan di production Silk tidak terpasang. Jadi dimatikan di tes ini agar yang diuji hanya API kita.
NO_SILK = [m for m in settings.MIDDLEWARE if "silk" not in m]


@override_settings(MIDDLEWARE=NO_SILK)
class EdgeInputTests(ApiV4Base):
    def ok(self, response, *allowed):
        self.assertIn(response.status_code, allowed, response.content[:300])
        self.assertLess(response.status_code, 500)

    def test_huge_price_is_rejected_not_500(self):
        t = self.tok("pengajar1")
        self.ok(self.call("post", "/courses", {"name": "X", "price": 99999999999}, token=t), 422)
        self.ok(self.call("post", "/courses", {"name": "X", "price": 2147483648}, token=t), 422)
        self.ok(self.call("post", "/courses", {"name": "X", "price": 1000000000}, token=t), 201)

    def test_huge_ids_are_404_not_500(self):
        t = self.tok("adminlms")
        for method, path in [("get", f"/courses/{HUGE}"), ("get", f"/users/{HUGE}"), ("get", f"/contents/{HUGE}"),
                             ("delete", f"/comments/{HUGE}"), ("get", f"/courses/{HUGE}/contents"),
                             ("post", f"/courses/{HUGE}/enroll"), ("get", f"/courses/{HUGE}/progress")]:
            self.ok(self.call(method, path, token=t), 404, 422)

    def test_huge_pagination_offset(self):
        self.ok(self.call("get", f"/courses?skip={HUGE}"), 200, 422)
        self.ok(self.call("get", f"/courses?limit={HUGE}"), 200, 422)
        self.ok(self.call("get", "/courses?skip=-5&limit=-5"), 200)
        r = self.call("get", "/courses?skip=9000000000000")
        self.ok(r, 200)
        self.assertEqual(r.json()["items"], [])

    def test_nul_character_in_query_and_path(self):
        self.ok(self.call("get", "/courses?search=%00abc"), 200)
        self.ok(self.call("get", "/certificates/verify/AB%00CD"), 404)
        self.ok(self.call("get", "/certificates/AB%00CD", token=self.tok("adminlms")), 404)
        self.ok(self.client.get("/verifikasi/AB%00CD/"), 404)

    def test_nul_character_in_json_bodies(self):
        nul = "abc\u0000def"
        t = self.tok("pengajar1")
        s = self.tok("siswa001")
        self.ok(self.call("post", "/auth/register", {"username": "nulluser1", "password": "Rahasia2026x", "email": "n@contoh.id", "first_name": nul}), 422)
        self.ok(self.call("post", "/auth/sign-in", {"username": nul, "password": "x"}), 401, 422)
        self.ok(self.call("post", "/courses", {"name": nul}, token=t), 422)
        self.ok(self.call("post", "/courses", {"name": "ok", "description": nul}, token=t), 422)
        self.ok(self.call("post", f"/courses/{self.course.id}/contents", {"name": nul}, token=t), 422)
        self.ok(self.call("post", f"/contents/{self.bab.id}/comments", {"comment": nul}, token=s), 422)
        self.ok(self.call("patch", f"/users/{self.siswa.id}", {"first_name": nul}, token=s), 422)

    def test_malformed_json_and_wrong_types(self):
        t = self.tok("pengajar1")
        r = self.client.post("/api/v4/courses", data="{bukan json", content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {t}")
        self.ok(r, 400, 422)
        self.ok(self.call("post", "/courses", {"name": ["x"], "price": "abc"}, token=t), 422)
        self.ok(self.call("get", "/courses/abc"), 422, 404)
        self.ok(self.call("post", "/courses", [1, 2, 3], token=t), 422)

    def test_oversized_text_fields(self):
        t = self.tok("pengajar1")
        self.ok(self.call("post", "/courses", {"name": "N" * 101}, token=t), 422)
        self.ok(self.call("post", "/courses", {"name": "ok", "description": "d" * 20001}, token=t), 422)
        self.ok(self.call("post", f"/courses/{self.course.id}/contents", {"name": "C" * 201}, token=t), 422)
        self.ok(self.call("post", f"/courses/{self.course.id}/contents", {"name": "ok", "description": "d" * 20001}, token=t), 422)

    def test_unicode_and_emoji_are_fine(self):
        t = self.tok("pengajar1")
        r = self.call("post", "/courses", {"name": "Kursus 日本語 émoji 🚀", "description": "Deskripsi ✓"}, token=t)
        self.ok(r, 201)
        self.assertTrue(Course.objects.filter(name="Kursus 日本語 émoji 🚀").exists())
        self.assertEqual(json.loads(self.call("get", "/courses?search=🚀").content)["total"], 1)
