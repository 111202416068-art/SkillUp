from django.core.exceptions import ValidationError
from django.contrib.auth.models import User
from django.test import TestCase
from .models import Comment, Course, CourseContent, CourseMember


class Pertemuan11ModelTests(TestCase):
    def setUp(self):
        self.teacher1 = User.objects.create_user(username="teacher1_p11", password="Password123!")
        self.teacher2 = User.objects.create_user(username="teacher2_p11", password="Password123!")
        self.student1 = User.objects.create_user(username="student1_p11", password="Password123!")

        self.course1 = Course.objects.create(
            name="Pemrograman Django",
            description="Belajar Django",
            price=150000,
            teacher=self.teacher1,
        )
        Course.objects.create(
            name="Flask Dasar",
            description="Belajar Flask",
            price=50000,
            teacher=self.teacher2,
        )

    def test_course_creation_and_filter(self):
        course = Course.objects.get(name="Pemrograman Django")
        self.assertEqual(course.price, 150000)
        self.assertEqual(course.teacher.username, "teacher1_p11")
        self.assertEqual(str(course), f"{course.name} : {course.price}")

        teacher1_courses = Course.objects.filter(teacher=self.teacher1)
        self.assertEqual(teacher1_courses.count(), 1)
        self.assertEqual(teacher1_courses.first().name, "Pemrograman Django")

        cheap_courses = Course.objects.filter(price__lt=100000)
        self.assertEqual(cheap_courses.count(), 1)
        self.assertEqual(cheap_courses.first().name, "Flask Dasar")

    def test_course_validation_empty_name(self):
        invalid_course = Course(
            name="",
            description="Nama kosong",
            price=100000,
            teacher=self.teacher1,
        )
        with self.assertRaises(ValidationError):
            invalid_course.full_clean()

    def test_member_content_and_comment(self):
        member = CourseMember.objects.create(
            course_id=self.course1,
            user_id=self.student1,
            roles="std",
        )
        content = CourseContent.objects.create(
            name="Pengenalan Django",
            description="Materi dasar",
            course_id=self.course1,
        )
        comment = Comment.objects.create(
            content_id=content,
            member_id=member,
            comment="Materi sangat jelas",
        )
        self.assertEqual(member.user_id.username, "student1_p11")
        self.assertEqual(content.course_id.name, "Pemrograman Django")
        self.assertEqual(comment.comment, "Materi sangat jelas")