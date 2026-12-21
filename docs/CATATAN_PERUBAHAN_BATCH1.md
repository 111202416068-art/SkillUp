# Catatan Perubahan Batch 1 (untuk Anggota 1)

Dikerjakan oleh Anggota 2 saat audit fondasi. Tidak ada perubahan model/migrasi.

| File | Perubahan | Alasan |
|---|---|---|
| code/simplelms/settings.py | SECRET_KEY, DEBUG, ALLOWED_HOSTS, kredensial DB dibaca dari environment. Production (DEBUG=False) menolak jalan tanpa DJANGO_SECRET_KEY. Silk hanya aktif saat DEBUG. Blok REST_FRAMEWORK dihapus. | Secret tidak boleh di repo; siap hosting |
| code/simplelms/urls.py | URL /silk/ hanya didaftarkan jika silk terpasang | Silk dimatikan di production |
| docker-compose.yml | Menjalankan `migrate` sebelum server, nilai dari .env, healthcheck Postgres | backup.sql baru sampai migrasi 0006; 0007 harus diterapkan |
| code/requirements.txt | Versi dipin sesuai yang diuji; tambah PyJWT, qrcode, gunicorn | Build reproducible; qrcode untuk sertifikat, gunicorn untuk hosting |
| .gitignore, .env.example | Baru | Mencegah secret ter-commit |
| code/simplelms/local_settings.py | Dihapus | Tidak pernah diimpor |
| django-ninja-simple-jwt (root) | Dihapus | File nyasar |

## Wajib setelah merge
1. `git rm --cached code/jwt-signing.pem code/jwt-signing.pub`
2. Buat key JWT baru: `docker compose exec django python manage.py make_jwt_key`
3. Salin `.env.example` ke `.env`, isi SECRET_KEY dan password baru.
