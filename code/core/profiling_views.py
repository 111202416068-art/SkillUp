"""Endpoint demo Profiling & Optimasi ORM (Materi 7).

Setiap demo punya DUA versi dengan hasil JSON yang identik:
  * baseline   -> menimbulkan masalah N+1 query
  * optimized  -> memakai select_related / prefetch_related / annotate

Buka /silk/ lalu bandingkan jumlah query dan waktu kedua versi.
"""
from django.db.models import Count
from django.http import JsonResponse

from .models import Certificate, Course, CourseContent, CourseMember
from .views import allCourse  # noqa: F401  (baseline demo 1, dari Materi 6)


# ------------------------------------------------------------------
# Demo 1 - relasi FK ke depan  ->  select_related
#   baseline : core.views.allCourse  (/all-courses/)
# ------------------------------------------------------------------
def all_courses_optimized(request):
    # JOIN ke tabel user dalam 1 query, sehingga course.teacher tidak query lagi
    courses = Course.objects.select_related('teacher')
    result = [{
        'id': c.id,
        'name': c.name,
        'description': c.description,
        'price': c.price,
        'teacher': {
            'id': c.teacher.id,
            'username': c.teacher.username,
            'email': c.teacher.email,
            'fullname': f"{c.teacher.first_name} {c.teacher.last_name}",
        },
    } for c in courses]
    return JsonResponse(result, safe=False)


# ------------------------------------------------------------------
# Demo 2 - relasi balik (one-to-many)  ->  prefetch_related
# ------------------------------------------------------------------
def _contents_payload(courses):
    return [{
        'id': c.id,
        'name': c.name,
        'contents': [ct.name for ct in c.coursecontent_set.all()],
    } for c in courses]


def course_contents(request):
    """BASELINE: 1 query course + 1 query konten untuk SETIAP course."""
    return JsonResponse(_contents_payload(Course.objects.all()), safe=False)


def course_contents_optimized(request):
    """OPTIMIZED: 2 query total, konten digabung di Python oleh Django."""
    courses = Course.objects.prefetch_related('coursecontent_set')
    return JsonResponse(_contents_payload(courses), safe=False)


# ------------------------------------------------------------------
# Demo 3 - hitung data turunan per baris  ->  annotate(Count)
# ------------------------------------------------------------------
def course_summary(request):
    """BASELINE: 3 query COUNT untuk SETIAP course."""
    result = []
    for c in Course.objects.order_by('id'):
        result.append({
            'id': c.id,
            'name': c.name,
            'members': CourseMember.objects.filter(course_id=c).count(),
            'contents': CourseContent.objects.filter(course_id=c).count(),
            'certificates': Certificate.objects.filter(member__course_id=c).count(),
        })
    return JsonResponse(result, safe=False)


def course_summary_optimized(request):
    """OPTIMIZED: semua hitungan dalam 1 query (LEFT JOIN + GROUP BY)."""
    courses = Course.objects.annotate(
        n_members=Count('coursemember', distinct=True),
        n_contents=Count('coursecontent', distinct=True),
        n_certs=Count('coursemember__certificate', distinct=True),
    ).order_by('id')
    result = [{
        'id': c.id,
        'name': c.name,
        'members': c.n_members,
        'contents': c.n_contents,
        'certificates': c.n_certs,
    } for c in courses]
    return JsonResponse(result, safe=False)
