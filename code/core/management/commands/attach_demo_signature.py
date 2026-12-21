"""Memasang gambar tanda tangan CONTOH (goresan abstrak) ke kursus yang belum punya tanda tangan.

Hanya untuk demonstrasi/uji tampilan sertifikat. Untuk penggunaan sebenarnya, ganti dengan tanda tangan
resmi pengajar lewat admin (Mata Kuliah > tanda tangan pengajar) atau form buat kursus."""
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand

from core.models import Course

DEMO = Path(settings.BASE_DIR) / "core" / "static" / "core" / "img" / "signature-demo.png"


class Command(BaseCommand):
    help = "Pasang tanda tangan contoh ke kursus yang belum punya (gunakan --all untuk menimpa semua)."

    def add_arguments(self, parser):
        parser.add_argument("--all", action="store_true", help="timpa juga kursus yang sudah punya tanda tangan")

    def handle(self, *args, **options):
        data = DEMO.read_bytes()
        qs = Course.objects.all() if options["all"] else Course.objects.filter(signature="") | Course.objects.filter(signature__isnull=True)
        n = 0
        for course in qs.distinct():
            course.signature.save(f"signature-demo-{course.id}.png", ContentFile(data), save=True)
            n += 1
        self.stdout.write(self.style.SUCCESS(f"Tanda tangan contoh dipasang ke {n} kursus."))
        self.stdout.write("Catatan: ini hanya placeholder demonstrasi; ganti dengan tanda tangan resmi sebelum dipakai sungguhan.")
