"""Halaman siswa, pengajar, dan sertifikat untuk SkillUp LMS."""
from collections import defaultdict
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.db.models.deletion import RestrictedError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .certificate_service import preview_context, render_pdf
from .certificates import tanggal_indonesia
from .forms import ContentForm, CourseForm, RegisterForm
from .models import (Certificate, Comment, ContentCompletion, Course,
                     CourseContent, CourseMember)


# ----------------------------------------------------------------- helper

def is_teacher(user):
    """Pengajar = staff, atau user yang menjadi teacher di minimal satu kursus."""
    return user.is_authenticated and (
        user.is_staff or Course.objects.filter(teacher=user).exists()
    )


def teacher_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not is_teacher(request.user):
            raise PermissionDenied("Halaman ini khusus pengajar.")
        return view(request, *args, **kwargs)
    return wrapper


def get_own_course(request, course_id):
    """Ambil kursus; hanya pemilik (teacher) atau staff yang boleh."""
    course = get_object_or_404(Course, pk=course_id)
    if course.teacher_id != request.user.id and not request.user.is_staff:
        raise PermissionDenied("Ini bukan kursus kamu.")
    return course


def progress_for(members):
    """Hitung progres (selesai / total konten) untuk sekumpulan CourseMember.

    Menempelkan atribut `total`, `done`, `percent`, `complete`, `cert` ke tiap member
    memakai 2 query agregat (bukan query per member).
    """
    members = list(members)
    course_ids = {m.course_id_id for m in members}
    totals = dict(
        CourseContent.objects.filter(course_id__in=course_ids)
        .values_list("course_id").annotate(c=Count("id"))
    )
    dones = dict(
        ContentCompletion.objects.filter(member__in=members)
        .values_list("member_id").annotate(c=Count("id"))
    )
    for m in members:
        m.total = totals.get(m.course_id_id, 0)
        m.done = dones.get(m.id, 0)
        m.percent = round(m.done * 100 / m.total) if m.total else 0
        m.complete = m.total > 0 and m.done >= m.total
        m.cert = getattr(m, "certificate", None)
    return members


def flatten_contents(contents):
    """Urutkan konten sebagai pohon (bab -> sub-bab) dan beri atribut `depth`."""
    by_parent = defaultdict(list)
    for c in contents:
        by_parent[c.parent_id_id].append(c)
    out = []

    def walk(parent_id, depth):
        for c in by_parent.get(parent_id, []):
            c.depth = depth
            out.append(c)
            walk(c.id, depth + 1)

    walk(None, 0)
    return out


def full_name(user):
    return user.get_full_name() or user.username


# -------------------------------------------------------------- dashboard

def register_view(request):
    """Halaman daftar akun baru (otomatis sebagai siswa)."""
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, f"Selamat datang di SkillUp, {full_name(user)}! Akun kamu berhasil dibuat.")
        return redirect("student_dashboard")
    return render(request, "core/register.html", {"form": form})


@login_required
def dashboard(request):
    """Arahkan user ke halaman yang sesuai peran setelah login."""
    if request.user.is_staff:
        return redirect("teacher_dashboard") if is_teacher(request.user) else redirect("/admin/")
    if is_teacher(request.user):
        return redirect("teacher_dashboard")
    return redirect("student_dashboard")


# ------------------------------------------------------------------ siswa

@login_required
def student_dashboard(request):
    memberships = (
        CourseMember.objects.filter(user_id=request.user, roles="std")
        .select_related("course_id", "course_id__teacher", "certificate")
        .order_by("-created_at")
    )
    memberships = progress_for(memberships)

    joined_ids = CourseMember.objects.filter(user_id=request.user).values_list("course_id", flat=True)
    available = (
        Course.objects.exclude(pk__in=joined_ids)
        .exclude(teacher=request.user)
        .select_related("teacher")
        .order_by("name")
    )
    return render(request, "core/student_dashboard.html", {
        "memberships": memberships,
        "available": available,
        "certificates_count": sum(1 for m in memberships if m.cert),
    })


@require_POST
@login_required
def enroll(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    if course.teacher_id == request.user.id:
        messages.error(request, "Kamu pengajar kursus ini, tidak bisa mendaftar sebagai siswa.")
        return redirect("student_dashboard")
    _, created = CourseMember.objects.get_or_create(
        course_id=course, user_id=request.user, defaults={"roles": "std"}
    )
    if created:
        messages.success(request, f"Berhasil mendaftar ke kursus {course.name}.")
    else:
        messages.info(request, "Kamu sudah terdaftar di kursus ini.")
    return redirect("student_course", course_id=course.id)


@login_required
def student_course(request, course_id):
    member = get_object_or_404(
        CourseMember.objects.select_related("course_id", "course_id__teacher"),
        course_id=course_id, user_id=request.user,
    )
    course = member.course_id
    contents = flatten_contents(CourseContent.objects.filter(course_id=course).order_by("id"))

    done_ids = set(ContentCompletion.objects.filter(member=member).values_list("content_id", flat=True))
    comments = defaultdict(list)
    for cm in (Comment.objects.filter(content_id__course_id=course)
               .select_related("member_id__user_id").order_by("created_at")):
        comments[cm.content_id_id].append(cm)
    for c in contents:
        c.is_done = c.id in done_ids
        c.comment_list = comments.get(c.id, [])

    progress_for([member])
    return render(request, "core/student_course.html", {
        "member": member, "course": course, "contents": contents,
    })


@require_POST
@login_required
def toggle_complete(request, content_id):
    content = get_object_or_404(CourseContent, pk=content_id)
    member = get_object_or_404(CourseMember, course_id=content.course_id, user_id=request.user)
    if member.roles != "std":
        raise PermissionDenied("Hanya siswa yang punya progres belajar.")
    obj, created = ContentCompletion.objects.get_or_create(member=member, content=content)
    if not created:
        if Certificate.objects.filter(member=member).exists():
            messages.error(request, "Sertifikat sudah terbit, jadi tanda selesai tidak bisa dibatalkan.")
        else:
            obj.delete()
    return redirect(reverse("student_course", args=[content.course_id_id]) + f"#konten-{content.id}")


@require_POST
@login_required
def add_comment(request, content_id):
    content = get_object_or_404(CourseContent, pk=content_id)
    member = get_object_or_404(CourseMember, course_id=content.course_id, user_id=request.user)
    text = request.POST.get("comment", "").strip()
    if text:
        Comment.objects.create(content_id=content, member_id=member, comment=text)
    else:
        messages.error(request, "Komentar tidak boleh kosong.")
    return redirect(reverse("student_course", args=[content.course_id_id]) + f"#konten-{content.id}")


# -------------------------------------------------------------- sertifikat

@require_POST
@login_required
def claim_certificate(request, course_id):
    member = get_object_or_404(CourseMember, course_id=course_id, user_id=request.user)
    if member.roles != "std":
        raise PermissionDenied("Sertifikat hanya untuk siswa.")
    (member,) = progress_for([member])
    if not member.complete:
        messages.error(request, "Selesaikan semua materi dulu sebelum mengambil sertifikat.")
        return redirect("student_course", course_id=course_id)
    cert = getattr(member, "certificate", None)
    if cert is None:
        cert, _ = Certificate.objects.get_or_create(
            member=member, defaults={"number": Certificate.make_number(member)}
        )
        messages.success(request, "Selamat! Sertifikat kamu sudah terbit.")
    return redirect("certificate_view", number=cert.number)


def _get_certificate_for_viewer(request, number):
    number = number.replace("\x00", "")  # Postgres menolak NUL -> hindari error 500
    cert = get_object_or_404(
        Certificate.objects.select_related("member__user_id", "member__course_id__teacher"),
        number=number,
    )
    m = cert.member
    allowed = (
        request.user.id in (m.user_id_id, m.course_id.teacher_id) or request.user.is_staff
    )
    if not allowed:
        raise PermissionDenied("Kamu tidak berhak melihat sertifikat ini.")
    return cert


@login_required
def certificate_view(request, number):
    cert = _get_certificate_for_viewer(request, number)
    m = cert.member
    verify_url = request.build_absolute_uri(reverse("verify_certificate", args=[cert.number]))
    return render(request, "core/certificate.html", {
        "cert": cert,
        "student_name": full_name(m.user_id),
        "course": m.course_id,
        "teacher_name": full_name(m.course_id.teacher),
        "issued_date": tanggal_indonesia(cert.issued_at),
        "verify_url": verify_url,
        **preview_context(cert, verify_url),
    })


@login_required
def certificate_pdf(request, number):
    cert = _get_certificate_for_viewer(request, number)
    if cert.is_revoked:
        raise PermissionDenied("Sertifikat ini sudah dicabut dan tidak bisa diunduh.")
    pdf = render_pdf(
        cert, request.build_absolute_uri(reverse("verify_certificate", args=[cert.number]))
    )
    resp = HttpResponse(pdf, content_type="application/pdf")
    disposition = "attachment" if request.GET.get("download") else "inline"
    resp["Content-Disposition"] = f'{disposition}; filename="sertifikat-{cert.number}.pdf"'
    return resp


def verify_certificate(request, number):
    """Halaman publik (tanpa login) untuk mengecek keaslian sertifikat."""
    number = number.replace("\x00", "")
    cert = Certificate.objects.select_related(
        "member__user_id", "member__course_id__teacher"
    ).filter(number=number).first()
    ctx = {"number": number, "cert": cert}
    if cert:
        ctx.update(
            student_name=full_name(cert.member.user_id),
            course=cert.member.course_id,
            teacher_name=full_name(cert.member.course_id.teacher),
            issued_date=tanggal_indonesia(cert.issued_at),
            revoked_date=tanggal_indonesia(cert.revoked_at) if cert.revoked_at else "",
        )
    return render(request, "core/verify.html", ctx, status=200 if cert else 404)


# ---------------------------------------------------------------- pengajar

@teacher_required
def teacher_dashboard(request):
    # Semua hitungan dikerjakan database dalam 1 query (annotate),
    # bukan 2 query COUNT per kursus di dalam loop (N+1).
    courses = list(
        Course.objects.filter(teacher=request.user)
        .annotate(
            content_count=Count("contents", distinct=True),
            student_count=Count("members", filter=Q(members__roles="std"), distinct=True),
            cert_count=Count("members__certificate", distinct=True),
        )
        .order_by("-created_at")
    )
    return render(request, "core/teacher_dashboard.html", {
        "courses": courses,
        "total_students": sum(c.student_count for c in courses),
        "total_certs": sum(c.cert_count for c in courses),
    })


@teacher_required
def teacher_course_create(request):
    form = CourseForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        course = form.save(commit=False)
        course.teacher = request.user
        course.save()
        messages.success(request, f"Kursus {course.name} berhasil dibuat. Tambahkan materinya sekarang.")
        return redirect("teacher_course", course_id=course.id)
    return render(request, "core/teacher_course_form.html", {"form": form})


@teacher_required
def teacher_course(request, course_id):
    course = get_own_course(request, course_id)
    form = ContentForm(request.POST or None, request.FILES or None, course=course)
    if request.method == "POST" and form.is_valid():
        content = form.save(commit=False)
        content.course_id = course
        content.save()
        messages.success(request, f"Materi \"{content.name}\" ditambahkan.")
        return redirect("teacher_course", course_id=course.id)

    members = (
        CourseMember.objects.filter(course_id=course, roles="std")
        .select_related("user_id", "certificate")
        .order_by("user_id__username")
    )
    members = progress_for(members)
    contents = flatten_contents(CourseContent.objects.filter(course_id=course).order_by("id"))
    return render(request, "core/teacher_course.html", {
        "course": course, "members": members, "contents": contents, "form": form,
        "cert_count": sum(1 for m in members if m.cert),
    })


@require_POST
@teacher_required
def teacher_content_delete(request, content_id):
    content = get_object_or_404(CourseContent, pk=content_id)
    course = get_own_course(request, content.course_id_id)
    try:
        name = content.name
        content.delete()
        messages.success(request, f"Materi \"{name}\" dihapus.")
    except RestrictedError:
        messages.error(request, "Materi ini punya sub-materi. Hapus sub-materinya dulu.")
    return redirect("teacher_course", course_id=course.id)