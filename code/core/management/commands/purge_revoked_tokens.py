from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import BlacklistedToken


class Command(BaseCommand):
    help = "Hapus catatan token yang dicabut dan sudah kedaluwarsa (tidak berbahaya, hanya merapikan tabel)."

    def handle(self, *args, **options):
        deleted, _ = BlacklistedToken.objects.filter(expires_at__lt=timezone.now()).delete()
        self.stdout.write(self.style.SUCCESS(f"{deleted} catatan token kedaluwarsa dihapus."))
