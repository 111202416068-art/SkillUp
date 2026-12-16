from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.template import loader
from django.shortcuts import render
from .models import User, Course, CourseMember, Comment, Certificate
from django.db.models import Max, Min, Avg, Count
from django.core import serializers
from django.http import JsonResponse
from django.http import HttpResponse
from django.contrib.auth.models import User
from django.views.decorators.http import require_POST
from django.db.models.deletion import RestrictedError
from functools import wraps
# Create your views here.


def staff_only(view):
    """Operasi ubah/hapus data hanya untuk staff yang sudah login (menghindari penghapusan oleh anonim)."""
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not (request.user.is_authenticated and request.user.is_staff):
            return JsonResponse({"error": "Hanya staff yang boleh melakukan operasi ini."}, status=403)
        return view(request, *args, **kwargs)
    return wrapper


def _cannot_delete():
    return JsonResponse({"error": "Data tidak dapat dihapus karena masih dipakai data lain "
                                  "(mis. user masih menjadi pengajar atau course masih punya peserta)."}, status=409)

def core(request):
   #return HttpResponse("Selamat Datang - e-LMS!")
   return render(request, "core/home.html")

def statistik(request):
    """Ringkasan statistik, diambil langsung dari database."""
    context = {
        "total_courses": Course.objects.count(),
        "total_students": CourseMember.objects.filter(roles="std").values("user_id").distinct().count(),
        "total_users": User.objects.count(),
        "total_comments": Comment.objects.count(),
        "total_certificates": Certificate.objects.count(),
        "popular": Course.objects.annotate(member_count=Count("coursemember")).order_by("-member_count", "id")[:5],
    }
    return render(request, "core/statistik.html", context)

def statistik_from_api(request):
    return render(request, "core/statistik_from_api.html")

def users(request):
  myusers = User.objects.all().values()
  template = loader.get_template('all_users.html')
  context = {
    'myusers': myusers,
  }
  return HttpResponse(template.render(context, request))

#User.objects.create_user(username="usertesting", email="usertest@email.com", password="sanditesting")
#Course.objects.create(name=row['name'], description=row['description'], price=row['price'], teacher=User.objects.get(pk=1))

def courseStat(request):
    """Statistik harga + course terpopuler/tidak populer.

    Bentuk JSON mengikuti kontrak yang dibaca halaman statistik_from_api.html:
    stats{max,min,avg}, cheapest/expensive[{id,name,price}], popular/unpopular[{id,name,price,member_count}].
    Key 'courses' dipertahankan (sama dengan kode materi) sebagai alias dari 'stats'.
    """
    courses = Course.objects.all()
    stats = courses.aggregate(
        max_price=Max('price'),
        min_price=Min('price'),
        avg_price=Avg('price')
    )
    fields = ('id', 'name', 'price')
    cheapest = list(Course.objects.filter(price=stats['min_price']).values(*fields))
    expensive = list(Course.objects.filter(price=stats['max_price']).values(*fields))

    ranked = Course.objects.annotate(member_count=Count('coursemember'))
    popular = list(ranked.order_by('-member_count', 'id')[:5].values(*fields, 'member_count'))
    unpopular = list(ranked.order_by('member_count', 'id')[:5].values(*fields, 'member_count'))

    result = {
        'course_count': courses.count(),
        'courses': stats,
        'stats': stats,
        'cheapest': cheapest,
        'expensive': expensive,
        'popular': popular,
        'unpopular': unpopular,
    }
    return JsonResponse(result, safe=False)

def userStatistics(request):
    # 1. Semua user non-admin
    non_admin_users = User.objects.filter(is_staff=False, is_superuser=False)
    total_non_admin_users = non_admin_users.count()

    # 2. User yang membuat course
    users_with_courses = User.objects.filter(course__isnull=False).distinct()
    total_users_with_courses = users_with_courses.count()

    # 3. User tanpa course
    users_without_courses = non_admin_users.exclude(
        id__in=users_with_courses.values_list('id', flat=True)
    )
    total_users_without_courses = users_without_courses.count()

    # 4. Rata-rata jumlah course yang diikuti per user
    avg_courses_per_user = (
        CourseMember.objects.values('user_id')
        .annotate(total=Count('course_id'))
        .aggregate(avg_courses=Avg('total'))['avg_courses'] or 0
    )

    # 5. User yang mengikuti course terbanyak
    top_user = (
        CourseMember.objects.values('user_id')
        .annotate(total=Count('course_id'))
        .order_by('-total')
        .first()
    )

    top_user_data = {}
    if top_user:
        top_user_instance = User.objects.get(id=top_user['user_id'])
        top_user_data = {
            "id": top_user_instance.id,
            "username": top_user_instance.username,
            "email": top_user_instance.email,
            "total_courses": top_user['total']
        }

    # 6. Daftar user tanpa course sama sekali
    users_no_courses = non_admin_users.exclude(
        id__in=CourseMember.objects.values_list('user_id', flat=True)
    )
    users_no_courses_list = list(
        users_no_courses.values('id', 'username', 'email')
    )

    # 7. Total komentar (melalui member -> user)
    total_comments_all = Comment.objects.count()
    total_comments_non_admin = Comment.objects.filter(
        member_id__user_id__in=non_admin_users
    ).count()


    # 8. User dengan komentar terbanyak (opsional tapi berguna)
    top_commenter = (
        Comment.objects
        .values('member_id__user_id')
        .annotate(total_comments=Count('id'))
        .order_by('-total_comments')
        .first()
    )

    top_commenter_data = {}
    if top_commenter:
        user_instance = User.objects.get(id=top_commenter['member_id__user_id'])
        top_commenter_data = {
            "id": user_instance.id,
            "username": user_instance.username,
            "email": user_instance.email,
            "total_comments": top_commenter['total_comments']
        }

    # 9. Hasil akhir
    result = {
        "total_non_admin_users": total_non_admin_users,
        "total_users_with_courses": total_users_with_courses,
        "total_users_without_courses": total_users_without_courses,
        "average_courses_per_user": avg_courses_per_user,
        "top_user": top_user_data,
        "users_no_courses": users_no_courses_list,
        "total_comments_all": total_comments_all,
        "total_comments_non_admin": total_comments_non_admin,
        "top_commenter": top_commenter_data,
    }
    return JsonResponse(result, safe=False)
def users(request):
  myusers = User.objects.all().values()
  template = loader.get_template('all_users.html')
  context = {
    'myusers': myusers,
  }
  return HttpResponse(template.render(context, request))

# 1. Insert data User
def insert_user(request):
    user, created = User.objects.get_or_create(
        username="usertesting",
        defaults={"email": "usertest@email.com"}
    )

    if created:
        user.set_password("sanditesting")
        user.save()

    return JsonResponse({
        "message": "User berhasil ditambahkan" if created
                   else "User sudah tersedia",
        "id": user.id,
        "username": user.username,
        "email": user.email,
    })


# 2. Insert data Course
def insert_course(request):
    teacher = get_object_or_404(User, pk=1)

    course = Course.objects.create(
        name="Pemrograman Python",
        description="Belajar dasar pemrograman Python",
        price=150000,
        teacher=teacher,
    )

    return JsonResponse({
        "message": "Course berhasil ditambahkan",
        "id": course.id,
        "name": course.name,
        "teacher": course.teacher.username,
    })


# 3. Select semua User, tampilkan dalam HTML
def user_list(request):
    users = User.objects.all().order_by("id")
    return render(request, "users.html", {"users": users})


# 4. Select semua User, tampilkan sebagai JSON
def user_json(request):
    users = User.objects.all().values(
        "id", "username", "email", "first_name", "last_name"
    )
    return JsonResponse(list(users), safe=False)


# 5. Select satu User berdasarkan ID, tampilkan dalam HTML
def user_detail(request, pk):
    user = get_object_or_404(User, pk=pk)
    return render(request, "user_detail.html", {"user": user})


# 6. Select User dengan kondisi WHERE
def search_user(request):
    username = request.GET.get("username", "")
    users = User.objects.filter(
        username__icontains=username
    ).order_by("id")

    return render(request, "users.html", {"users": users})


# 7. Update data User
@require_POST
@staff_only
def update_user(request, pk):
    user = get_object_or_404(User, pk=pk)
    user.email = request.POST.get("email", user.email)
    user.save()

    return JsonResponse({
        "message": "User berhasil diupdate",
        "id": user.id,
        "email": user.email,
    })


# 8. Delete satu User
@require_POST
@staff_only
def delete_user(request, pk):
    user = get_object_or_404(User, pk=pk)
    username = user.username
    try:
        user.delete()
    except RestrictedError:
        return _cannot_delete()

    return JsonResponse({
        "message": f"User {username} berhasil dihapus"
    })


# 9. Delete semua Course
@require_POST
@staff_only
def delete_all_courses(request):
    try:
        total, details = Course.objects.all().delete()
    except RestrictedError:
        return _cannot_delete()

    return JsonResponse({
        "message": "Proses penghapusan Course selesai",
        "deleted_count": total,
        "details": details,
    })


# 10. Delete semua User kecuali ID tertentu
@require_POST
@staff_only
def delete_users_except(request, pk):
    # Contoh: pertahankan user dengan ID pk
    users = User.objects.exclude(pk=pk)
    try:
        total, details = users.delete()
    except RestrictedError:
        return _cannot_delete()

    return JsonResponse({
        "message": f"User selain ID {pk} telah diproses",
        "deleted_count": total,
        "details": details,
    })


# ---------------------------------------------------------------------------
# Query relasional (Materi 6)
# ---------------------------------------------------------------------------

def allCourse(request):
    """Semua course + data pengajar.

    CATATAN PROFILING: versi ini sengaja ditulis apa adanya dari materi.
    `course.teacher` di dalam loop memicu 1 query tambahan per course (N+1).
    Versi yang sudah dioptimasi ada di profiling_views.all_courses_optimized.
    """
    allCourse = Course.objects.all()
    result = []

    for course in allCourse:
        record = {
            'id': course.id,
            'name': course.name,
            'description': course.description,
            'price': course.price,
            'teacher': {
                'id': course.teacher.id,
                'username': course.teacher.username,
                'email': course.teacher.email,
                'fullname': f"{course.teacher.first_name} {course.teacher.last_name}",
            },
        }
        result.append(record)

    return JsonResponse(result, safe=False)


def userCourses(request):
    """Course yang diajar oleh satu user (default user id=3, ganti dengan ?user_id=)."""
    user = get_object_or_404(User, pk=request.GET.get('user_id', 3))
    courses = Course.objects.filter(teacher=user.id)

    course_data = []
    for course in courses:
        record = {
            'id': course.id,
            'name': course.name,
            'description': course.description,
            'price': course.price,
        }
        course_data.append(record)

    result = {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'fullname': f"{user.first_name} {user.last_name}",
        'courses': course_data,
    }
    return JsonResponse(result, safe=False)


def courseMemberStat(request):
    """Jumlah member per course yang deskripsinya memuat kata 'python'."""
    courses = Course.objects.filter(description__icontains='python') \
                            .annotate(member_num=Count('coursemember'))
    course_data = []
    for course in courses:
        record = {'id': course.id, 'name': course.name, 'price': course.price,
                  'member_count': course.member_num}
        course_data.append(record)
    result = {'data_count': len(course_data), 'data': course_data}
    return JsonResponse(result)

def courses_api_page(request):
    return render(request, "courses_api.html")
