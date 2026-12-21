"""Membuat access token yang SUDAH kedaluwarsa, khusus untuk menguji penolakan token kedaluwarsa
di Postman (tidak bisa dibuat dari Postman tanpa kunci privat). Hanya untuk development."""
import time
from uuid import uuid4

import jwt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from ninja_simple_jwt.jwt.key_retrieval import InMemoryJwtKeyPair


class Command(BaseCommand):
    help = "Cetak access token kedaluwarsa untuk username tertentu (hanya saat DEBUG=True)."

    def add_arguments(self, parser):
        parser.add_argument("username")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Perintah ini hanya boleh dipakai saat DJANGO_DEBUG=True.")
        user = get_user_model().objects.filter(username=options["username"]).first()
        if user is None:
            raise CommandError("User tidak ditemukan.")
        token = jwt.encode(
            {"user_id": user.id, "jti": uuid4().hex, "token_type": "access", "exp": int(time.time()) - 3600},
            InMemoryJwtKeyPair.private_key, algorithm="RS256",
        )
        self.stdout.write(token)
