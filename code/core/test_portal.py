"""Tes alur portal siswa, pengajar, dan sertifikat.

Jalankan:  python manage.py test core.test_portal
"""
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse

from .models import Certificate, ContentCompletion, Course, CourseContent, CourseMember


class PortalTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user("guru", password="pw12345678", first_name="Budi", last_name="Santoso")
        self.student = User.objects.create_user("siswa", password="pw12345678", first_name="Ani", last_name="Wijaya")
        self.other = User.objects.create_user("lain", password="pw12345678")
        self.course = Course.objects.create(name="Ilmu Falak", description="d", price=1000, teacher=self.teacher)
        self.c1 = CourseContent.objects.create(name="Bab 1", course_id=self.course)
        self.c2 = CourseContent.objects.create(name="Bab 1.1", course_id=self.course, parent_id=self.c1)

    def login(self, user):
        self.client.login(username=user.username, password="pw12345678")

    # --- autentikasi & peran
    def test_pages_require_login(self):
        for name in ("student_dashboard", "teacher_dashboard", "dashboard"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn("/login/", r["Location"])

    def test_dashboard_redirects_by_role(self):
        self.login(self.teacher)
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("teacher_dashboard"))
        self.client.logout()
        self.login(self.student)
        self.assertRedirects(self.client.get(reverse("dashboard")), reverse("student_dashboard"))

    def test_login_flow_lands_on_dashboard(self):
        r = self.client.post(reverse("login"), {"username": "siswa", "password": "pw12345678"})
        self.assertRedirects(r, "/dashboard/", fetch_redirect_response=False)

    def test_student_cannot_open_teacher_pages(self):
        self.login(self.student)
        self.assertEqual(self.client.get(reverse("teacher_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("teacher_course", args=[self.course.id])).status_code, 403)

    # --- siswa
    def test_enroll_and_progress(self):
        self.login(self.student)
        r = self.client.get(reverse("student_dashboard"))
        self.assertContains(r, "Ilmu Falak")  # muncul di kursus tersedia
        self.client.post(reverse("enroll", args=[self.course.id]))
        self.assertTrue(CourseMember.objects.filter(course_id=self.course, user_id=self.student, roles="std").exists())
        # enroll dua kali tidak menggandakan
        self.client.post(reverse("enroll", args=[self.course.id]))
        self.assertEqual(CourseMember.objects.filter(user_id=self.student).count(), 1)

        self.client.post(reverse("toggle_complete", args=[self.c1.id]))
        r = self.client.get(reverse("student_course", args=[self.course.id]))
        self.assertEqual(r.context["member"].percent, 50)
        # toggle lagi = batal
        self.client.post(reverse("toggle_complete", args=[self.c1.id]))
        self.assertEqual(ContentCompletion.objects.count(), 0)

    def test_teacher_cannot_enroll_own_course(self):
        self.login(self.teacher)
        self.client.post(reverse("enroll", args=[self.course.id]))
        self.assertFalse(CourseMember.objects.filter(user_id=self.teacher).exists())

    def test_non_member_cannot_view_course_or_complete(self):
        self.login(self.other)
        self.assertEqual(self.client.get(reverse("student_course", args=[self.course.id])).status_code, 404)
        self.assertEqual(self.client.post(reverse("toggle_complete", args=[self.c1.id])).status_code, 404)

    def test_comment(self):
        member = CourseMember.objects.create(course_id=self.course, user_id=self.student, roles="std")
        self.login(self.student)
        self.client.post(reverse("add_comment", args=[self.c1.id]), {"comment": "Mantap"})
        r = self.client.get(reverse("student_course", args=[self.course.id]))
        self.assertContains(r, "Mantap")

    # --- sertifikat
    def _enroll_and_finish(self, finish_all=True):
        member = CourseMember.objects.create(course_id=self.course, user_id=self.student, roles="std")
        ContentCompletion.objects.create(member=member, content=self.c1)
        if finish_all:
            ContentCompletion.objects.create(member=member, content=self.c2)
        return member

    def test_cannot_claim_before_complete(self):
        self._enroll_and_finish(finish_all=False)
        self.login(self.student)
        self.client.post(reverse("claim_certificate", args=[self.course.id]))
        self.assertEqual(Certificate.objects.count(), 0)

    def test_course_without_content_gives_no_certificate(self):
        empty = Course.objects.create(name="Kosong", teacher=self.teacher)
        CourseMember.objects.create(course_id=empty, user_id=self.student, roles="std")
        self.login(self.student)
        self.client.post(reverse("claim_certificate", args=[empty.id]))
        self.assertEqual(Certificate.objects.count(), 0)

    def test_assistant_cannot_claim(self):
        CourseMember.objects.create(course_id=self.course, user_id=self.student, roles="ast")
        self.login(self.student)
        self.assertEqual(self.client.post(reverse("claim_certificate", args=[self.course.id])).status_code, 403)

    def test_claim_view_pdf_and_verify(self):
        self._enroll_and_finish()
        self.login(self.student)
        r = self.client.post(reverse("claim_certificate", args=[self.course.id]))
        cert = Certificate.objects.get()
        self.assertRedirects(r, reverse("certificate_view", args=[cert.number]))
        # klaim ulang tidak membuat sertifikat kedua
        self.client.post(reverse("claim_certificate", args=[self.course.id]))
        self.assertEqual(Certificate.objects.count(), 1)

        page = self.client.get(reverse("certificate_view", args=[cert.number]))
        self.assertContains(page, "Ani Wijaya")
        self.assertContains(page, "Ilmu Falak")

        pdf = self.client.get(reverse("certificate_pdf", args=[cert.number]) + "?download=1")
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertIn("attachment", pdf["Content-Disposition"])

        # verifikasi publik tanpa login
        self.client.logout()
        v = self.client.get(reverse("verify_certificate", args=[cert.number]))
        self.assertContains(v, "Sertifikat Valid")
        bad = self.client.get(reverse("verify_certificate", args=["PALSU-1"]))
        self.assertEqual(bad.status_code, 404)

    def test_certificate_privacy(self):
        member = self._enroll_and_finish()
        cert = Certificate.objects.create(member=member, number=Certificate.make_number(member))
        self.login(self.other)
        self.assertEqual(self.client.get(reverse("certificate_view", args=[cert.number])).status_code, 403)
        self.assertEqual(self.client.get(reverse("certificate_pdf", args=[cert.number])).status_code, 403)
        self.client.logout()
        self.login(self.teacher)  # pengajar kursusnya boleh
        self.assertEqual(self.client.get(reverse("certificate_view", args=[cert.number])).status_code, 200)

    # --- pengajar
    def test_teacher_dashboard_and_course_detail(self):
        member = self._enroll_and_finish()
        Certificate.objects.create(member=member, number=Certificate.make_number(member))
        self.login(self.teacher)
        r = self.client.get(reverse("teacher_dashboard"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["total_students"], 1)
        self.assertEqual(r.context["total_certs"], 1)
        r = self.client.get(reverse("teacher_course", args=[self.course.id]))
        self.assertContains(r, "Ani Wijaya")
        self.assertContains(r, "100%")

    def test_teacher_create_course_and_add_content(self):
        self.login(self.teacher)
        r = self.client.post(reverse("teacher_course_create"), {"name": "Ghorib", "description": "x", "price": 5000})
        course = Course.objects.get(name="Ghorib")
        self.assertEqual(course.teacher, self.teacher)
        self.assertRedirects(r, reverse("teacher_course", args=[course.id]))

        f = SimpleUploadedFile("catatan.txt", b"halo")
        self.client.post(reverse("teacher_course", args=[course.id]),
                         {"name": "Intro", "description": "x", "video_url": "https://youtu.be/x", "file_attachment": f})
        content = CourseContent.objects.get(name="Intro")
        self.assertEqual(content.course_id, course)
        self.assertTrue(content.file_attachment.name.endswith(".txt"))

    def test_teacher_cannot_touch_other_teachers_course(self):
        rival = User.objects.create_user("rival", password="pw12345678")
        Course.objects.create(name="Punya Rival", teacher=rival)
        self.login(rival)
        self.assertEqual(self.client.get(reverse("teacher_course", args=[self.course.id])).status_code, 403)
        self.assertEqual(self.client.post(reverse("teacher_content_delete", args=[self.c1.id])).status_code, 403)
        self.assertTrue(CourseContent.objects.filter(pk=self.c1.id).exists())

    def test_parent_choices_limited_to_same_course(self):
        other_course = Course.objects.create(name="Lain", teacher=self.teacher)
        foreign = CourseContent.objects.create(name="Asing", course_id=other_course)
        self.login(self.teacher)
        self.client.post(reverse("teacher_course", args=[self.course.id]),
                         {"name": "X", "description": "x", "parent_id": foreign.id})
        self.assertFalse(CourseContent.objects.filter(name="X").exists())

    def test_delete_content_with_children_is_blocked_gracefully(self):
        self.login(self.teacher)
        r = self.client.post(reverse("teacher_content_delete", args=[self.c1.id]), follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(CourseContent.objects.filter(pk=self.c1.id).exists())
        self.client.post(reverse("teacher_content_delete", args=[self.c2.id]))
        self.assertFalse(CourseContent.objects.filter(pk=self.c2.id).exists())
