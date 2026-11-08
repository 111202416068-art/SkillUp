"""Siapkan data demo: akun syella & lita, satu kursus milik syella, dan materi contoh.

    docker exec simplelms python manage.py seed_demo

Aman dijalankan berulang (tidak menggandakan data).

Akun (password sama dengan username + 123 agar mudah diingat):
    syella / syella123  -> PENGAJAR (mengajar "Pemrograman Web")
    lita   / lita123    -> SISWA    (sudah terdaftar di "Pemrograman Web")
"""
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from core.models import Course, CourseContent, CourseMember

DEMO_USERS = [
    # username, nama depan, password
    ("syella", "Syella", "syella123"),
    ("lita", "Lita", "lita123"),
]

MATERI = [
    ("Pengantar {c}", "Gambaran umum dan tujuan belajar.", None),
    ("Konsep Dasar {c}", "Istilah dan konsep inti yang perlu dipahami.", None),
    ("Latihan Dasar {c}", "Latihan untuk menguji pemahaman konsep dasar.", 1),   # sub-bab dari materi ke-2
    ("Studi Kasus {c}", "Penerapan materi pada kasus nyata.", None),
]


class Command(BaseCommand):
    help = "Buat akun demo syella & lita, kursus 'Pemrograman Web', dan materi contoh."

    def handle(self, *args, **opts):
        users = {}
        for username, first_name, password in DEMO_USERS:
            user, created = User.objects.get_or_create(username=username, defaults={"first_name": first_name})
            user.first_name = first_name
            user.set_password(password)          # selalu disetel ulang agar login demo pasti berhasil
            user.save()
            users[username] = user
            self.stdout.write(f"{'+ dibuat' if created else '~ diperbarui'}: {username}")

        course, created = Course.objects.get_or_create(
            name="Pemrograman Web",
            defaults={"description": "Dasar pemrograman web dengan Django.", "price": 50000,
                      "teacher": users["syella"]},
        )
        CourseMember.objects.get_or_create(course_id=course, user_id=users["lita"], defaults={"roles": "std"})

        # materi contoh untuk setiap kursus yang belum punya materi
        for c in Course.objects.all():
            if CourseContent.objects.filter(course_id=c).exists():
                continue
            made = []
            for name, desc, parent_idx in MATERI:
                made.append(CourseContent.objects.create(
                    name=name.format(c=c.name), description=desc, course_id=c,
                    parent_id=made[parent_idx] if parent_idx is not None else None,
                ))
            self.stdout.write(f"+ {c.name}: {len(made)} materi ditambahkan")

        self.stdout.write("\nAkun demo:")
        for username, _, password in DEMO_USERS:
            peran = "pengajar" if username == "syella" else "siswa"
            self.stdout.write(f"  {username:<8} password: {password:<10} ({peran})")
