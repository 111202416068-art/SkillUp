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
    member = models.OneToOneField(
        CourseMember,
        verbose_name="peserta",
        on_delete=models.CASCADE,
        related_name="certificate",
    )
    number = models.CharField("nomor sertifikat", max_length=50, unique=True)
    issued_at = models.DateTimeField("diterbitkan pada", auto_now_add=True)

    class Meta:
        verbose_name = "Sertifikat"
        verbose_name_plural = "Sertifikat"

    def __str__(self) -> str:
        return self.number

    @staticmethod
    def make_number(member):
        year = timezone.now().year
        return f"SKILLUP-{year}-C{member.course_id_id:03d}-M{member.id:05d}"