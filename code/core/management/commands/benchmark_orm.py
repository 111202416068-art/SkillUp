"""Benchmark ORM: bandingkan jumlah query & waktu endpoint baseline vs optimized.

Pengukuran memakai django-silk (sumber data yang sama dengan halaman /silk/),
sehingga angkanya bisa dicocokkan langsung dengan tampilan Silk.

Pemakaian (di dalam container):
    docker exec simplelms python manage.py benchmark_orm
    docker exec simplelms python manage.py benchmark_orm --runs 10 --json hasil.json

Perintah ini membuat data uji berawalan "bench_" lalu menghapusnya lagi
(kecuali memakai --keep). Data asli tidak diubah.
"""
import json
import random
import statistics

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.test import Client
from silk.models import Request as SilkRequest

from core.models import (Certificate, Comment, ContentCompletion, Course,
                         CourseContent, CourseMember)

SEED = 42
N_TEACHERS, N_STUDENTS, N_COURSES = 5, 80, 40
CONTENTS_PER_COURSE, COURSES_PER_STUDENT, N_COMMENTS = 5, 5, 600

# (label, url_baseline, url_optimized, perlu_login)
API_PAIRS = [
    ("Demo 1  select_related  (/all-courses/)", "/all-courses/", "/all-courses/optimized/"),
    ("Demo 2  prefetch_related (/course-contents/)", "/course-contents/", "/course-contents/optimized/"),
    ("Demo 3  annotate/Count  (/course-summary/)", "/course-summary/", "/course-summary/optimized/"),
]
ADMIN_PAGES = [
    ("Admin: Mata Kuliah", "/admin/core/course/"),
    ("Admin: Subscriber Matkul", "/admin/core/coursemember/"),
    ("Admin: Konten Matkul", "/admin/core/coursecontent/"),
    ("Admin: Komentar", "/admin/core/comment/"),
]


class Command(BaseCommand):
    help = "Bandingkan jumlah query dan waktu respons: baseline vs optimized (diukur dengan Silk)."

    def add_arguments(self, parser):
        parser.add_argument("--runs", type=int, default=5, help="jumlah pengulangan tiap URL (median dipakai)")
        parser.add_argument("--keep", action="store_true", help="jangan hapus data uji bench_*")
        parser.add_argument("--json", help="simpan hasil ke file JSON")

    # ------------------------------------------------------------ data uji
    def seed(self):
        rnd = random.Random(SEED)
        User.objects.bulk_create(
            [User(username=f"bench_t{i}", first_name="Guru", last_name=str(i), email=f"t{i}@bench.test")
             for i in range(N_TEACHERS)]
            + [User(username=f"bench_s{i}", first_name="Siswa", last_name=str(i), email=f"s{i}@bench.test")
               for i in range(N_STUDENTS)]
            + [User(username="bench_admin", is_staff=True, is_superuser=True)]
        )
        teachers = list(User.objects.filter(username__startswith="bench_t").order_by("username"))
        students = list(User.objects.filter(username__startswith="bench_s").order_by("username"))

        Course.objects.bulk_create([
            Course(name=f"bench_course_{i}", description="demo profiling", price=10000 + i * 500,
                   teacher=teachers[i % N_TEACHERS]) for i in range(N_COURSES)
        ])
        courses = list(Course.objects.filter(name__startswith="bench_course_").order_by("id"))

        # bab utama
        CourseContent.objects.bulk_create([
            CourseContent(name=f"Bab {j + 1}", course_id=c) for c in courses
            for j in range(CONTENTS_PER_COURSE - 1)
        ])
        # satu sub-bab per course (memakai parent_id)
        parents = {ct.course_id_id: ct for ct in CourseContent.objects.filter(
            course_id__in=courses, name="Bab 1")}
        CourseContent.objects.bulk_create([
            CourseContent(name="Bab 1.1", course_id=c, parent_id=parents[c.id]) for c in courses
        ])
        contents = list(CourseContent.objects.filter(course_id__in=courses))

        members = []
        for s in students:
            for c in rnd.sample(courses, COURSES_PER_STUDENT):
                members.append(CourseMember(course_id=c, user_id=s, roles="std"))
        CourseMember.objects.bulk_create(members)
        members = list(CourseMember.objects.filter(user_id__in=students))

        by_course = {}
        for ct in contents:
            by_course.setdefault(ct.course_id_id, []).append(ct)
        comments = []
        for _ in range(N_COMMENTS):
            m = rnd.choice(members)
            comments.append(Comment(content_id=rnd.choice(by_course[m.course_id_id]),
                                    member_id=m, comment="komentar uji profiling"))
        Comment.objects.bulk_create(comments)

        # beberapa sertifikat supaya hitungan sertifikat tidak nol
        for m in rnd.sample(members, 20):
            Certificate.objects.create(member=m, number=Certificate.make_number(m))

    def cleanup(self):
        users = User.objects.filter(username__startswith="bench_")
        courses = Course.objects.filter(name__startswith="bench_course_")
        Comment.objects.filter(content_id__course_id__in=courses).delete()
        ContentCompletion.objects.filter(member__course_id__in=courses).delete()
        Certificate.objects.filter(member__course_id__in=courses).delete()
        CourseMember.objects.filter(course_id__in=courses).delete()
        CourseContent.objects.filter(course_id__in=courses, parent_id__isnull=False).delete()
        CourseContent.objects.filter(course_id__in=courses).delete()
        courses.delete()
        users.delete()

    # ------------------------------------------------------------- ukur
    def measure(self, client, url, runs):
        client.get(url)  # pemanasan (cache koneksi, import, dsb.)
        times, queries, db_ms, resp = [], 0, [], None
        for _ in range(runs):
            resp = client.get(url)
            req = SilkRequest.objects.order_by("-start_time").first()
            times.append(req.time_taken)
            db_ms.append(req.time_spent_on_sql_queries or 0)
            queries = req.num_sql_queries
        return {
            "url": url, "status": resp.status_code, "queries": queries,
            "total_ms": round(statistics.median(times), 1),
            "db_ms": round(statistics.median(db_ms), 1),
            "_resp": resp,
        }

    def handle(self, *args, **opts):
        runs = opts["runs"]
        self.seed()
        results = []
        try:
            anon = Client()
            for label, base, opt in API_PAIRS:
                b = self.measure(anon, base, runs)
                o = self.measure(anon, opt, runs)
                same = b["_resp"].json() == o["_resp"].json()
                results.append({"label": label, "kind": "pair", "baseline": b, "optimized": o, "same_output": same})

            admin = Client()
            admin.force_login(User.objects.get(username="bench_admin"))
            for label, url in ADMIN_PAGES:
                results.append({"label": label, "kind": "single", "result": self.measure(admin, url, runs)})

            teacher = Client()
            teacher.force_login(User.objects.get(username="bench_t0"))
            results.append({"label": "Dashboard pengajar (/pengajar/)", "kind": "single",
                            "result": self.measure(teacher, "/pengajar/", runs)})
        finally:
            if not opts["keep"]:
                self.cleanup()

        for r in results:
            for k in ("baseline", "optimized", "result"):
                if k in r:
                    r[k].pop("_resp", None)
        self.report(results)
        if opts["json"]:
            with open(opts["json"], "w") as f:
                json.dump(results, f, indent=2)
            self.stdout.write(f"\nHasil disimpan di {opts['json']}")

    def report(self, results):
        w = self.stdout.write
        w(f"\nData uji: {N_COURSES} course, {N_STUDENTS} siswa, "
          f"{N_STUDENTS * COURSES_PER_STUDENT} member, {N_COMMENTS} komentar (data bench_*)\n")
        w(f"{'Skenario':<46}{'Query':>8}{'Total ms':>10}{'DB ms':>9}")
        w("-" * 73)
        for r in results:
            if r["kind"] == "pair":
                for tag in ("baseline", "optimized"):
                    x = r[tag]
                    w(f"{r['label'] if tag == 'baseline' else '':<46}{x['queries']:>8}{x['total_ms']:>10}{x['db_ms']:>9}  <- {tag}")
                w(f"{'':<46}output identik: {'YA' if r['same_output'] else 'TIDAK (CEK!)'}")
            else:
                x = r["result"]
                w(f"{r['label']:<46}{x['queries']:>8}{x['total_ms']:>10}{x['db_ms']:>9}  (HTTP {x['status']})")
