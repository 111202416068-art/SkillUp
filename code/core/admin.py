from django.contrib import admin
from .models import Course, CourseMember, CourseContent, Comment

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'price', 'teacher', 'created_at')
    search_fields = ('name', 'description')
    list_filter = ('created_at', 'teacher')

@admin.register(CourseMember)
class CourseMemberAdmin(admin.ModelAdmin):
    list_display = ('course_id', 'user_id', 'roles', 'created_at')
    list_filter = ('roles', 'course_id')
    search_fields = ('user_id__username',)

@admin.register(CourseContent)
class CourseContentAdmin(admin.ModelAdmin):
    list_display = ('name', 'course_id', 'parent_id', 'created_at')
    # __str__ konten memanggil course_id; untuk induk (parent_id) perlu course-nya juga
    list_select_related = ('course_id', 'parent_id__course_id')
    list_filter = ('course_id',)
    search_fields = ('name', 'description')

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('comment', 'content_id', 'member_id', 'created_at')
    # str(content_id) -> course; str(member_id) -> course + user. Tanpa ini = N+1 bersarang.
    list_select_related = ('content_id__course_id', 'member_id__course_id', 'member_id__user_id')
    search_fields = ('comment',)
    list_filter = ('created_at',)

from .models import BlacklistedToken, ContentCompletion, Certificate


@admin.register(ContentCompletion)
class ContentCompletionAdmin(admin.ModelAdmin):
    list_display = ('member', 'content', 'completed_at')
    list_select_related = ('member__course_id', 'member__user_id', 'content__course_id')
    list_filter = ('content__course_id',)


@admin.register(Certificate)
class CertificateAdmin(admin.ModelAdmin):
    list_display = ('number', 'member', 'status', 'issued_at')
    list_select_related = ('member__course_id', 'member__user_id')
    list_filter = ('status',)
    search_fields = ('number', 'member__user_id__username')
    readonly_fields = ('number', 'revoked_at', 'revoked_by')
    actions = ['cabut_sertifikat']

    @admin.action(description='Cabut sertifikat terpilih')
    def cabut_sertifikat(self, request, queryset):
        from .certificate_service import revoke
        n = 0
        for cert in queryset.exclude(status=Certificate.STATUS_REVOKED):
            revoke(cert, request.user, 'Dicabut oleh admin')
            n += 1
        self.message_user(request, f'{n} sertifikat dicabut.')



@admin.register(BlacklistedToken)
class BlacklistedTokenAdmin(admin.ModelAdmin):
    list_display = ('jti', 'token_type', 'user', 'expires_at', 'created_at')
    list_filter = ('token_type',)
    readonly_fields = ('jti', 'token_type', 'user', 'expires_at', 'created_at')

    def has_add_permission(self, request):
        return False
