# Kalau `manage.py` sudah ada
**Jangan jalankan blok `startproject` atau `startapp` di bagian berikut.** Buka PowerShell di folder yang sama dengan `manage.py`. Kalau lingkungan virtual belum ada, buat di situ. Lalu install paket yang dipakai repo:

```powershell
# Jalankan baris ini hanya jika folder .venv belum ada
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
# Jika requirements.txt ada, ambil paket dari file itu.
if (Test-Path .\requirements.txt) {
    & $python -m pip install -r requirements.txt
} else {
    # Hanya untuk scaffold Django awal yang belum punya dependensi fitur.
    & $python -m pip install "Django>=5.2,<5.3"
}
& $python manage.py migrate
& $python manage.py check
& $python manage.py runserver 127.0.0.1:8000
```

Jika Python yang tersedia 3.13, ganti `-3.12` dengan `-3.13` saat membuat `.venv`. Bila `requirements.txt` belum ada dan repo sudah memakai paket tambahan, minta pemilik scaffold menyimpan daftar paket yang benar. Jangan buat proyek kedua demi memperbaiki error dependensi.

# Kalau `manage.py` belum ada

**Django startup | Windows PowerShell**

Paste dari folder tempat kamu mau bikin **repo baru**. Pakai Python 3.12 yang sudah terpasang. Kalau `py -3.12 --version` gagal, cek `py -0p` dan pakai versi yang tersedia dan kompatibel dengan Django 5.2.

```powershell
mkdir deck-review
cd deck-review
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install "Django>=5.2,<5.3"
& $python -m django startproject config .
& $python manage.py startapp reviews
& $python manage.py migrate
& $python manage.py check
& $python manage.py runserver 127.0.0.1:8000
```

Buka http://127.0.0.1:8000/. Kalau halaman Django muncul, fondasinya jalan. Nggak perlu mengaktifkan venv karena perintahnya langsung pakai Python dari `.venv`.

Setelah itu tambahkan `"reviews.apps.ReviewsConfig"` ke `INSTALLED_APPS` di `config/settings.py`. Kalau sudah menambah model, stop server dengan Ctrl+C, lalu jalankan:

```powershell
& $python manage.py makemigrations reviews
& $python manage.py migrate
& $python manage.py test
```

Faris setup **sekali**. Charles nanti clone repo yang sama, bikin venv sendiri, install `requirements.txt`, lalu `migrate`. Jangan ulang `startproject`. Jangan commit `.venv/`, `.env`, `db.sqlite3`, atau file upload.

[Tutorial resmi Django](https://docs.djangoproject.com/en/5.2/intro/tutorial01/)
## Sebelum Charles clone
Di laptop pertama, setelah virtual environment aktif atau `$python` menunjuk ke Python di `.venv`, simpan paket yang dipakai. Kalau `requirements.txt` sudah ada, cek dan update isinya dulu; jangan timpa tanpa melihat.
```powershell
& $python -m pip freeze | Set-Content -Encoding ascii requirements.txt
```
Pastikan `.gitignore` berisi `.venv/`, `.env`, `db.sqlite3`, `media/`, `__pycache__/`, dan folder upload lokal yang dipakai proyek. Jalankan `git status --short` setelah repo dibuat untuk cek tidak ada file rahasia sebelum commit. Setelah Charles clone, jalankan dari root repo:
```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python manage.py migrate
& $python manage.py check
```
Kalau Python yang tersedia 3.13, ganti `-3.12` dengan `-3.13`. Kalau `manage.py test` menampilkan nol tes, scaffold bisa jalan, tapi fitur belum teruji.
