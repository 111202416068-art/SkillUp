# Catatan Batch 2 (API v4) - untuk Anggota 1 dan 3

Dikerjakan Anggota 2. Tidak ada perubahan model/migrasi (Anggota 1 tidak perlu migrasi baru).

## Kontrak bersama
- Semua endpoint list memakai format `{ "items": [...], "total": n, "per_page": n }` dengan query `skip` dan `limit` (maks 100), sama dengan API v2.
- Daftar kursus memakai `search`, `price`, `sort` (id, name, price, awalan `-` = turun) sama dengan API v2.
- Semua list sudah `order_by("id")` supaya halaman stabil.
- Error selalu `{"detail": "..."}` (422 dari validasi schema berupa daftar).

## Untuk Anggota 3
- Throttling belum dipasang di v4. Titik yang paling perlu: `POST /auth/sign-in`, `POST /auth/register`, `POST /auth/token-refresh` (file core/apiv4/auth.py).
- Tes API ada di core/test_apiv4.py (52 tes). Tes membuat key RSA sendiri, jadi tidak butuh jwt-signing.pem.
- Filtering/sorting tambahan untuk users/comments/members bisa ditambah di core/apiv4/*.py memakai fungsi `paginate()` di common.py.

## Untuk Anggota 1
- core/schemas.py: `is_staff` dihapus dari UserUpdateSchema (API v3) karena user biasa bisa menjadikan dirinya admin lewat PUT /api/v3/users/{id}.
- settings.py: blok NINJA_SIMPLE_JWT (access 15 menit, refresh 7 hari). Untuk hosting tanpa file key, isi env JWT_PRIVATE_KEY dan JWT_PUBLIC_KEY (baris baru ditulis \n).
- Menghapus user/kursus yang masih punya relasi RESTRICT sekarang membalas 409, bukan 500.
