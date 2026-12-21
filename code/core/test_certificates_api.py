"""Tes sertifikat (API v4 + integrasi portal) dan penutupan kebocoran /api/v1/users.

Jalankan:  python manage.py test core.test_certificates_api
"""
import re
import shutil
import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from core.models import Certificate, ContentCompletion, Course, CourseContent, CourseMember
from core.test_apiv4 import ApiV4Base, PASSWORD

NUMBER_RE = re.compile(r"^SKILLUP-\d{4}-C\d{3}-M\d{5}-[A-Z2-9]{8}$")


class CertificateBase(ApiV4Base):
    def finish_course(self, member=None):
        member = member or self.member
        for content in CourseContent.objects.filter(course_id=member.course_id):
            ContentCompletion.objects.get_or_create(member=member, content=content)

    def claim(self, who="siswa001", course=None):
        return self.call("post", f"/courses/{(course or self.course).id}/certificate", token=self.tok(who))

    def issue(self):
        self.finish_course()
        r = self.claim()
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()["number"]


class ClaimTests(CertificateBase):
    def test_cannot_claim_before_completion(self):
        ContentCompletion.objects.create(member=self.member, content=self.bab)  # baru 1 dari 2
        r = self.claim()
        self.assertEqual(r.status_code, 403)
        self.assertIn("1 dari 2", r.json()["detail"])
        self.assertEqual(Certificate.objects.count(), 0)

    def test_claim_after_completion(self):
        self.finish_course()
        r = self.claim()
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertRegex(body["number"], NUMBER_RE)
        self.assertEqual(body["status"], "active")
        self.assertEqual(body["course_name"], "Pemrograman Web")
        self.assertTrue(body["verify_url"].endswith(f"/verifikasi/{body['number']}/"))
        self.assertEqual(Certificate.objects.get().member, self.member)

    def test_no_duplicate_certificate(self):
        self.finish_course()
        self.assertEqual(self.claim().status_code, 201)
        self.assertEqual(self.claim().status_code, 409)
        self.assertEqual(Certificate.objects.count(), 1)

    def test_only_enrolled_students_can_claim(self):
        self.finish_course()
        self.assertEqual(self.claim("siswa002").status_code, 403)              # tidak terdaftar
        self.assertEqual(self.claim("pengajar1").status_code, 403)             # pengajar
        self.assertEqual(self.call("post", f"/courses/{self.course.id}/certificate").status_code, 401)
        self.assertEqual(self.call("post", "/courses/99999/certificate", token=self.tok("siswa001")).status_code, 404)
        CourseMember.objects.filter(pk=self.member.pk).update(roles="ast")
        self.assertEqual(self.claim().status_code, 403)                        # asisten bukan siswa
        self.assertEqual(Certificate.objects.count(), 0)

    def test_course_without_content_gives_no_certificate(self):
        CourseMember.objects.create(course_id=self.other_course, user_id=self.siswa, roles="std")
        self.assertEqual(self.claim(course=self.other_course).status_code, 403)

    def test_number_is_random_and_unguessable(self):
        a, b = Certificate.make_number(self.member), Certificate.make_number(self.member)
        self.assertNotEqual(a, b)
        self.assertRegex(a, NUMBER_RE)

    def test_cannot_unmark_completion_after_certificate(self):
        number = self.issue()
        r = self.call("delete", f"/contents/{self.sub.id}/complete", token=self.tok("siswa001"))
        self.assertEqual(r.status_code, 409)
        self.assertEqual(ContentCompletion.objects.filter(member=self.member).count(), 2)
        self.assertTrue(number)

    def test_portal_toggle_also_blocked_after_certificate(self):
        self.issue()
        self.client.login(username="siswa001", password=PASSWORD)
        self.client.post(reverse("toggle_complete", args=[self.sub.id]))
        self.assertEqual(ContentCompletion.objects.filter(member=self.member).count(), 2)


class AccessTests(CertificateBase):
    def test_my_certificates(self):
        number = self.issue()
        r = self.call("get", "/me/certificates", token=self.tok("siswa001")).json()
        self.assertEqual(r["total"], 1)
        self.assertEqual(r["items"][0]["number"], number)
        self.assertEqual(self.call("get", "/me/certificates", token=self.tok("siswa002")).json()["total"], 0)
        self.assertEqual(self.call("get", "/me/certificates").status_code, 401)

    def test_detail_access_rules(self):
        number = self.issue()
        path = f"/certificates/{number}"
        self.assertEqual(self.call("get", path).status_code, 401)
        for who, code in [("siswa001", 200), ("pengajar1", 200), ("adminlms", 200),
                          ("siswa002", 403), ("pengajar2", 403), ("orangluar", 403)]:
            self.assertEqual(self.call("get", path, token=self.tok(who)).status_code, code, who)
        self.assertEqual(self.call("get", "/certificates/TIDAK-ADA", token=self.tok("adminlms")).status_code, 404)

    def test_pdf_download(self):
        number = self.issue()
        path = f"/certificates/{number}/pdf"
        self.assertEqual(self.call("get", path).status_code, 401)
        self.assertEqual(self.call("get", path, token=self.tok("siswa002")).status_code, 403)
        self.assertEqual(self.call("get", path, token=self.tok("pengajar2")).status_code, 403)
        r = self.call("get", path, token=self.tok("siswa001"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertIn(number, r["Content-Disposition"])
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.assertGreater(len(r.content), 2000)
        self.assertEqual(self.call("get", path, token=self.tok("pengajar1")).status_code, 200)

    def test_signature_is_embedded_in_pdf(self):
        number = self.issue()
        tmp = tempfile.mkdtemp()
        try:
            with override_settings(MEDIA_ROOT=tmp):
                before = self.call("get", f"/certificates/{number}/pdf", token=self.tok("siswa001")).content
                buf = BytesIO()
                Image.new("RGBA", (300, 100), (10, 20, 120, 255)).save(buf, "PNG")
                self.course.signature.save("ttd.png", SimpleUploadedFile("ttd.png", buf.getvalue()), save=True)
                after = self.call("get", f"/certificates/{number}/pdf", token=self.tok("siswa001")).content
            self.assertGreater(after.count(b"/Subtype /Image"), before.count(b"/Subtype /Image"))  # gambar tanda tangan ikut tertanam
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_missing_signature_file_does_not_break_pdf(self):
        number = self.issue()
        Course.objects.filter(pk=self.course.pk).update(signature="signatures/tidak-ada.png")
        r = self.call("get", f"/certificates/{number}/pdf", token=self.tok("siswa001"))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"%PDF"))


class VerifyAndRevokeTests(CertificateBase):
    def test_public_verification_valid(self):
        number = self.issue()
        r = self.call("get", f"/certificates/verify/{number}")  # tanpa token
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertTrue(body["valid"])
        self.assertEqual(body["course_name"], "Pemrograman Web")
        for secret in ("email", "contoh.id", "username", "password"):
            self.assertNotIn(secret, r.content.decode())

    def test_public_verification_unknown_is_404(self):
        self.assertEqual(self.call("get", "/certificates/verify/PALSU-123").status_code, 404)

    def test_portal_verification_page_public(self):
        number = self.issue()
        r = self.client.get(reverse("verify_certificate", args=[number]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Sertifikat Valid")
        self.assertEqual(self.client.get(reverse("verify_certificate", args=["PALSU"])).status_code, 404)

    def test_revoke_permissions_and_effects(self):
        number = self.issue()
        path = f"/certificates/{number}/revoke"
        body = {"reason": "Terbukti curang saat ujian"}
        self.assertEqual(self.call("post", path, body).status_code, 401)
        self.assertEqual(self.call("post", path, body, token=self.tok("siswa001")).status_code, 403)   # pemilik sendiri
        self.assertEqual(self.call("post", path, body, token=self.tok("pengajar2")).status_code, 403)
        self.assertEqual(self.call("post", path, {"reason": "x"}, token=self.tok("pengajar1")).status_code, 422)
        self.assertEqual(self.call("post", path, {}, token=self.tok("pengajar1")).status_code, 422)
        self.assertEqual(self.call("post", path, body, token=self.tok("pengajar1")).status_code, 200)
        self.assertEqual(self.call("post", path, body, token=self.tok("adminlms")).status_code, 409)  # sudah dicabut
        cert = Certificate.objects.get()
        self.assertTrue(cert.is_revoked)
        self.assertEqual(cert.revoked_by, self.teacher)
        self.assertIsNotNone(cert.revoked_at)
        # verifikasi publik menunjukkan tidak valid
        v = self.call("get", f"/certificates/verify/{number}").json()
        self.assertFalse(v["valid"])
        self.assertEqual(v["status"], "revoked")
        # PDF tidak bisa diunduh lagi, di API maupun portal
        self.assertEqual(self.call("get", f"/certificates/{number}/pdf", token=self.tok("siswa001")).status_code, 403)
        self.client.login(username="siswa001", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("certificate_pdf", args=[number])).status_code, 403)
        page = self.client.get(reverse("verify_certificate", args=[number]))
        self.assertContains(page, "Sertifikat Dicabut")
        self.assertNotContains(page, "Terbukti curang")  # alasan tidak dibuka ke publik
        # tidak bisa klaim ulang untuk mendapat sertifikat baru
        self.assertEqual(self.claim().status_code, 409)
        self.assertEqual(Certificate.objects.count(), 1)

    def test_admin_can_revoke(self):
        number = self.issue()
        r = self.call("post", f"/certificates/{number}/revoke", {"reason": "Pelanggaran kebijakan"}, token=self.tok("adminlms"))
        self.assertEqual(r.status_code, 200)

    def test_portal_certificate_page_shows_revoked_banner(self):
        number = self.issue()
        self.call("post", f"/certificates/{number}/revoke", {"reason": "alasan uji"}, token=self.tok("pengajar1"))
        self.client.login(username="siswa001", password=PASSWORD)
        page = self.client.get(reverse("certificate_view", args=[number]))
        self.assertContains(page, "Sertifikat ini sudah dicabut")
        self.assertNotContains(page, "Unduh PDF")


class LegacyLeakTests(CertificateBase):
    def test_v1_users_no_longer_public(self):
        self.assertEqual(self.client.get("/api/v1/users").status_code, 401)
        r = self.client.get("/api/v1/users", HTTP_AUTHORIZATION=f"Bearer {self.tok('siswa001')}")
        self.assertEqual(r.status_code, 403)
        r = self.client.get("/api/v1/users", HTTP_AUTHORIZATION=f"Bearer {self.tok('adminlms')}")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(len(r.json()), 6)

    def test_v1_register_still_works(self):
        r = self.client.post("/api/v1/register/", data={"username": "regv1user", "password": "Abc12345xyz",
                             "email": "v1@contoh.id", "first_name": "A", "last_name": "B"},
                            content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)

    def test_v3_user_update_cannot_escalate(self):
        import jwt, datetime
        from django.conf import settings
        token = jwt.encode({"sub": str(self.siswa.id), "exp": datetime.datetime.now(datetime.timezone.utc)
                            + datetime.timedelta(minutes=5)}, settings.SECRET_KEY, algorithm="HS256")
        r = self.client.put(f"/api/v3/users/{self.siswa.id}", data={"first_name": "Budi", "is_staff": True},
                            content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertEqual(r.status_code, 200, r.content)
        self.siswa.refresh_from_db()
        self.assertFalse(self.siswa.is_staff)
        self.assertEqual(self.siswa.first_name, "Budi")


class PreviewAndDemoSignatureTests(CertificateBase):
    def test_html_preview_contains_qr_stats_and_seal(self):
        number = self.issue()
        self.client.login(username="siswa001", password=PASSWORD)
        page = self.client.get(reverse("certificate_view", args=[number]))
        self.assertContains(page, "SERTIFIKAT")
        self.assertContains(page, "2 materi pembelajaran")
        self.assertContains(page, "<svg")                 # QR code inline
        self.assertContains(page, "VERIFIED")
        self.assertContains(page, number)
        self.assertNotContains(page, "Tanda tangan pengajar")  # belum ada gambar tanda tangan

    def test_demo_signature_command_and_preview(self):
        from django.core.management import call_command
        number = self.issue()
        tmp = tempfile.mkdtemp()
        try:
            with override_settings(MEDIA_ROOT=tmp):
                call_command("attach_demo_signature", stdout=open("/dev/null", "w"))
                self.course.refresh_from_db()
                self.assertTrue(self.course.signature.name.startswith("signatures/signature-demo-"))
                self.client.login(username="siswa001", password=PASSWORD)
                page = self.client.get(reverse("certificate_view", args=[number]))
                self.assertContains(page, "Tanda tangan pengajar")
                pdf = self.call("get", f"/certificates/{number}/pdf", token=self.tok("siswa001"))
                self.assertEqual(pdf.status_code, 200)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_pdf_handles_very_long_names(self):
        from datetime import datetime, timezone
        from core.certificates import build_certificate_pdf
        pdf = build_certificate_pdf(
            student_name="Muhammad Abdurrahman Al-Fatih Prasetyo Wicaksono Putra Nugroho " * 2,
            course_name="Rekayasa Perangkat Lunak Lanjut: Arsitektur Microservices dan DevOps Terpadu " * 2,
            teacher_name="Dr. Ir. Bambang Sugiharto Wijayakusuma, M.Kom., Ph.D.", number="SKILLUP-2026-C001-M00001-ABCD2345",
            issued_at=datetime(2026, 12, 20, tzinfo=timezone.utc), verify_url="https://contoh.id/verifikasi/x/")
        self.assertTrue(pdf.startswith(b"%PDF"))
