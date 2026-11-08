"""Tes regresi optimasi ORM: jumlah query tidak boleh ikut naik saat data bertambah.

Jalankan:  python manage.py test core.test_profiling
"""
from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from .models import Comment, Course, CourseContent, CourseMember


def build_data(n_courses):
    teacher = User.objects.create_user("guru", password="x", first_name="Budi")
    student = User.objects.create_user("siswa", password="x")
    for i in range(n_courses):
        c = Course.objects.create(name=f"C{i}", teacher=teacher)
        ct = CourseContent.objects.create(name="Bab", course_id=c)
        m = CourseMember.objects.create(course_id=c, user_id=student)
        Comment.objects.create(content_id=ct, member_id=m, comment="x")
    return teacher


SILK_NOISE = ("silk_", "EXPLAIN", "SAVEPOINT", "RELEASE", "BEGIN", "COMMIT")


class QueryCountTests(TestCase):
    def count_queries(self, url, user=None):
        """Hitung query milik aplikasi saja.

        Middleware Silk aktif juga saat tes dan menambah query pencatatan miliknya
        sendiri (INSERT silk_request, EXPLAIN, dll). Itu bukan bagian aplikasi,
        jadi dibuang supaya angkanya sama dengan yang ditampilkan Silk.
        """
        if user:
            self.client.force_login(user)
        with CaptureQueriesContext(connection) as ctx:
            r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        return sum(1 for q in ctx.captured_queries
                   if not any(tag in q["sql"] for tag in SILK_NOISE))

    def test_optimized_endpoints_have_constant_query_count(self):
        build_data(3)
        small = {u: self.count_queries(u) for u in
                 ("/all-courses/optimized/", "/course-contents/optimized/", "/course-summary/optimized/")}
        for i in range(3, 15):
            Course.objects.create(name=f"extra{i}", teacher=User.objects.get(username="guru"))
        big = {u: self.count_queries(u) for u in small}
        self.assertEqual(small, big)  # 12 course lebih banyak, query tetap sama

    def test_baseline_endpoints_grow_with_data(self):
        """Dokumentasi masalah N+1: versi baseline bertambah query-nya sesuai jumlah data."""
        build_data(3)
        before = self.count_queries("/all-courses/")
        for i in range(3, 10):
            Course.objects.create(name=f"extra{i}", teacher=User.objects.get(username="guru"))
        after = self.count_queries("/all-courses/")
        self.assertEqual(after - before, 7)

    def test_optimized_output_equals_baseline(self):
        build_data(4)
        for base, opt in (("/all-courses/", "/all-courses/optimized/"),
                          ("/course-contents/", "/course-contents/optimized/"),
                          ("/course-summary/", "/course-summary/optimized/")):
            self.assertEqual(self.client.get(base).json(), self.client.get(opt).json(), base)

    def test_teacher_dashboard_query_count_is_constant(self):
        teacher = build_data(2)
        n_small = self.count_queries(reverse("teacher_dashboard"), teacher)
        for i in range(10):
            Course.objects.create(name=f"extra{i}", teacher=teacher)
        n_big = self.count_queries(reverse("teacher_dashboard"), teacher)
        self.assertEqual(n_small, n_big)

    def test_admin_comment_list_has_no_nested_n_plus_one(self):
        build_data(3)
        admin = User.objects.create_superuser("root", "r@x.id", "x")
        n_small = self.count_queries("/admin/core/comment/", admin)
        teacher = User.objects.get(username="guru")
        student = User.objects.get(username="siswa")
        for i in range(10):
            c = Course.objects.create(name=f"x{i}", teacher=teacher)
            ct = CourseContent.objects.create(name="Bab", course_id=c)
            m = CourseMember.objects.create(course_id=c, user_id=student)
            Comment.objects.create(content_id=ct, member_id=m, comment="y")
        n_big = self.count_queries("/admin/core/comment/", admin)
        self.assertEqual(n_small, n_big)
