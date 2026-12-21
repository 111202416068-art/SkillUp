import secrets
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Course(models.Model):
    name = models.CharField("nama matkul", max_length=100)
    description = models.TextField("deskripsi", default="-")
    price = models.IntegerField("harga", default=10000, validators=[MinValueValidator(0)])
    image = models.ImageField("gambar", null=True, blank=True)
    signature = models.ImageField(
        "tanda tangan pengajar", upload_to="signatures/", null=True, blank=True,
        help_text="Gambar tanda tangan resmi pengajar (PNG latar transparan disarankan). "
                  "Jika kosong, sertifikat menampilkan garis tanda tangan kosong.",
    )
    teacher = models.ForeignKey(
        User,
        verbose_name="pengajar",
        on_delete=models.RESTRICT,
        related_name="courses_taught",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Mata Kuliah"
        verbose_name_plural = "Mata Kuliah"

    def __str__(self) -> str:
        return self.name + " : " + str(self.price)


ROLE_OPTIONS = [("std", "Siswa"), ("ast", "Asisten")]


class CourseMember(models.Model):
    course_id = models.ForeignKey(
        Course,
        verbose_name="matkul",
        on_delete=models.RESTRICT,
        related_name="members",
    )
    user_id = models.ForeignKey(
        User,
        verbose_name="siswa",
        on_delete=models.RESTRICT,
        related_name="course_memberships",
    )
    roles = models.CharField("peran", max_length=3, choices=ROLE_OPTIONS, default="std")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Subscriber Matkul"
        verbose_name_plural = "Subscriber Matkul"
        constraints = [
            models.UniqueConstraint(
                fields=["course_id", "user_id"],
                name="unique_course_member_per_course",
            )
        ]

    def __str__(self) -> str:
        return str(self.course_id) + " : " + str(self.user_id)


class CourseContent(models.Model):
    name = models.CharField("judul konten", max_length=200)
    description = models.TextField("deskripsi", default="-")
    video_url = models.CharField("URL Video", max_length=200, null=True, blank=True)
    file_attachment = models.FileField("File", null=True, blank=True)
    course_id = models.ForeignKey(
        Course,
        verbose_name="matkul",
        on_delete=models.RESTRICT,
        related_name="contents",
    )
    parent_id = models.ForeignKey(
        "self",
        verbose_name="induk",
        on_delete=models.RESTRICT,
        null=True,
        blank=True,
        related_name="replies",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Konten Matkul"
        verbose_name_plural = "Konten Matkul"

    def clean(self):
        super().clean()
        if self.pk and self.parent_id_id == self.pk:
            raise ValidationError({"parent_id": "Konten tidak boleh menjadi induk bagi dirinya sendiri."})
        if self.parent_id_id and self.parent_id.course_id_id != self.course_id_id:
            raise ValidationError({"parent_id": "Konten induk harus berasal dari mata kuliah yang sama."})

    def __str__(self) -> str:
        return "[" + str(self.course_id) + "] " + self.name


class Comment(models.Model):
    content_id = models.ForeignKey(
        CourseContent,
        verbose_name="konten",
        on_delete=models.CASCADE,
        related_name="comments",
    )
    member_id = models.ForeignKey(
        CourseMember,
        verbose_name="pengguna",
        on_delete=models.CASCADE,
        related_name="comments",
    )
    comment = models.TextField("komentar")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Komentar"
        verbose_name_plural = "Komentar"

    def __str__(self) -> str:
        return "Komen: " + self.content_id.name + "-" + self.member_id.user_id.username


class ContentCompletion(models.Model):
    """Catatan bahwa seorang member sudah menyelesaikan satu konten."""
    member = models.ForeignKey(
        CourseMember,
        verbose_name="peserta",
        on_delete=models.CASCADE,
        related_name="completions",
    )
    content = models.ForeignKey(
        CourseContent,
        verbose_name="konten",
        on_delete=models.CASCADE,
        related_name="completed_by",
    )
    completed_at = models.DateTimeField("selesai pada", auto_now_add=True)

    class Meta:
        verbose_name = "Progres Konten"
        verbose_name_plural = "Progres Konten"
        unique_together = ("member", "content")

    def __str__(self) -> str:
        return str(self.member) + " -> " + self.content.name


class Certificate(models.Model):
    """Sertifikat penyelesaian kursus. Satu member maksimal satu sertifikat."""
    STATUS_ACTIVE = "active"
    STATUS_REVOKED = "revoked"
    STATUS_CHOICES = [(STATUS_ACTIVE, "Aktif"), (STATUS_REVOKED, "Dicabut")]

    member = models.OneToOneField(
        CourseMember,
        verbose_name="peserta",
        on_delete=models.CASCADE,
        related_name="certificate",
    )
    number = models.CharField("nomor sertifikat", max_length=50, unique=True)
    issued_at = models.DateTimeField("diterbitkan pada", auto_now_add=True)
    status = models.CharField("status", max_length=10, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    revoked_at = models.DateTimeField("dicabut pada", null=True, blank=True)
    revoked_reason = models.CharField("alasan pencabutan", max_length=200, blank=True)
    revoked_by = models.ForeignKey(
        User, verbose_name="dicabut oleh", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )

    class Meta:
        verbose_name = "Sertifikat"
        verbose_name_plural = "Sertifikat"

    def __str__(self) -> str:
        return self.number

    @property
    def is_revoked(self) -> bool:
        return self.status == self.STATUS_REVOKED

    @staticmethod
    def make_number(member):
        """Nomor unik + akhiran acak 8 karakter supaya tidak bisa ditebak/di-enumerasi
        lewat halaman verifikasi publik."""
        year = timezone.now().year
        suffix = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(8))
        return f"SKILLUP-{year}-C{member.course_id_id:03d}-M{member.id:05d}-{suffix}"


class BlacklistedToken(models.Model):
    """Daftar token JWT yang sudah dicabut (logout). JWT bersifat stateless, jadi server
    menyimpan `jti` token yang dibatalkan sampai token itu kedaluwarsa dengan sendirinya.
    Baris yang sudah kedaluwarsa aman dihapus: `python manage.py purge_revoked_tokens`."""
    jti = models.CharField("jti token", max_length=64, unique=True)
    token_type = models.CharField("jenis token", max_length=10)
    user = models.ForeignKey(User, verbose_name="pengguna", on_delete=models.CASCADE, related_name="+")
    expires_at = models.DateTimeField("kedaluwarsa pada", db_index=True)
    created_at = models.DateTimeField("dicabut pada", auto_now_add=True)

    class Meta:
        verbose_name = "Token dicabut"
        verbose_name_plural = "Token dicabut"

    def __str__(self) -> str:
        return f"{self.token_type}:{self.jti[:8]}"
