from django.contrib.auth import views as auth_views
from django.urls import path
from . import views, portal, profiling_views

urlpatterns = [
    path('', views.core, name='core'),
    path('core/', views.core, name='core'),
    path("insert-user/", views.insert_user, name="insert_user"),
    path("insert-course/", views.insert_course, name="insert_course"),

    path("users/", views.user_list, name="user_list"),
    path("users/json/", views.user_json, name="user_json"),
    path("users/<int:pk>/", views.user_detail, name="user_detail"),
    path("search-user/", views.search_user, name="search_user"),
    path("update-user/<int:pk>/", views.update_user, name="update_user"),
    path("delete-user/<int:pk>/", views.delete_user, name="delete_user"),
    path("delete-courses/", views.delete_all_courses, name="delete_all_courses"),

    path('statistik/', views.statistik, name='statistik'),
    path('statistik-api/', views.statistik_from_api, name='statistik_api'),
    path('course-stat/', views.courseStat, name='course_stat'),
    path('user-stats/', views.userStatistics, name='userStatistics'),
    path(
        
        "delete-users-except/<int:pk>/",
        views.delete_users_except,
        name="delete_users_except",


    ),

    # --- Query relasional (Materi 6) ---
    path("all-courses/", views.allCourse, name="all_courses"),
    path("user-courses/", views.userCourses, name="user_courses"),
    path("courses-member-stat/", views.courseMemberStat, name="courses_member_stat"),

    # --- Profiling & optimasi ORM (Materi 7): baseline vs optimized ---
    path("all-courses/optimized/", profiling_views.all_courses_optimized, name="all_courses_optimized"),
    path("course-contents/", profiling_views.course_contents, name="course_contents"),
    path("course-contents/optimized/", profiling_views.course_contents_optimized, name="course_contents_optimized"),
    path("course-summary/", profiling_views.course_summary, name="course_summary"),
    path("course-summary/optimized/", profiling_views.course_summary_optimized, name="course_summary_optimized"),

    # --- Autentikasi ---
    path("register/", portal.register_view, name="register"),
    path("login/", auth_views.LoginView.as_view(template_name="core/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("dashboard/", portal.dashboard, name="dashboard"),

    # --- Siswa ---
    path("siswa/", portal.student_dashboard, name="student_dashboard"),
    path("siswa/daftar/<int:course_id>/", portal.enroll, name="enroll"),
    path("siswa/kursus/<int:course_id>/", portal.student_course, name="student_course"),
    path("siswa/konten/<int:content_id>/selesai/", portal.toggle_complete, name="toggle_complete"),
    path("siswa/konten/<int:content_id>/komentar/", portal.add_comment, name="add_comment"),

    # --- Sertifikat ---
    path("siswa/kursus/<int:course_id>/sertifikat/ambil/", portal.claim_certificate, name="claim_certificate"),
    path("sertifikat/<str:number>/", portal.certificate_view, name="certificate_view"),
    path("sertifikat/<str:number>/pdf/", portal.certificate_pdf, name="certificate_pdf"),
    path("verifikasi/<str:number>/", portal.verify_certificate, name="verify_certificate"),

    # --- Pengajar ---
    path("pengajar/", portal.teacher_dashboard, name="teacher_dashboard"),
    path("pengajar/kursus/baru/", portal.teacher_course_create, name="teacher_course_create"),
    path("pengajar/kursus/<int:course_id>/", portal.teacher_course, name="teacher_course"),
    path("pengajar/konten/<int:content_id>/hapus/", portal.teacher_content_delete, name="teacher_content_delete"),

    # --- API v2 HTML Page ---
    path("courses-api/", views.courses_api_page, name="courses_api_page"),
]