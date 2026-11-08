"""Tes kesesuaian dengan ketentuan praktikum (Materi 5-7) dan akun demo.

Jalankan:  python manage.py test core.test_compliance
"""
import json

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from .models import Certificate, Comment, Course, CourseContent, CourseMember


class StatistikTests(TestCase):
    def setUp(self):
        self.t = User.objects.create_user("guru", password="x")
        self.s1 = User.objects.create_user("s1", password="x")
        self.s2 = User.objects.create_user("s2", password="x")
        self.a = Course.objects.create(name="Alpha", price=10000, teacher=self.t)
        self.b = Course.objects.create(name="Beta", price=30000, teacher=self.t)
        CourseMember.objects.create(course_id=self.b, user_id=self.s1)
        CourseMember.objects.create(course_id=self.b, user_id=self.s2)
        CourseMember.objects.create(course_id=self.a, user_id=self.s1)

    def test_statistik_page_uses_database_not_hardcoded(self):
        html = self.client.get("/statistik/").content.decode()
        self.assertIn("Alpha", html)
        self.assertIn("Beta", html)
        self.assertNotIn("3 Kursus", html)           # angka palsu lama
        self.assertNotIn("/statistik/api/", html)    # tautan rusak lama
        ctx = self.client.get("/statistik/").context
        self.assertEqual(ctx["total_courses"], 2)
        self.assertEqual(ctx["total_students"], 2)

    def test_course_stat_json_contract(self):
        d = self.client.get("/course-stat/").json()
        for key in ("course_count", "courses", "stats", "cheapest", "expensive", "popular", "unpopular"):
            self.assertIn(key, d)
        self.assertEqual(d["course_count"], 2)
        self.assertEqual(d["stats"]["max_price"], 30000)
        self.assertEqual(d["stats"]["min_price"], 10000)
        self.assertEqual(d["cheapest"][0]["name"], "Alpha")
        self.assertEqual(d["popular"][0], {"id": self.b.id, "name": "Beta", "price": 30000, "member_count": 2})

    def test_statistik_api_page_reads_both_endpoints(self):
        html = self.client.get("/statistik-api/").content.decode()
        self.assertIn("fetch('/course-stat/'", html)
        self.assertIn("fetch('/user-stats/'", html)
        self.assertNotIn("PostgreSQL connected", html)   # JSON tiruan lama

    def test_user_stats_endpoint_ok(self):
        d = self.client.get("/user-stats/").json()
        self.assertIn("total_non_admin_users", d)
        self.assertIn("top_commenter", d)


class CrudEndpointTests(TestCase):
    """Rute update/delete dari Materi 6 ada, dan hanya staff yang boleh memakainya."""

    def setUp(self):
        self.staff = User.objects.create_user("staff", password="x", is_staff=True)
        self.victim = User.objects.create_user("korban", email="a@a.id", password="x")

    def test_anonymous_cannot_modify_or_delete(self):
        for url in (f"/update-user/{self.victim.id}/", f"/delete-user/{self.victim.id}/",
                    "/delete-courses/", f"/delete-users-except/{self.staff.id}/"):
            self.assertEqual(self.client.post(url, {"email": "x@x.id"}).status_code, 403, url)
        self.assertTrue(User.objects.filter(pk=self.victim.id).exists())

    def test_staff_can_update_and_delete(self):
        self.client.force_login(self.staff)
        r = self.client.post(f"/update-user/{self.victim.id}/", {"email": "baru@a.id"})
        self.assertEqual(r.status_code, 200)
        self.victim.refresh_from_db()
        self.assertEqual(self.victim.email, "baru@a.id")
        self.assertEqual(self.client.post(f"/delete-user/{self.victim.id}/").status_code, 200)
        self.assertFalse(User.objects.filter(pk=self.victim.id).exists())

    def test_delete_blocked_by_restrict_returns_409_not_500(self):
        teacher = User.objects.create_user("pengajar", password="x")
        Course.objects.create(name="C", teacher=teacher)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(f"/delete-user/{teacher.id}/").status_code, 409)
        self.assertEqual(self.client.post(f"/delete-users-except/{self.staff.id}/").status_code, 409)
        self.assertTrue(User.objects.filter(pk=teacher.id).exists())


class RegisterApiTests(TestCase):
    def post(self, **over):
        data = {"username": "usernya", "password": "abc12345", "email": "a@a.id", "first_name": "A", "last_name": "B"}
        data.update(over)
        return self.client.post("/api/v1/register/", data=json.dumps(data), content_type="application/json")

    def test_validation_rules_from_docstring(self):
        self.assertEqual(self.post(username="ab").status_code, 422)          # < 5 karakter
        self.assertEqual(self.post(password="abc").status_code, 422)         # < 8 karakter
        self.assertEqual(self.post(password="abcdefgh").status_code, 422)    # tanpa angka
        self.assertEqual(self.post(password="12345678").status_code, 422)    # tanpa huruf
        self.assertFalse(User.objects.exists())

    def test_valid_and_duplicate(self):
        self.assertEqual(self.post().status_code, 200)
        self.assertTrue(User.objects.filter(username="usernya").exists())
        self.assertEqual(self.post().status_code, 409)


class ModelValidationTests(TestCase):
    def test_negative_price_rejected_by_full_clean(self):
        from django.core.exceptions import ValidationError
        t = User.objects.create_user("g", password="x")
        with self.assertRaises(ValidationError):
            Course(name="X", price=-1, teacher=t).full_clean()


class DemoAccountsTests(TestCase):
    """Akun syella (pengajar) dan lita (siswa) dari `seed_demo` bisa login ke halamannya masing-masing."""

    def setUp(self):
        call_command("seed_demo", verbosity=0)

    def test_seed_is_idempotent(self):
        n_users, n_contents, n_courses = User.objects.count(), CourseContent.objects.count(), Course.objects.count()
        call_command("seed_demo", verbosity=0)
        self.assertEqual((n_users, n_contents, n_courses),
                         (User.objects.count(), CourseContent.objects.count(), Course.objects.count()))

    def test_syella_logs_in_as_teacher(self):
        r = self.client.post("/login/", {"username": "syella", "password": "syella123"})
        self.assertRedirects(r, "/dashboard/", fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/dashboard/"), "/pengajar/", fetch_redirect_response=False)
        page = self.client.get("/pengajar/")
        self.assertContains(page, "Pemrograman Web")
        self.assertContains(page, "Syella")  # nama tampil di navbar

    def test_lita_logs_in_as_student_and_earns_certificate(self):
        r = self.client.post("/login/", {"username": "lita", "password": "lita123"})
        self.assertRedirects(r, "/dashboard/", fetch_redirect_response=False)
        self.assertRedirects(self.client.get("/dashboard/"), "/siswa/", fetch_redirect_response=False)
        self.assertContains(self.client.get("/siswa/"), "Pemrograman Web")
        self.assertEqual(self.client.get("/pengajar/").status_code, 403)       # siswa tidak boleh masuk

        course = Course.objects.get(name="Pemrograman Web")
        for ct in CourseContent.objects.filter(course_id=course):
            self.client.post(f"/siswa/konten/{ct.id}/selesai/")
        r = self.client.post(f"/siswa/kursus/{course.id}/sertifikat/ambil/")
        cert = Certificate.objects.get()
        self.assertEqual(r["Location"], f"/sertifikat/{cert.number}/")
        pdf = self.client.get(f"/sertifikat/{cert.number}/pdf/")
        self.assertTrue(pdf.content.startswith(b"%PDF"))

    def test_wrong_password_rejected(self):
        r = self.client.post("/login/", {"username": "lita", "password": "salah"})
        self.assertEqual(r.status_code, 200)       # kembali ke form login
        self.assertContains(r, "Username atau password salah")
