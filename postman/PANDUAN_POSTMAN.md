# Panduan Postman - SkillUp API v4

## Import
1. Buka Postman, klik **Import**, pilih `SkillUp_API_v4.postman_collection.json` dan `SkillUp_Local.postman_environment.json`.
2. Pilih environment **SkillUp Local** (pojok kanan atas).
3. Isi variabel environment:
   - `host` dan `base_url`: `http://localhost:8001` dan `http://localhost:8001/api/v4` (Docker lokal). Untuk server hosting, ganti dengan alamat hosting.
   - `admin_username` dan `admin_password`: akun admin. Buat dulu dengan
     `docker compose exec django python manage.py createsuperuser`.
   - `expired_token`: token kedaluwarsa untuk skenario 2.16. Buat dengan
     `docker compose exec django python manage.py make_expired_token <username_admin>` lalu tempel hasilnya (hanya berfungsi saat DJANGO_DEBUG=True).

## Menjalankan
- Klik kanan collection, **Run collection**, biarkan urutan folder 0 sampai 9 (skenario saling bergantung), lalu **Run**.
- Token, id, dan nomor sertifikat tersimpan otomatis di environment oleh skrip tes, jadi tidak perlu disalin manual.
- Username dibuat unik per run (`run_id`), jadi collection bisa dijalankan berulang kali.

## Lewat terminal (opsional)
```
npm install -g newman
newman run SkillUp_API_v4.postman_collection.json -e SkillUp_Local.postman_environment.json \
  --env-var admin_username=admin --env-var admin_password=PASSWORD_ADMIN \
  --env-var expired_token=TOKEN_KEDALUWARSA
```

## Isi
10 folder, 122 request: Persiapan, Register, Login & Token (termasuk logout dan token kedaluwarsa), Role & Authorization, Courses, Materi, Enrollment & Progres, Komentar, Sertifikat, Error handling & Keamanan akun.
Tiap request berisi deskripsi (Tujuan dan Hasil yang diharapkan) serta skrip tes otomatis.
