# Hasil Pengujian API SkillUp v4 (Postman / Newman)

Pengujian dijalankan dengan **Newman** (runner resmi Postman) memakai `SkillUp_API_v4.postman_collection.json` terhadap server Django lokal (Django 6.1.4, PostgreSQL 16 hasil restore backup.sql + migrasi 0007-0009, runserver) pada 21 Desember 2026. Ringkasan: **122 request, 151 asersi, 0 gagal**, rata-rata waktu respons 107 ms.

> Ini hasil uji di lingkungan pengembang. Untuk laporan akhir, jalankan ulang collection yang sama pada server Docker/hosting kelompok dan lampirkan tangkapan layar Postman Runner.


## 0. Persiapan

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 0.1 | Server hidup & buat run_id. Memastikan server berjalan dan membuat run_id unik agar username tidak bentrok di setiap run. | GET | `/api/v4/courses` | - | `-` | 200 OK; katalog publik dapat dibaca tanpa token; format items/total/per_page. | 200 OK | Sesuai harapan |
| 0.2 | Dokumentasi Swagger tersedia. Memastikan dokumentasi otomatis (Swagger) dapat dibuka. | GET | `/api/v4/docs` | - | `-` | 200 OK (halaman HTML Swagger). | 200 OK | Sesuai harapan |

## 1. Register

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 1.1 | Register siswa A. Mendaftarkan akun siswa baru. | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "siswaa{{run_id}}", "password": "Siswa2026Aman", "email": "si…` | 201 Created; password tidak dikembalikan; is_staff=false. | 201 Created | Sesuai harapan |
| 1.2 | Register siswa B. Akun siswa kedua (dipakai untuk uji akses lintas pengguna). | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "siswab{{run_id}}", "password": "Siswa2026Aman", "email": "si…` | 201 Created. | 201 Created | Sesuai harapan |
| 1.3 | Register calon pengajar. Akun biasa yang nanti ditunjuk admin sebagai pengajar. | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "guru{{run_id}}", "password": "Siswa2026Aman", "email": "guru…` | 201 Created; belum menjadi pengajar. | 201 Created | Sesuai harapan |
| 1.4 | Register username duplikat. Username tidak boleh sama. | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "siswaa{{run_id}}", "password": "Siswa2026Aman", "email": "la…` | 409 Conflict. | 409 Conflict | Sesuai harapan |
| 1.5 | Register email duplikat. Email tidak boleh sama. | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "baru{{run_id}}", "password": "Siswa2026Aman", "email": "sisw…` | 409 Conflict. | 409 Conflict | Sesuai harapan |
| 1.6 | Register password lemah (tanpa angka). Validasi password: minimal huruf dan angka. | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "lemah{{run_id}}", "password": "hurufsajaaaa", "email": "lema…` | 422 Unprocessable Entity. | 422 Unprocessable Entity | Sesuai harapan |
| 1.7 | Register username terlalu pendek. Validasi username minimal 5 karakter. | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "abc", "password": "Siswa2026Aman", "email": "abc@contoh.id",…` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 1.8 | Register email tidak valid. Validasi format email. | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "emailx{{run_id}}", "password": "Siswa2026Aman", "email": "bu…` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 1.9 | Register field wajib hilang. Request tidak lengkap ditolak. | POST | `/api/v4/auth/register` | Content-Type: application/json | `{"username": "kosong{{run_id}}"}` | 422. | 422 Unprocessable Entity | Sesuai harapan |

## 2. Login & Token

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 2.1 | Sign-in siswa A. Login dan mendapatkan access + refresh token. | POST | `/api/v4/auth/sign-in` | Content-Type: application/json | `{"username": "{{student_username}}", "password": "Siswa2026Aman"}` | 200; berisi access, refresh, token_type=bearer. | 200 OK | Sesuai harapan |
| 2.2 | Sign-in siswa B. Login siswa kedua. | POST | `/api/v4/auth/sign-in` | Content-Type: application/json | `{"username": "{{student2_username}}", "password": "Siswa2026Aman"}` | 200. | 200 OK | Sesuai harapan |
| 2.3 | Sign-in calon pengajar. Login calon pengajar. | POST | `/api/v4/auth/sign-in` | Content-Type: application/json | `{"username": "{{teacher_username}}", "password": "Siswa2026Aman"}` | 200. | 200 OK | Sesuai harapan |
| 2.4 | Sign-in admin. Login admin (akun admin dibuat lewat createsuperuser). | POST | `/api/v4/auth/sign-in` | Content-Type: application/json | `{"username": "{{admin_username}}", "password": "{{admin_password}}"}` | 200. | 200 OK | Sesuai harapan |
| 2.5 | Sign-in password salah. Kredensial salah ditolak tanpa membocorkan apakah username ada. | POST | `/api/v4/auth/sign-in` | Content-Type: application/json | `{"username": "{{student_username}}", "password": "SalahBanget123"}` | 401; detail 'Username atau password salah'. | 401 Unauthorized | Sesuai harapan |
| 2.6 | /auth/me tanpa token. Endpoint terproteksi menolak request tanpa token. | GET | `/api/v4/auth/me` | - | `-` | 401 Unauthorized. | 401 Unauthorized | Sesuai harapan |
| 2.7 | /auth/me siswa. Mengambil identitas user yang sedang login. | GET | `/api/v4/auth/me` | Authorization: Bearer {{student_access}} | `-` | 200; username sesuai; is_teacher=false; tanpa password. | 200 OK | Sesuai harapan |
| 2.8 | /auth/me token ngawur. Token tidak valid ditolak. | GET | `/api/v4/auth/me` | Authorization: Bearer ini.bukan.jwt | `-` | 401. | 401 Unauthorized | Sesuai harapan |
| 2.9 | Refresh token dipakai sebagai access token. Refresh token tidak boleh dipakai untuk mengakses API. | GET | `/api/v4/auth/me` | Authorization: Bearer {{student_refresh}} | `-` | 401. | 401 Unauthorized | Sesuai harapan |
| 2.10 | Token refresh. Menukar refresh token dengan access token baru. | POST | `/api/v4/auth/token-refresh` | Content-Type: application/json | `{"refresh": "{{student_refresh}}"}` | 200; berisi access baru. | 200 OK | Sesuai harapan |
| 2.11 | /auth/me dengan access token hasil refresh. Access token hasil refresh berfungsi. | GET | `/api/v4/auth/me` | Authorization: Bearer {{student_access}} | `-` | 200. | 200 OK | Sesuai harapan |
| 2.12 | Token refresh memakai access token. Access token tidak boleh dipakai untuk refresh. | POST | `/api/v4/auth/token-refresh` | Content-Type: application/json | `{"refresh": "{{student_access}}"}` | 401. | 401 Unauthorized | Sesuai harapan |
| 2.13 | Token refresh ngawur. Refresh token palsu ditolak. | POST | `/api/v4/auth/token-refresh` | Content-Type: application/json | `{"refresh": "ngawur"}` | 401. | 401 Unauthorized | Sesuai harapan |
| 2.14 | Ganti password: password lama salah. Ganti password wajib memverifikasi password lama. | POST | `/api/v4/auth/change-password` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"old_password": "SalahLama123", "new_password": "PasswordBaru2026"}` | 400. | 400 Bad Request | Sesuai harapan |
| 2.15 | Ganti password: password baru lemah. Password baru harus memenuhi aturan. | POST | `/api/v4/auth/change-password` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"old_password": "Siswa2026Aman", "new_password": "pendek"}` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 2.16 | Token kedaluwarsa. Access token yang sudah lewat masa berlaku ditolak. Token dibuat dengan: python manage.py make_expired_token <username> (isi ke variabel expired_token). | GET | `/api/v4/auth/me` | Authorization: Bearer {{expired_token}} | `-` | 401 Unauthorized. | 401 Unauthorized | Sesuai harapan |
| 2.17 | Sign-in siswa A dari perangkat kedua. Sesi kedua untuk menguji logout per sesi. | POST | `/api/v4/auth/sign-in` | Content-Type: application/json | `{"username": "{{student_username}}", "password": "Siswa2026Aman"}` | 200. | 200 OK | Sesuai harapan |
| 2.18 | Logout tanpa token. Logout wajib login. | POST | `/api/v4/auth/logout` | Content-Type: application/json | `{"refresh": "{{dev_refresh}}"}` | 401. | 401 Unauthorized | Sesuai harapan |
| 2.19 | Logout dengan refresh token milik orang lain. Tidak boleh mencabut token milik pengguna lain. | POST | `/api/v4/auth/logout` | Content-Type: application/json; Authorization: Bearer {{dev_access}} | `{"refresh": "{{student2_refresh}}"}` | 400; tidak ada token yang dicabut. | 400 Bad Request | Sesuai harapan |
| 2.20 | Logout. Mencabut access dan refresh token sesi ini. | POST | `/api/v4/auth/logout` | Content-Type: application/json; Authorization: Bearer {{dev_access}} | `{"refresh": "{{dev_refresh}}"}` | 200. | 200 OK | Sesuai harapan |
| 2.21 | Access token setelah logout. Access token yang dicabut langsung ditolak walau belum kedaluwarsa. | GET | `/api/v4/auth/me` | Authorization: Bearer {{dev_access}} | `-` | 401. | 401 Unauthorized | Sesuai harapan |
| 2.22 | Refresh token setelah logout. Refresh token yang dicabut tidak bisa dipakai lagi. | POST | `/api/v4/auth/token-refresh` | Content-Type: application/json | `{"refresh": "{{dev_refresh}}"}` | 401. | 401 Unauthorized | Sesuai harapan |
| 2.23 | Sesi lain tidak terpengaruh logout. Logout hanya mencabut sesi yang bersangkutan. | GET | `/api/v4/auth/me` | Authorization: Bearer {{student_access}} | `-` | 200. | 200 OK | Sesuai harapan |

## 3. Role & Authorization

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 3.1 | Siswa melihat daftar user. Daftar user hanya untuk admin. | GET | `/api/v4/users` | Authorization: Bearer {{student_access}} | `-` | 403 Forbidden. | 403 Forbidden | Sesuai harapan |
| 3.2 | Admin melihat daftar user. Admin boleh; response berpagination dan tanpa password. | GET | `/api/v4/users?skip=0&limit=5` | Authorization: Bearer {{admin_access}} | `-` | 200; items maks 5; tidak ada field password. | 200 OK | Sesuai harapan |
| 3.3 | Siswa membuka data user lain (IDOR). Mencegah akses data milik pengguna lain. | GET | `/api/v4/users/{{teacher_id}}` | Authorization: Bearer {{student_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 3.4 | Siswa membuka data dirinya. Pengguna boleh melihat datanya sendiri. | GET | `/api/v4/users/{{student_id}}` | Authorization: Bearer {{student_access}} | `-` | 200. | 200 OK | Sesuai harapan |
| 3.5 | Admin membuka data user mana pun. Admin boleh melihat user mana pun. | GET | `/api/v4/users/{{student_id}}` | Authorization: Bearer {{admin_access}} | `-` | 200. | 200 OK | Sesuai harapan |
| 3.6 | Siswa mencoba menjadi admin (is_staff=true). Uji privilege escalation: field is_staff harus diabaikan. | PATCH | `/api/v4/users/{{student_id}}` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"is_staff": true, "first_name": "SiswaBaru"}` | 200; first_name berubah, is_staff tetap false. | 200 OK | Sesuai harapan |
| 3.7 | Siswa mengubah is_active. Hanya admin yang boleh mengubah status aktif. | PATCH | `/api/v4/users/{{student_id}}` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"is_active": false}` | 403. | 403 Forbidden | Sesuai harapan |
| 3.8 | Siswa mengubah data user lain. Mencegah perubahan data orang lain. | PATCH | `/api/v4/users/{{teacher_id}}` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"first_name": "Hack"}` | 403. | 403 Forbidden | Sesuai harapan |
| 3.9 | Siswa membuat kursus. Hanya pengajar/admin yang boleh membuat kursus. | POST | `/api/v4/courses` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"name": "Kursus Siswa", "price": 1000}` | 403. | 403 Forbidden | Sesuai harapan |
| 3.10 | Admin membuat kursus untuk pengajar. Admin menunjuk pengajar lewat teacher_id (cara pengajar pertama dibuat). | POST | `/api/v4/courses` | Content-Type: application/json; Authorization: Bearer {{admin_access}} | `{"name": "Pemrograman Sisi Server {{run_id}}", "description": "Kursus uji …` | 201; teacher.id = pengajar. | 201 Created | Sesuai harapan |
| 3.11 | Pengajar kini terdeteksi sebagai teacher. Role teacher diturunkan dari kursus yang diajar. | GET | `/api/v4/auth/me` | Authorization: Bearer {{teacher_access}} | `-` | 200; is_teacher=true; is_staff=false. | 200 OK | Sesuai harapan |
| 3.12 | Pengajar membuat kursus sendiri. Pengajar membuat kursus atas namanya sendiri. | POST | `/api/v4/courses` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "Kursus Sementara {{run_id}}", "description": "akan dihapus", "pr…` | 201; teacher = pengajar. | 201 Created | Sesuai harapan |
| 3.13 | Pengajar membuat kursus atas nama orang lain. Hanya admin yang boleh menunjuk pengajar lain. | POST | `/api/v4/courses` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "Curang", "teacher_id": "{{student_id}}"}` | 403. | 403 Forbidden | Sesuai harapan |

## 4. Courses (CRUD)

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 4.1 | Katalog dengan pencarian. Katalog publik, pencarian nama. | GET | `/api/v4/courses?search=Sisi%20Server&limit=5` | - | `-` | 200; hasil memuat kursus uji. | 200 OK | Sesuai harapan |
| 4.2 | Katalog diurutkan harga turun. Sorting. | GET | `/api/v4/courses?sort=-price` | - | `-` | 200; harga terurut menurun. | 200 OK | Sesuai harapan |
| 4.3 | Detail kursus. Detail kursus (publik). | GET | `/api/v4/courses/{{course_id}}` | - | `-` | 200; memuat teacher. | 200 OK | Sesuai harapan |
| 4.4 | Detail kursus tidak ada. Resource tidak ada. | GET | `/api/v4/courses/999999` | - | `-` | 404. | 404 Not Found | Sesuai harapan |
| 4.5 | Siswa mengubah kursus. Hanya pemilik/admin yang boleh mengubah. | PUT | `/api/v4/courses/{{course_id}}` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"name": "Diretas", "description": "x", "price": 1}` | 403. | 403 Forbidden | Sesuai harapan |
| 4.6 | Pengajar pemilik mengubah kursus. Pemilik boleh mengubah. | PUT | `/api/v4/courses/{{course_id}}` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "Pemrograman Sisi Server {{run_id}}", "description": "Deskripsi d…` | 200; harga 75000. | 200 OK | Sesuai harapan |
| 4.7 | Validasi: harga negatif. Validasi input. | POST | `/api/v4/courses` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "X", "price": -5}` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 4.8 | Validasi: nama kosong. Validasi input. | POST | `/api/v4/courses` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "   "}` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 4.9 | Siswa menghapus kursus. Hanya pemilik/admin boleh menghapus. | DELETE | `/api/v4/courses/{{course2_id}}` | Authorization: Bearer {{student_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 4.10 | Pengajar menghapus kursus kosong. Pemilik menghapus kursusnya yang belum punya materi/peserta. | DELETE | `/api/v4/courses/{{course2_id}}` | Authorization: Bearer {{teacher_access}} | `-` | 204 No Content. | 204 No Content | Sesuai harapan |
| 4.11 | Kursus yang dihapus tidak ada lagi. Verifikasi penghapusan. | GET | `/api/v4/courses/{{course2_id}}` | - | `-` | 404. | 404 Not Found | Sesuai harapan |
| 4.12 | Validasi: harga melebihi batas. Angka di luar rentang database ditolak dengan 422, bukan error 500. | POST | `/api/v4/courses` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "X", "price": 99999999999}` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 4.13 | Pagination: offset sangat besar. Offset ekstrem tidak membuat server error. | GET | `/api/v4/courses?skip=99999999999999999999` | - | `-` | 200; items kosong. | 200 OK | Sesuai harapan |

## 5. Materi (Course Content)

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 5.1 | Pengajar membuat Bab 1. Pemilik menambah materi. | POST | `/api/v4/courses/{{course_id}}/contents` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "Bab 1 Pengenalan", "description": "Materi pengantar", "video_url…` | 201. | 201 Created | Sesuai harapan |
| 5.2 | Pengajar membuat Sub-bab 1.1. Materi bertingkat dengan parent_id. | POST | `/api/v4/courses/{{course_id}}/contents` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "Sub 1.1 Setup", "description": "Instalasi", "parent_id": "{{cont…` | 201; parent_id = Bab 1. | 201 Created | Sesuai harapan |
| 5.3 | Siswa membuat materi. Hanya pemilik/admin. | POST | `/api/v4/courses/{{course_id}}/contents` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"name": "Curang"}` | 403. | 403 Forbidden | Sesuai harapan |
| 5.4 | Siswa belum terdaftar melihat daftar materi. Materi hanya untuk peserta kursus. | GET | `/api/v4/courses/{{course_id}}/contents` | Authorization: Bearer {{student_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 5.5 | Materi dengan video_url berbahaya. Validasi skema URL. | POST | `/api/v4/courses/{{course_id}}/contents` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "X", "video_url": "javascript:alert(1)"}` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 5.6 | Parent membentuk siklus. Mencegah materi menjadi anak dari turunannya sendiri. | PUT | `/api/v4/contents/{{content1_id}}` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"name": "Bab 1 Pengenalan", "parent_id": "{{content2_id}}"}` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 5.7 | Pengajar melihat daftar materi. Pemilik melihat materi. | GET | `/api/v4/courses/{{course_id}}/contents` | Authorization: Bearer {{teacher_access}} | `-` | 200; 2 materi. | 200 OK | Sesuai harapan |
| 5.8 | Hapus materi yang punya sub-materi. Relasi RESTRICT ditangani sebagai 409, bukan error 500. | DELETE | `/api/v4/contents/{{content1_id}}` | Authorization: Bearer {{teacher_access}} | `-` | 409 Conflict. | 409 Conflict | Sesuai harapan |

## 6. Enrollment & Progres

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 6.1 | Siswa mendaftar kursus. Enroll sebagai siswa. | POST | `/api/v4/courses/{{course_id}}/enroll` | Authorization: Bearer {{student_access}} | `-` | 201; roles=std. | 201 Created | Sesuai harapan |
| 6.2 | Daftar dua kali. Pendaftaran ganda ditolak. | POST | `/api/v4/courses/{{course_id}}/enroll` | Authorization: Bearer {{student_access}} | `-` | 409. | 409 Conflict | Sesuai harapan |
| 6.3 | Pengajar mendaftar di kursusnya sendiri. Pengajar tidak boleh jadi siswa di kursusnya. | POST | `/api/v4/courses/{{course_id}}/enroll` | Authorization: Bearer {{teacher_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 6.4 | Siswa melihat daftar materi. Peserta boleh melihat materi. | GET | `/api/v4/courses/{{course_id}}/contents` | Authorization: Bearer {{student_access}} | `-` | 200; 2 materi. | 200 OK | Sesuai harapan |
| 6.5 | Kursus saya + progres. Daftar kursus yang diikuti beserta persentase progres. | GET | `/api/v4/me/courses` | Authorization: Bearer {{student_access}} | `-` | 200; total 1; percent 0. | 200 OK | Sesuai harapan |
| 6.6 | Pengajar melihat peserta. Pemilik melihat daftar peserta. | GET | `/api/v4/courses/{{course_id}}/members` | Authorization: Bearer {{teacher_access}} | `-` | 200; total 1. | 200 OK | Sesuai harapan |
| 6.7 | Siswa melihat daftar peserta. Daftar peserta bukan hak siswa. | GET | `/api/v4/courses/{{course_id}}/members` | Authorization: Bearer {{student_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 6.8 | Klaim sertifikat sebelum selesai. Sertifikat hanya terbit setelah 100% materi selesai. | POST | `/api/v4/courses/{{course_id}}/certificate` | Authorization: Bearer {{student_access}} | `-` | 403; pesan progres. | 403 Forbidden | Sesuai harapan |
| 6.9 | Tandai Bab 1 selesai. Mencatat progres. | POST | `/api/v4/contents/{{content1_id}}/complete` | Authorization: Bearer {{student_access}} | `-` | 200; percent 50. | 200 OK | Sesuai harapan |
| 6.10 | Tandai Bab 1 selesai lagi (idempoten). Tidak menggandakan progres. | POST | `/api/v4/contents/{{content1_id}}/complete` | Authorization: Bearer {{student_access}} | `-` | 200; completed_contents tetap 1. | 200 OK | Sesuai harapan |
| 6.11 | Non-peserta menandai selesai. Hanya peserta terdaftar. | POST | `/api/v4/contents/{{content1_id}}/complete` | Authorization: Bearer {{student2_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 6.12 | Pengajar menandai selesai. Progres hanya untuk siswa. | POST | `/api/v4/contents/{{content1_id}}/complete` | Authorization: Bearer {{teacher_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |

## 7. Komentar

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 7.1 | Siswa berkomentar. Peserta menulis komentar. | POST | `/api/v4/contents/{{content1_id}}/comments` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"comment": "Materinya jelas, terima kasih!"}` | 201. | 201 Created | Sesuai harapan |
| 7.2 | Komentar kosong. Validasi input. | POST | `/api/v4/contents/{{content1_id}}/comments` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"comment": "   "}` | 422. | 422 Unprocessable Entity | Sesuai harapan |
| 7.3 | Non-peserta berkomentar. Hanya peserta kursus. | POST | `/api/v4/contents/{{content1_id}}/comments` | Content-Type: application/json; Authorization: Bearer {{student2_access}} | `{"comment": "numpang"}` | 403. | 403 Forbidden | Sesuai harapan |
| 7.4 | Daftar komentar. Pemilik membaca komentar (berpagination). | GET | `/api/v4/contents/{{content1_id}}/comments?limit=10` | Authorization: Bearer {{teacher_access}} | `-` | 200; total 1. | 200 OK | Sesuai harapan |
| 7.5 | Non-peserta membaca komentar. Komentar hanya untuk peserta/pemilik/admin. | GET | `/api/v4/contents/{{content1_id}}/comments` | Authorization: Bearer {{student2_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 7.6 | Siswa lain menghapus komentar orang. Hanya penulis/pemilik kursus/admin. | DELETE | `/api/v4/comments/{{comment_id}}` | Authorization: Bearer {{student2_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 7.7 | Penulis menghapus komentarnya. Penulis boleh menghapus. | DELETE | `/api/v4/comments/{{comment_id}}` | Authorization: Bearer {{student_access}} | `-` | 204. | 204 No Content | Sesuai harapan |
| 7.8 | Siswa berkomentar lagi. Menyiapkan uji moderasi. | POST | `/api/v4/contents/{{content1_id}}/comments` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"comment": "Komentar untuk dimoderasi"}` | 201. | 201 Created | Sesuai harapan |
| 7.9 | Pengajar memoderasi komentar. Pemilik kursus boleh menghapus komentar di kursusnya. | DELETE | `/api/v4/comments/{{comment2_id}}` | Authorization: Bearer {{teacher_access}} | `-` | 204. | 204 No Content | Sesuai harapan |

## 8. Sertifikat

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 8.1 | Tandai Sub-bab 1.1 selesai (100%). Menyelesaikan seluruh materi. | POST | `/api/v4/contents/{{content2_id}}/complete` | Authorization: Bearer {{student_access}} | `-` | 200; complete=true, percent 100. | 200 OK | Sesuai harapan |
| 8.2 | Klaim sertifikat. Penerbitan sertifikat setelah syarat terpenuhi. | POST | `/api/v4/courses/{{course_id}}/certificate` | Authorization: Bearer {{student_access}} | `-` | 201; nomor acak format SKILLUP-tahun-Cxxx-Mxxxxx-XXXXXXXX; status active. | 201 Created | Sesuai harapan |
| 8.3 | Klaim sertifikat dua kali. Mencegah sertifikat ganda. | POST | `/api/v4/courses/{{course_id}}/certificate` | Authorization: Bearer {{student_access}} | `-` | 409. | 409 Conflict | Sesuai harapan |
| 8.4 | Non-peserta klaim sertifikat. Hanya peserta yang menyelesaikan kursus. | POST | `/api/v4/courses/{{course_id}}/certificate` | Authorization: Bearer {{student2_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 8.5 | Siswa melihat detail sertifikatnya. Pemilik membaca sertifikatnya. | GET | `/api/v4/certificates/{{cert_number}}` | Authorization: Bearer {{student_access}} | `-` | 200. | 200 OK | Sesuai harapan |
| 8.6 | Siswa lain melihat sertifikat orang. Mencegah IDOR pada sertifikat. | GET | `/api/v4/certificates/{{cert_number}}` | Authorization: Bearer {{student2_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 8.7 | Pengajar kursus melihat sertifikat. Pengajar kursus boleh memeriksa. | GET | `/api/v4/certificates/{{cert_number}}` | Authorization: Bearer {{teacher_access}} | `-` | 200. | 200 OK | Sesuai harapan |
| 8.8 | Unduh PDF sertifikat (pemilik). Mengunduh PDF sertifikat milik sendiri. | GET | `/api/v4/certificates/{{cert_number}}/pdf` | Authorization: Bearer {{student_access}} | `-` | 200; Content-Type application/pdf; ukuran > 2 KB. | 200 OK | Sesuai harapan |
| 8.9 | Unduh PDF sertifikat orang lain. Keamanan endpoint unduh. | GET | `/api/v4/certificates/{{cert_number}}/pdf` | Authorization: Bearer {{student2_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 8.10 | Unduh PDF tanpa token. Unduhan wajib login. | GET | `/api/v4/certificates/{{cert_number}}/pdf` | - | `-` | 401. | 401 Unauthorized | Sesuai harapan |
| 8.11 | Verifikasi publik (tanpa login). Halaman/endpoint verifikasi dapat diakses publik dan tidak membocorkan data pribadi. | GET | `/api/v4/certificates/verify/{{cert_number}}` | - | `-` | 200; valid=true; tanpa email/username. | 200 OK | Sesuai harapan |
| 8.12 | Verifikasi nomor palsu. Nomor tidak dikenal. | GET | `/api/v4/certificates/verify/PALSU-123` | - | `-` | 404. | 404 Not Found | Sesuai harapan |
| 8.13 | Sertifikat saya. Daftar sertifikat milik sendiri. | GET | `/api/v4/me/certificates` | Authorization: Bearer {{student_access}} | `-` | 200; total 1. | 200 OK | Sesuai harapan |
| 8.14 | Batalkan tanda selesai setelah sertifikat terbit. Menjaga konsistensi progres dan sertifikat. | DELETE | `/api/v4/contents/{{content2_id}}/complete` | Authorization: Bearer {{student_access}} | `-` | 409. | 409 Conflict | Sesuai harapan |
| 8.15 | Siswa mencabut sertifikat. Pencabutan bukan hak pemilik. | POST | `/api/v4/certificates/{{cert_number}}/revoke` | Content-Type: application/json; Authorization: Bearer {{student_access}} | `{"reason": "Ingin dicabut sendiri"}` | 403. | 403 Forbidden | Sesuai harapan |
| 8.16 | Pengajar mencabut sertifikat. Pemilik kursus mencabut sertifikat. | POST | `/api/v4/certificates/{{cert_number}}/revoke` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"reason": "Terbukti curang saat ujian"}` | 200. | 200 OK | Sesuai harapan |
| 8.17 | Verifikasi setelah dicabut. Verifikasi publik menunjukkan sertifikat tidak berlaku. | GET | `/api/v4/certificates/verify/{{cert_number}}` | - | `-` | 200; valid=false; status=revoked. | 200 OK | Sesuai harapan |
| 8.18 | Unduh PDF sertifikat yang dicabut. Sertifikat dicabut tidak dapat diunduh. | GET | `/api/v4/certificates/{{cert_number}}/pdf` | Authorization: Bearer {{student_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 8.19 | Cabut dua kali. Status sudah dicabut. | POST | `/api/v4/certificates/{{cert_number}}/revoke` | Content-Type: application/json; Authorization: Bearer {{teacher_access}} | `{"reason": "Ulangi pencabutan"}` | 409. | 409 Conflict | Sesuai harapan |
| 8.20 | Klaim ulang setelah dicabut. Tidak bisa menerbitkan sertifikat baru untuk menghindari pencabutan. | POST | `/api/v4/courses/{{course_id}}/certificate` | Authorization: Bearer {{student_access}} | `-` | 409. | 409 Conflict | Sesuai harapan |

## 9. Error handling & Keamanan akun

| No | Tujuan | Method | URL | Header | Body | Hasil yang diharapkan | Hasil aktual | Kesimpulan |
|---|---|---|---|---|---|---|---|---|
| 9.0 | Ambil id admin. Menyimpan id admin untuk uji hapus diri sendiri. | GET | `/api/v4/auth/me` | Authorization: Bearer {{admin_access}} | `-` | 200. | 200 OK | Sesuai harapan |
| 9.1 | Hapus kursus yang punya peserta. Relasi RESTRICT ditangani dengan 409. | DELETE | `/api/v4/courses/{{course_id}}` | Authorization: Bearer {{teacher_access}} | `-` | 409. | 409 Conflict | Sesuai harapan |
| 9.2 | Admin menghapus pengajar yang masih mengajar. Tidak boleh error 500. | DELETE | `/api/v4/users/{{teacher_id}}` | Authorization: Bearer {{admin_access}} | `-` | 409. | 409 Conflict | Sesuai harapan |
| 9.3 | Admin menghapus akunnya sendiri. Mencegah admin mengunci dirinya. | DELETE | `/api/v4/users/{{admin_id}}` | Authorization: Bearer {{admin_access}} | `-` | 400. | 400 Bad Request | Sesuai harapan |
| 9.4 | Siswa menghapus user. Hanya admin. | DELETE | `/api/v4/users/{{student2_id}}` | Authorization: Bearer {{student_access}} | `-` | 403. | 403 Forbidden | Sesuai harapan |
| 9.5 | Akses endpoint terproteksi tanpa token. Semua endpoint non-publik menolak request anonim. | GET | `/api/v4/contents/{{content1_id}}` | - | `-` | 401. | 401 Unauthorized | Sesuai harapan |
| 9.6 | Admin menonaktifkan siswa B. Menonaktifkan akun. | PATCH | `/api/v4/users/{{student2_id}}` | Content-Type: application/json; Authorization: Bearer {{admin_access}} | `{"is_active": false}` | 200; is_active=false. | 200 OK | Sesuai harapan |
| 9.7 | Token lama siswa B langsung tidak berlaku. Akun nonaktif kehilangan akses seketika, walau token belum kedaluwarsa. | GET | `/api/v4/auth/me` | Authorization: Bearer {{student2_access}} | `-` | 401. | 401 Unauthorized | Sesuai harapan |
| 9.8 | Refresh akun nonaktif. Refresh juga memeriksa status akun. | POST | `/api/v4/auth/token-refresh` | Content-Type: application/json | `{"refresh": "{{student2_refresh}}"}` | 401. | 401 Unauthorized | Sesuai harapan |
| 9.9 | Login akun nonaktif. Akun nonaktif tidak bisa login. | POST | `/api/v4/auth/sign-in` | Content-Type: application/json | `{"username": "{{student2_username}}", "password": "Siswa2026Aman"}` | 401. | 401 Unauthorized | Sesuai harapan |
| 9.10 | Admin menghapus siswa B. Hapus user tanpa relasi. | DELETE | `/api/v4/users/{{student2_id}}` | Authorization: Bearer {{admin_access}} | `-` | 204. | 204 No Content | Sesuai harapan |
| 9.11 | User yang dihapus tidak ada lagi. Verifikasi penghapusan. | GET | `/api/v4/users/{{student2_id}}` | Authorization: Bearer {{admin_access}} | `-` | 404. | 404 Not Found | Sesuai harapan |
| 9.12 | API lama: daftar user v1 tanpa login. Menutup kebocoran email di /api/v1/users. | GET | `/api/v1/users` | - | `-` | 401. | 401 Unauthorized | Sesuai harapan |

## Kesimpulan akhir

Dari 122 skenario, **122 sesuai harapan dan 0 tidak sesuai**. Cakupan: register, login, access/refresh token, logout (pencabutan token), token kedaluwarsa, endpoint terproteksi, pembatasan per role, akses data pengguna lain (IDOR), percobaan menaikkan hak akses, CRUD kursus dan materi, enrollment, progres, komentar, penerbitan/unduh/verifikasi/pencabutan sertifikat, dan penanganan error (400/401/403/404/409/422).