# Catatan Perubahan oleh Anggota 2 (untuk Anggota 1 dan 3)

## Untuk Anggota 1 (database, model, hosting)
- Migrasi baru (hanya menambah, aman untuk data lama; sudah dicoba di PostgreSQL 16 di atas hasil restore `backup.sql`):
  - `0008_certificate_status_course_signature`: `Certificate.status/revoked_at/revoked_reason/revoked_by`, `Course.signature`.
  - `0009_blacklisted_token`: tabel `BlacklistedToken` (daftar token yang sudah logout). Bersihkan berkala: `python manage.py purge_revoked_tokens`.
- `Certificate.make_number` menambahkan 8 karakter acak di akhir nomor agar tidak bisa ditebak. Sertifikat lama tetap memakai nomor lama.
- `docker-compose.yml` menjalankan `migrate` otomatis. `backup.sql` hanya sampai migrasi 0006 (terbukti saat restore), jadi `migrate` wajib.
- Secret dan kredensial dibaca dari `.env` (lihat `.env.example`). Key JWT tidak ada di repo: jalankan
  `docker compose exec django python manage.py make_jwt_key` di tiap mesin. Untuk hosting tanpa file, isi env
  `JWT_PRIVATE_KEY` dan `JWT_PUBLIC_KEY` (baris baru ditulis `\n`).
- Production: `DJANGO_DEBUG=False` wajib `DJANGO_SECRET_KEY` dan `DJANGO_ALLOWED_HOSTS`. Di hosting HTTPS aktifkan `DJANGO_HTTPS=True`
  (redirect SSL, cookie aman, HSTS); `check --deploy` lalu bersih kecuali saran opsional HSTS preload.
- Silk hanya aktif saat `DJANGO_DEBUG=True` dan hanya bisa dibuka staff.
- File media (gambar kursus, tanda tangan) belum disajikan di production; perlu volume/storage saat hosting.
- Font sertifikat (OFL) ada di `core/static/core/fonts`; jalankan `collectstatic` di production agar pratinjau HTML memuatnya.

## Untuk Anggota 3 (throttling, pagination, filtering, sorting, unit testing, dokumentasi)
- Kontrak list API v4: `{items, total, per_page}` dengan `skip` dan `limit` (maks 100), `order_by("id")`.
  Filter/sort kursus: `search`, `price`, `sort` (sama dengan v2).
- Throttling belum dipasang di v4. Titik prioritas: `POST /auth/sign-in`, `/auth/register`, `/auth/token-refresh` (`core/apiv4/auth.py`).
- Tes baru: `test_apiv4` (60), `test_certificates_api` (25), `test_apiv4_edge` (8, input ekstrem). Total suite proyek: 133 tes, lulus di SQLite dan PostgreSQL 16.
- Dokumentasi PDF: gunakan `docs/HASIL_UJI_POSTMAN.md` (tabel hasil uji), Swagger `/api/v4/docs`, dan daftar tangkapan layar dari Anggota 2.
- Perintah bantu: `purge_revoked_tokens`, `make_expired_token <username>`, `attach_demo_signature` (tanda tangan contoh untuk demo).
