"""Tes API v4 (auth, authorization, CRUD, progres, komentar).

Tes ini membuat pasangan key RSA sendiri, jadi tidak bergantung pada jwt-signing.pem.
Jalankan:  python manage.py test core.test_apiv4
"""
import json
import time
from datetime import timedelta

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from ninja_simple_jwt.jwt.key_retrieval import InMemoryJwtKeyPair

from core.models import BlacklistedToken, Comment, Course, CourseContent, CourseMember, ContentCompletion

BASE = "/api/v4"
PASSWORD = "Rahasia2026x"
FAST_HASH = ["django.contrib.auth.hashers.MD5PasswordHasher"]


def _make_keys():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption()).decode()
    public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                           serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return private, public


@override_settings(PASSWORD_HASHERS=FAST_HASH)
class ApiV4Base(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.private_pem, cls.public_pem = _make_keys()
        cls._jwt = override_settings(NINJA_SIMPLE_JWT={
            "JWT_PRIVATE_KEY": cls.private_pem, "JWT_PUBLIC_KEY": cls.public_pem,
            "JWT_ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
            "JWT_REFRESH_TOKEN_LIFETIME": timedelta(days=7),
        })
        cls._jwt.enable()
        InMemoryJwtKeyPair.clear()

    @classmethod
    def tearDownClass(cls):
        cls._jwt.disable()
        InMemoryJwtKeyPair.clear()
        super().tearDownClass()

    # ---------------------------------------------------------------- helpers
    def mkuser(self, username, **extra):
        return User.objects.create_user(username=username, password=PASSWORD,
                                        email=f"{username}@contoh.id", **extra)

    def call(self, method, path, data=None, token=None):
        kwargs = {"content_type": "application/json"}
        if data is not None:
            kwargs["data"] = json.dumps(data)
        if token:
            kwargs["HTTP_AUTHORIZATION"] = f"Bearer {token}"
        return getattr(self.client, method)(BASE + path, **kwargs)

    def login(self, username):
        r = self.call("post", "/auth/sign-in", {"username": username, "password": PASSWORD})
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()

    def tok(self, username):
        return self.login(username)["access"]

    def setUp(self):
        self.admin = self.mkuser("adminlms", is_staff=True)
        self.teacher = self.mkuser("pengajar1")
        self.teacher2 = self.mkuser("pengajar2")
        self.siswa = self.mkuser("siswa001")
        self.siswa2 = self.mkuser("siswa002")
        self.outsider = self.mkuser("orangluar")
        self.course = Course.objects.create(name="Pemrograman Web", description="d", price=50000, teacher=self.teacher)
        self.other_course = Course.objects.create(name="Basis Data", description="d", price=0, teacher=self.teacher2)
        self.bab = CourseContent.objects.create(name="Bab 1", course_id=self.course)
        self.sub = CourseContent.objects.create(name="Sub 1.1", course_id=self.course, parent_id=self.bab)
        self.member = CourseMember.objects.create(course_id=self.course, user_id=self.siswa, roles="std")


# =============================================================== AUTH
class AuthTests(ApiV4Base):
    def reg(self, **over):
        data = {"username": "userbaru1", "password": PASSWORD, "email": "baru@contoh.id",
                "first_name": "Baru", "last_name": "User"}
        data.update(over)
        return self.call("post", "/auth/register", data)

    def test_register_ok_hashes_password_and_is_not_staff(self):
        r = self.reg()
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertNotIn("password", body)
        self.assertFalse(body["is_staff"])
        user = User.objects.get(username="userbaru1")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_register_cannot_set_is_staff(self):
        r = self.reg(is_staff=True, is_superuser=True)
        self.assertEqual(r.status_code, 201)
        u = User.objects.get(username="userbaru1")
        self.assertFalse(u.is_staff or u.is_superuser)

    def test_register_duplicate_username_case_insensitive(self):
        self.assertEqual(self.reg().status_code, 201)
        self.assertEqual(self.reg(username="USERBARU1", email="lain@contoh.id").status_code, 409)

    def test_register_duplicate_email(self):
        self.assertEqual(self.reg(email="siswa001@contoh.id").status_code, 409)

    def test_register_validation(self):
        self.assertEqual(self.reg(username="abc").status_code, 422)            # username pendek
        self.assertEqual(self.reg(password="pendek1").status_code, 422)       # < 8
        self.assertEqual(self.reg(password="hurufsajaaa").status_code, 422)   # tanpa angka
        self.assertEqual(self.reg(password="12345678").status_code, 422)      # tanpa huruf
        self.assertEqual(self.reg(email="bukan-email").status_code, 422)
        self.assertEqual(self.call("post", "/auth/register", {"username": "userbaru1"}).status_code, 422)

    def test_register_common_password_rejected_by_django_validators(self):
        self.assertEqual(self.reg(password="password123").status_code, 422)

    def test_sign_in_ok_returns_both_tokens(self):
        data = self.login("siswa001")
        self.assertTrue(data["access"] and data["refresh"])
        self.assertEqual(data["token_type"], "bearer")

    def test_sign_in_wrong_password_and_unknown_user(self):
        r = self.call("post", "/auth/sign-in", {"username": "siswa001", "password": "salah12345"})
        self.assertEqual(r.status_code, 401)
        r = self.call("post", "/auth/sign-in", {"username": "tidakada", "password": PASSWORD})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.json()["detail"], "Username atau password salah")  # pesan sama: tidak membocorkan user

    def test_sign_in_inactive_user_rejected(self):
        User.objects.filter(pk=self.siswa.pk).update(is_active=False)
        r = self.call("post", "/auth/sign-in", {"username": "siswa001", "password": PASSWORD})
        self.assertEqual(r.status_code, 401)

    def test_me_requires_token(self):
        self.assertEqual(self.call("get", "/auth/me").status_code, 401)

    def test_me_ok_and_roles(self):
        me = self.call("get", "/auth/me", token=self.tok("pengajar1")).json()
        self.assertEqual(me["username"], "pengajar1")
        self.assertTrue(me["is_teacher"])
        self.assertFalse(me["is_staff"])
        me = self.call("get", "/auth/me", token=self.tok("siswa001")).json()
        self.assertFalse(me["is_teacher"])
        self.assertNotIn("password", me)

    def test_garbage_and_malformed_tokens_rejected(self):
        self.assertEqual(self.call("get", "/auth/me", token="bukan.jwt.valid").status_code, 401)
        r = self.client.get(BASE + "/auth/me", HTTP_AUTHORIZATION="Token abc")
        self.assertEqual(r.status_code, 401)

    def test_token_signed_with_other_key_rejected(self):
        other_private, _ = _make_keys()
        fake = jwt.encode({"user_id": self.admin.id, "jti": "x", "token_type": "access",
                           "exp": int(time.time()) + 600}, other_private, algorithm="RS256")
        self.assertEqual(self.call("get", "/auth/me", token=fake).status_code, 401)

    def test_expired_token_rejected(self):
        old = jwt.encode({"user_id": self.siswa.id, "jti": "x", "token_type": "access",
                          "exp": int(time.time()) - 3600}, self.private_pem, algorithm="RS256")
        self.assertEqual(self.call("get", "/auth/me", token=old).status_code, 401)

    def test_refresh_token_cannot_be_used_as_access(self):
        self.assertEqual(self.call("get", "/auth/me", token=self.login("siswa001")["refresh"]).status_code, 401)

    def test_access_token_cannot_be_used_to_refresh(self):
        r = self.call("post", "/auth/token-refresh", {"refresh": self.tok("siswa001")})
        self.assertEqual(r.status_code, 401)

    def test_refresh_flow(self):
        refresh = self.login("siswa001")["refresh"]
        r = self.call("post", "/auth/token-refresh", {"refresh": refresh})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.call("get", "/auth/me", token=r.json()["access"]).status_code, 200)
        self.assertEqual(self.call("post", "/auth/token-refresh", {"refresh": "ngawur"}).status_code, 401)

    def test_deactivated_user_loses_access_immediately(self):
        tokens = self.login("siswa001")
        self.assertEqual(self.call("get", "/auth/me", token=tokens["access"]).status_code, 200)
        User.objects.filter(pk=self.siswa.pk).update(is_active=False)
        self.assertEqual(self.call("get", "/auth/me", token=tokens["access"]).status_code, 401)
        self.assertEqual(self.call("post", "/auth/token-refresh", {"refresh": tokens["refresh"]}).status_code, 401)

    def test_revoked_staff_loses_admin_rights_immediately(self):
        token = self.tok("adminlms")
        self.assertEqual(self.call("get", "/users", token=token).status_code, 200)
        User.objects.filter(pk=self.admin.pk).update(is_staff=False)
        self.assertEqual(self.call("get", "/users", token=token).status_code, 403)

    def test_forged_staff_claim_is_ignored(self):
        forged = jwt.encode({"user_id": self.siswa.id, "is_staff": True, "jti": "x", "token_type": "access",
                             "exp": int(time.time()) + 600}, self.private_pem, algorithm="RS256")
        self.assertEqual(self.call("get", "/users", token=forged).status_code, 403)

    def test_change_password(self):
        t = self.tok("siswa001")
        self.assertEqual(self.call("post", "/auth/change-password",
                                   {"old_password": "salahlama1", "new_password": "BaruLagi2026"}, token=t).status_code, 400)
        self.assertEqual(self.call("post", "/auth/change-password",
                                   {"old_password": PASSWORD, "new_password": "pendek"}, token=t).status_code, 422)
        r = self.call("post", "/auth/change-password",
                      {"old_password": PASSWORD, "new_password": "BaruLagi2026"}, token=t)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(User.objects.get(pk=self.siswa.pk).check_password("BaruLagi2026"))
        self.assertEqual(self.call("post", "/auth/change-password",
                                   {"old_password": PASSWORD, "new_password": "BaruLagi2026"}).status_code, 401)


# ============================================================== USERS
class UserTests(ApiV4Base):
    def test_unauthenticated_everything_401(self):
        for method, path in [("get", "/users"), ("get", f"/users/{self.siswa.id}"),
                             ("patch", f"/users/{self.siswa.id}"), ("delete", f"/users/{self.siswa.id}"),
                             ("get", "/me/courses"), ("post", f"/courses/{self.course.id}/enroll"),
                             ("get", f"/courses/{self.course.id}/contents"),
                             ("get", f"/contents/{self.bab.id}"), ("post", f"/contents/{self.bab.id}/complete")]:
            self.assertEqual(self.call(method, path, {} if method in ("post", "patch") else None).status_code, 401, (method, path))

    def test_list_users_staff_only_and_paginated(self):
        self.assertEqual(self.call("get", "/users", token=self.tok("siswa001")).status_code, 403)
        self.assertEqual(self.call("get", "/users", token=self.tok("pengajar1")).status_code, 403)
        r = self.call("get", "/users?skip=0&limit=2", token=self.tok("adminlms")).json()
        self.assertEqual(len(r["items"]), 2)
        self.assertEqual(r["total"], 6)
        self.assertEqual(r["per_page"], 2)
        self.assertNotIn("password", json.dumps(r))

    def test_idor_user_detail(self):
        t = self.tok("siswa001")
        self.assertEqual(self.call("get", f"/users/{self.siswa.id}", token=t).status_code, 200)
        self.assertEqual(self.call("get", f"/users/{self.siswa2.id}", token=t).status_code, 403)
        self.assertEqual(self.call("get", f"/users/{self.siswa2.id}", token=self.tok("adminlms")).status_code, 200)
        self.assertEqual(self.call("get", "/users/99999", token=self.tok("adminlms")).status_code, 404)

    def test_patch_self_profile(self):
        t = self.tok("siswa001")
        r = self.call("patch", f"/users/{self.siswa.id}", {"first_name": "Budi", "email": "BUDI@contoh.id"}, token=t)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["first_name"], "Budi")
        self.assertEqual(r.json()["email"], "budi@contoh.id")

    def test_patch_cannot_touch_other_user(self):
        r = self.call("patch", f"/users/{self.siswa2.id}", {"first_name": "Hack"}, token=self.tok("siswa001"))
        self.assertEqual(r.status_code, 403)
        self.assertEqual(User.objects.get(pk=self.siswa2.pk).first_name, "")

    def test_privilege_escalation_is_impossible(self):
        t = self.tok("siswa001")
        r = self.call("patch", f"/users/{self.siswa.id}",
                      {"is_staff": True, "is_superuser": True, "first_name": "Budi"}, token=t)
        self.assertEqual(r.status_code, 200)  # field asing diabaikan
        u = User.objects.get(pk=self.siswa.pk)
        self.assertFalse(u.is_staff or u.is_superuser)
        self.assertEqual(u.first_name, "Budi")
        self.assertEqual(self.call("get", "/users", token=t).status_code, 403)

    def test_only_staff_can_change_is_active(self):
        r = self.call("patch", f"/users/{self.siswa.id}", {"is_active": False}, token=self.tok("siswa001"))
        self.assertEqual(r.status_code, 403)
        self.assertTrue(User.objects.get(pk=self.siswa.pk).is_active)
        r = self.call("patch", f"/users/{self.siswa.id}", {"is_active": False}, token=self.tok("adminlms"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.get(pk=self.siswa.pk).is_active)
        r = self.call("patch", f"/users/{self.admin.id}", {"is_active": False}, token=self.tok("adminlms"))
        self.assertEqual(r.status_code, 400)

    def test_patch_duplicate_email_409_and_invalid_422(self):
        t = self.tok("siswa001")
        self.assertEqual(self.call("patch", f"/users/{self.siswa.id}", {"email": "siswa002@contoh.id"}, token=t).status_code, 409)
        self.assertEqual(self.call("patch", f"/users/{self.siswa.id}", {"email": "rusak"}, token=t).status_code, 422)

    def test_delete_user_rules(self):
        self.assertEqual(self.call("delete", f"/users/{self.outsider.id}", token=self.tok("siswa001")).status_code, 403)
        admin_t = self.tok("adminlms")
        self.assertEqual(self.call("delete", f"/users/{self.admin.id}", token=admin_t).status_code, 400)
        # pengajar & peserta kursus -> 409 (bukan 500)
        self.assertEqual(self.call("delete", f"/users/{self.teacher.id}", token=admin_t).status_code, 409)
        self.assertEqual(self.call("delete", f"/users/{self.siswa.id}", token=admin_t).status_code, 409)
        self.assertEqual(self.call("delete", f"/users/{self.outsider.id}", token=admin_t).status_code, 204)
        self.assertFalse(User.objects.filter(pk=self.outsider.pk).exists())
        self.assertEqual(self.call("delete", "/users/99999", token=admin_t).status_code, 404)


# ============================================================ COURSES
class CourseTests(ApiV4Base):
    def test_catalog_is_public_with_pagination_search_sort(self):
        r = self.call("get", "/courses")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["total"], 2)
        self.assertEqual(self.call("get", "/courses?search=basis").json()["total"], 1)
        names = [c["name"] for c in self.call("get", "/courses?sort=-name").json()["items"]]
        self.assertEqual(names, sorted(names, reverse=True))
        self.assertEqual(self.call("get", "/courses?limit=1").json()["per_page"], 1)
        self.assertEqual(self.call("get", "/courses?limit=100000").json()["per_page"], 100)  # dibatasi
        self.assertEqual(self.call("get", "/courses?sort=password").status_code, 200)        # sort asing diabaikan
        self.assertEqual(self.call("get", f"/courses/{self.course.id}").status_code, 200)
        self.assertEqual(self.call("get", "/courses/99999").status_code, 404)

    def test_create_course_requires_teacher_or_staff(self):
        body = {"name": "Kursus Baru", "description": "x", "price": 1000}
        self.assertEqual(self.call("post", "/courses", body).status_code, 401)
        self.assertEqual(self.call("post", "/courses", body, token=self.tok("siswa001")).status_code, 403)
        r = self.call("post", "/courses", body, token=self.tok("pengajar1"))
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["teacher"]["id"], self.teacher.id)

    def test_teacher_cannot_create_course_for_someone_else(self):
        body = {"name": "Kursus Baru", "teacher_id": self.teacher2.id}
        self.assertEqual(self.call("post", "/courses", body, token=self.tok("pengajar1")).status_code, 403)
        r = self.call("post", "/courses", body, token=self.tok("adminlms"))
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["teacher"]["id"], self.teacher2.id)
        body["teacher_id"] = 99999
        self.assertEqual(self.call("post", "/courses", body, token=self.tok("adminlms")).status_code, 422)

    def test_course_validation(self):
        t = self.tok("pengajar1")
        self.assertEqual(self.call("post", "/courses", {"name": ""}, token=t).status_code, 422)
        self.assertEqual(self.call("post", "/courses", {"name": "   "}, token=t).status_code, 422)
        self.assertEqual(self.call("post", "/courses", {"name": "A", "price": -5}, token=t).status_code, 422)
        self.assertEqual(self.call("post", "/courses", {"price": 5}, token=t).status_code, 422)

    def test_update_course_ownership(self):
        body = {"name": "Nama Baru", "description": "d", "price": 1}
        self.assertEqual(self.call("put", f"/courses/{self.course.id}", body, token=self.tok("siswa001")).status_code, 403)
        self.assertEqual(self.call("put", f"/courses/{self.course.id}", body, token=self.tok("pengajar2")).status_code, 403)
        self.assertEqual(self.call("put", f"/courses/{self.course.id}", body, token=self.tok("pengajar1")).status_code, 200)
        self.assertEqual(Course.objects.get(pk=self.course.id).name, "Nama Baru")
        self.assertEqual(self.call("put", f"/courses/{self.course.id}", body, token=self.tok("adminlms")).status_code, 200)
        self.assertEqual(self.call("put", "/courses/99999", body, token=self.tok("adminlms")).status_code, 404)

    def test_delete_course(self):
        self.assertEqual(self.call("delete", f"/courses/{self.course.id}", token=self.tok("pengajar2")).status_code, 403)
        self.assertEqual(self.call("delete", f"/courses/{self.course.id}", token=self.tok("pengajar1")).status_code, 409)  # ada materi/peserta
        self.assertEqual(self.call("delete", f"/courses/{self.other_course.id}", token=self.tok("pengajar1")).status_code, 403)
        self.assertEqual(self.call("delete", f"/courses/{self.other_course.id}", token=self.tok("pengajar2")).status_code, 204)
        self.assertFalse(Course.objects.filter(pk=self.other_course.id).exists())


# ============================================================ CONTENTS
class ContentTests(ApiV4Base):
    def test_list_contents_access(self):
        path = f"/courses/{self.course.id}/contents"
        self.assertEqual(self.call("get", path, token=self.tok("orangluar")).status_code, 403)    # bukan peserta
        self.assertEqual(self.call("get", path, token=self.tok("siswa002")).status_code, 403)
        self.assertEqual(self.call("get", path, token=self.tok("pengajar2")).status_code, 403)    # pengajar kursus lain
        for who in ("siswa001", "pengajar1", "adminlms"):
            r = self.call("get", path, token=self.tok(who))
            self.assertEqual(r.status_code, 200, who)
            self.assertEqual(len(r.json()), 2)
        self.assertEqual(self.call("get", "/courses/99999/contents", token=self.tok("adminlms")).status_code, 404)

    def test_content_detail_idor(self):
        self.assertEqual(self.call("get", f"/contents/{self.bab.id}", token=self.tok("siswa001")).status_code, 200)
        self.assertEqual(self.call("get", f"/contents/{self.bab.id}", token=self.tok("siswa002")).status_code, 403)

    def test_create_update_delete_content(self):
        base = f"/courses/{self.course.id}/contents"
        body = {"name": "Bab 2", "description": "isi", "video_url": "https://youtu.be/abc"}
        self.assertEqual(self.call("post", base, body, token=self.tok("siswa001")).status_code, 403)
        self.assertEqual(self.call("post", base, body, token=self.tok("pengajar2")).status_code, 403)
        r = self.call("post", base, body, token=self.tok("pengajar1"))
        self.assertEqual(r.status_code, 201, r.content)
        cid = r.json()["id"]
        self.assertEqual(r.json()["course_id"], self.course.id)
        r = self.call("put", f"/contents/{cid}", {"name": "Bab 2 revisi", "parent_id": self.bab.id}, token=self.tok("pengajar1"))
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["parent_id"], self.bab.id)
        self.assertEqual(self.call("put", f"/contents/{cid}", {"name": "x"}, token=self.tok("siswa001")).status_code, 403)
        self.assertEqual(self.call("delete", f"/contents/{cid}", token=self.tok("siswa001")).status_code, 403)
        self.assertEqual(self.call("delete", f"/contents/{cid}", token=self.tok("pengajar1")).status_code, 204)

    def test_content_validation(self):
        base = f"/courses/{self.course.id}/contents"
        t = self.tok("pengajar1")
        self.assertEqual(self.call("post", base, {"name": ""}, token=t).status_code, 422)
        self.assertEqual(self.call("post", base, {"name": "A", "video_url": "javascript:alert(1)"}, token=t).status_code, 422)
        foreign = CourseContent.objects.create(name="Asing", course_id=self.other_course)
        self.assertEqual(self.call("post", base, {"name": "A", "parent_id": foreign.id}, token=t).status_code, 422)
        self.assertEqual(self.call("post", base, {"name": "A", "parent_id": 99999}, token=t).status_code, 422)

    def test_parent_cannot_be_self_or_descendant(self):
        t = self.tok("pengajar1")
        r = self.call("put", f"/contents/{self.bab.id}", {"name": "Bab 1", "parent_id": self.bab.id}, token=t)
        self.assertEqual(r.status_code, 422)
        r = self.call("put", f"/contents/{self.bab.id}", {"name": "Bab 1", "parent_id": self.sub.id}, token=t)  # siklus
        self.assertEqual(r.status_code, 422)

    def test_delete_content_with_children_is_409(self):
        t = self.tok("pengajar1")
        self.assertEqual(self.call("delete", f"/contents/{self.bab.id}", token=t).status_code, 409)
        self.assertEqual(self.call("delete", f"/contents/{self.sub.id}", token=t).status_code, 204)
        self.assertEqual(self.call("delete", f"/contents/{self.bab.id}", token=t).status_code, 204)


# ============================================================ ENROLLMENT
class EnrollmentTests(ApiV4Base):
    def test_enroll_flow(self):
        path = f"/courses/{self.other_course.id}/enroll"
        self.assertEqual(self.call("post", path).status_code, 401)
        r = self.call("post", path, token=self.tok("siswa001"))
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["roles"], "std")
        self.assertEqual(r.json()["total_contents"], 0)
        self.assertEqual(self.call("post", path, token=self.tok("siswa001")).status_code, 409)
        self.assertEqual(CourseMember.objects.filter(user_id=self.siswa, course_id=self.other_course).count(), 1)
        self.assertEqual(self.call("post", "/courses/99999/enroll", token=self.tok("siswa001")).status_code, 404)

    def test_teacher_cannot_enroll_in_own_course(self):
        r = self.call("post", f"/courses/{self.course.id}/enroll", token=self.tok("pengajar1"))
        self.assertEqual(r.status_code, 403)

    def test_enroll_forces_student_role(self):
        r = self.call("post", f"/courses/{self.other_course.id}/enroll", {"roles": "ast"}, token=self.tok("siswa002"))
        self.assertEqual(r.json()["roles"], "std")

    def test_my_courses_shows_progress(self):
        ContentCompletion.objects.create(member=self.member, content=self.bab)
        r = self.call("get", "/me/courses", token=self.tok("siswa001")).json()
        self.assertEqual(r["total"], 1)
        item = r["items"][0]
        self.assertEqual((item["total_contents"], item["completed_contents"], item["percent"]), (2, 1, 50))
        self.assertFalse(item["complete"])
        self.assertEqual(self.call("get", "/me/courses", token=self.tok("siswa002")).json()["total"], 0)

    def test_course_members_owner_only(self):
        path = f"/courses/{self.course.id}/members"
        self.assertEqual(self.call("get", path, token=self.tok("siswa001")).status_code, 403)
        self.assertEqual(self.call("get", path, token=self.tok("pengajar2")).status_code, 403)
        self.assertEqual(self.call("get", path, token=self.tok("pengajar1")).json()["total"], 1)
        self.assertEqual(self.call("get", path, token=self.tok("adminlms")).status_code, 200)


# ================================================== PROGRES & KOMENTAR
class ProgressCommentTests(ApiV4Base):
    def test_complete_and_uncomplete(self):
        t = self.tok("siswa001")
        r = self.call("post", f"/contents/{self.bab.id}/complete", token=t)
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["percent"], 50)
        again = self.call("post", f"/contents/{self.bab.id}/complete", token=t).json()
        self.assertEqual(again["completed_contents"], 1)                      # idempoten
        r = self.call("post", f"/contents/{self.sub.id}/complete", token=t).json()
        self.assertTrue(r["complete"])
        self.assertEqual(r["percent"], 100)
        r = self.call("delete", f"/contents/{self.sub.id}/complete", token=t).json()
        self.assertFalse(r["complete"])
        prog = self.call("get", f"/courses/{self.course.id}/progress", token=t).json()
        self.assertEqual(prog["completed_content_ids"], [self.bab.id])

    def test_complete_requires_enrolled_student(self):
        for who in ("siswa002", "pengajar1", "adminlms"):
            r = self.call("post", f"/contents/{self.bab.id}/complete", token=self.tok(who))
            self.assertEqual(r.status_code, 403, who)
        CourseMember.objects.filter(pk=self.member.pk).update(roles="ast")
        self.assertEqual(self.call("post", f"/contents/{self.bab.id}/complete", token=self.tok("siswa001")).status_code, 403)

    def test_progress_endpoint_access(self):
        self.assertEqual(self.call("get", f"/courses/{self.course.id}/progress", token=self.tok("siswa002")).status_code, 403)
        self.assertEqual(self.call("get", "/courses/99999/progress", token=self.tok("siswa001")).status_code, 404)

    def test_comment_flow(self):
        path = f"/contents/{self.bab.id}/comments"
        r = self.call("post", path, {"comment": "  Mantap!  "}, token=self.tok("siswa001"))
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["comment"], "Mantap!")
        self.assertEqual(r.json()["user"]["username"], "siswa001")
        cid = r.json()["id"]
        self.assertEqual(self.call("post", path, {"comment": "halo"}, token=self.tok("siswa002")).status_code, 403)
        self.assertEqual(self.call("post", path, {"comment": "halo"}).status_code, 401)
        self.assertEqual(self.call("post", path, {"comment": "   "}, token=self.tok("siswa001")).status_code, 422)
        self.assertEqual(self.call("post", path, {"comment": "x" * 2001}, token=self.tok("siswa001")).status_code, 422)
        self.assertEqual(self.call("post", path, {}, token=self.tok("siswa001")).status_code, 422)
        lst = self.call("get", path, token=self.tok("pengajar1")).json()
        self.assertEqual(lst["total"], 1)
        self.assertEqual(self.call("get", path, token=self.tok("siswa002")).status_code, 403)
        self.assertEqual(self.call("get", path, token=self.tok("pengajar2")).status_code, 403)
        self.assertTrue(Comment.objects.filter(pk=cid, member_id=self.member).exists())

    def test_delete_comment_permissions(self):
        other_member = CourseMember.objects.create(course_id=self.course, user_id=self.siswa2, roles="std")
        c1 = Comment.objects.create(content_id=self.bab, member_id=self.member, comment="a")
        c2 = Comment.objects.create(content_id=self.bab, member_id=self.member, comment="b")
        c3 = Comment.objects.create(content_id=self.bab, member_id=self.member, comment="c")
        self.assertEqual(self.call("delete", f"/comments/{c1.id}", token=self.tok("siswa002")).status_code, 403)
        self.assertEqual(self.call("delete", f"/comments/{c1.id}", token=self.tok("pengajar2")).status_code, 403)
        self.assertEqual(self.call("delete", f"/comments/{c1.id}", token=self.tok("siswa001")).status_code, 204)  # penulis
        self.assertEqual(self.call("delete", f"/comments/{c2.id}", token=self.tok("pengajar1")).status_code, 204)  # pemilik kursus
        self.assertEqual(self.call("delete", f"/comments/{c3.id}", token=self.tok("adminlms")).status_code, 204)  # admin
        self.assertEqual(Comment.objects.count(), 0)
        self.assertEqual(self.call("delete", "/comments/99999", token=self.tok("adminlms")).status_code, 404)
        self.assertTrue(other_member.pk)


# ================================================================ LOGOUT
class LogoutTests(ApiV4Base):
    def test_tokens_have_jti_and_exp(self):
        t = self.login("siswa001")
        for key in ("access", "refresh"):
            payload = jwt.decode(t[key], options={"verify_signature": False})
            self.assertTrue(payload["jti"])
            self.assertGreater(payload["exp"], time.time())

    def test_logout_revokes_access_and_refresh(self):
        t = self.login("siswa001")
        self.assertEqual(self.call("get", "/auth/me", token=t["access"]).status_code, 200)
        r = self.call("post", "/auth/logout", {"refresh": t["refresh"]}, token=t["access"])
        self.assertEqual(r.status_code, 200, r.content)
        # keduanya langsung tidak berlaku walau belum kedaluwarsa
        self.assertEqual(self.call("get", "/auth/me", token=t["access"]).status_code, 401)
        self.assertEqual(self.call("post", "/auth/token-refresh", {"refresh": t["refresh"]}).status_code, 401)
        self.assertEqual(BlacklistedToken.objects.filter(user=self.siswa).count(), 2)

    def test_logout_only_affects_that_session(self):
        a, b = self.login("siswa001"), self.login("siswa001")  # dua perangkat
        self.call("post", "/auth/logout", {"refresh": a["refresh"]}, token=a["access"])
        self.assertEqual(self.call("get", "/auth/me", token=b["access"]).status_code, 200)
        self.assertEqual(self.call("post", "/auth/token-refresh", {"refresh": b["refresh"]}).status_code, 200)

    def test_logout_requires_login_and_valid_own_refresh(self):
        t, other = self.login("siswa001"), self.login("siswa002")
        self.assertEqual(self.call("post", "/auth/logout", {"refresh": t["refresh"]}).status_code, 401)
        self.assertEqual(self.call("post", "/auth/logout", {"refresh": "ngawur"}, token=t["access"]).status_code, 400)
        self.assertEqual(self.call("post", "/auth/logout", {"refresh": other["refresh"]}, token=t["access"]).status_code, 400)
        self.assertEqual(self.call("post", "/auth/logout", {"refresh": t["access"]}, token=t["access"]).status_code, 400)
        self.assertEqual(self.call("post", "/auth/logout", {}, token=t["access"]).status_code, 422)
        self.assertEqual(self.call("get", "/auth/me", token=t["access"]).status_code, 200)  # gagal logout tidak mencabut apa pun
        self.assertEqual(BlacklistedToken.objects.count(), 0)

    def test_second_logout_with_same_token_is_rejected(self):
        t = self.login("siswa001")
        self.call("post", "/auth/logout", {"refresh": t["refresh"]}, token=t["access"])
        self.assertEqual(self.call("post", "/auth/logout", {"refresh": t["refresh"]}, token=t["access"]).status_code, 401)

    def test_purge_command_removes_only_expired_rows(self):
        from django.core.management import call_command
        from django.utils import timezone
        BlacklistedToken.objects.create(jti="a" * 32, token_type="access", user=self.siswa,
                                        expires_at=timezone.now() - timedelta(hours=1))
        BlacklistedToken.objects.create(jti="b" * 32, token_type="access", user=self.siswa,
                                        expires_at=timezone.now() + timedelta(hours=1))
        call_command("purge_revoked_tokens", stdout=BytesIOText())
        self.assertEqual(list(BlacklistedToken.objects.values_list("jti", flat=True)), ["b" * 32])

    def test_make_expired_token_command_produces_rejected_token(self):
        from django.core.management import call_command
        out = BytesIOText()
        with override_settings(DEBUG=True):  # test runner memaksa DEBUG=False; perintah ini hanya untuk development
            call_command("make_expired_token", "siswa001", stdout=out)
        token = out.getvalue().strip()
        self.assertEqual(self.call("get", "/auth/me", token=token).status_code, 401)
        self.assertEqual(jwt.decode(token, options={"verify_signature": False})["user_id"], self.siswa.id)


    def test_make_expired_token_refuses_outside_debug(self):
        from django.core.management import call_command
        from django.core.management.base import CommandError
        with self.assertRaises(CommandError):
            call_command("make_expired_token", "siswa001", stdout=BytesIOText())


class BytesIOText:
    """Penampung stdout sederhana untuk call_command."""
    def __init__(self): self.parts = []
    def write(self, s): self.parts.append(s)
    def flush(self): pass
    def getvalue(self): return "".join(self.parts)
