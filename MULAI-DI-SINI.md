# Mulai di sini
**Hackathon BI · Rabu, 9 Desember 2026 · 10.00–18.00 WIB**  
Kita punya tujuh jam kerja, di luar satu jam istirahat. Baca halaman ini bareng sebelum buka coding agent.


## Sebelum mulai coding: cek 15 menit ini dulu
Satu orang baca, satu orang jalanin, dua orang lain pegang bahan dan pitch. Kalau ada yang gagal, pakai jalan cadangannya. Jangan habiskan pagi untuk setup.

1. **Aturan dan hasil yang harus dikumpulkan (2 menit).** Formatnya sudah jelas: link GitHub, link PPT, dan write-up 200 kata wajib; link demo opsional. Cek akses repo/PPT untuk juri dan aturan AI/API sebelum membangun. Jangan deploy sebelum alur inti jalan.
2. **Pastikan laptop bisa jalan (8 menit).** Buka PowerShell di folder proyek hackathon. Ketik `Test-Path .\manage.py`, `py -0p`, dan `git --version`. Yang pertama harus `True`; dua lainnya menunjukkan versi yang terpasang. Jalankan perintah di bagian **First 30 minutes** di `handbook/BUILD.md`. Sukses pertama: halaman Django terbuka di `http://127.0.0.1:8000/`. Halaman bawaan Django cukup untuk cek setup; itu belum aplikasi jadi. Kalau instalasi/izin macet, pakai laptop tim yang diizinkan dan sudah siap; jangan akali pengaturan IT. Kalau `manage.py` sudah ada tapi `.venv` belum ada, ikuti bagian **Kalau manage.py sudah ada** di `handbook/STARTUP.md`. Jangan buat project kedua. Kalau `manage.py` benar-benar belum ada, satu orang saja jalankan bagian proyek baru.
3. **Sepakati satu tempat kerja (5 menit).** Pastikan Charles bisa membuka repo privat yang diizinkan kantor dan melihat berkas yang sama. Cek `.gitignore` dulu sebelum commit; jangan masukkan `.env`, database lokal, atau file asli kantor. Kalau akses Git belum siap, mulai dari satu laptop yang diizinkan: Charles dan Faris bisa bergantian atau menyiapkan bagian terpisah, lalu satu orang yang menyatukan. Jangan bikin dua proyek Django yang beda.
4. **API bukan syarat mulai.** Kerjakan dua target kecil dulu: Charles melihat hasil dummy berlabel di History; Faris dapat +12% dari deck tabel dan CSV. Kalau model, izin, kredensial, atau jaringan belum siap, lanjut tes pakai mode dummy. Jangan kirim kunci API di chat atau pakai data kantor untuk mengetes. Jangan bilang mode dummy sebagai hasil AI live.

## Yang harus bisa kita tunjukkan ke juri
Seorang analis upload PowerPoint fiktif, isi pertanyaan bisnis dan pilih reviewer. Aplikasi menunjukkan angka yang cocok dengan data pembanding, lalu mengajukan pertanyaan yang bisa mengubah keputusan. Analis menyimpan satu catatan rapat, dan review berikutnya bisa memakai catatan itu untuk reviewer yang sama.

**Contoh kita:** Live naik dari 1.000 ke 1.120 order per hari, jadi +12% YoY. Angkanya cocok. Tapi sebelum menggandakan subsidi, apa buktinya order platform benar-benar bertambah, bukan pindah channel?

## Siapa pegang apa
| Orang | Pegangan | Tanda bagian ini jalan |
| --- | --- | --- |
| Charles | UI/UX dari desain Figma: tampilan Upload, pilihan reviewer, History, panel kanan, dan simpan feedback. Hanya template dan static; ikuti `handbook/UI_INTEGRATION.md`. | Satu deck dan hasil dummy bisa tampil di History. Klik Show more membuka detail. |
| Faris | Backend: model `Reviewer`, `Deck`, `ReviewerFeedback`, migrasi, form, view dan URL (sudah jadi dengan demo fixture berlabel). Faris pegang model/database Django supaya nggak bentrok. Baca teks, tabel dan chart PowerPoint; hitung top line; pilih catatan/sumber; panggil AI. | Demo Live menghasilkan +12% dari kode, tanpa perlu API dulu. |
| Anggota 3 | Sumber publik dan contoh uji. Kalau kamu yang cuti jam 14.00, serahkan tautan, file, dan hasil yang diharapkan sebelum pulang. | Tim punya sumber yang bisa ditelusuri dan contoh untuk mengetes hasil. |
| Anggota 4 | Skenario demo, uji alur, catat masalah dan waktu. | Bisa menjalankan demo 90 detik dan tahu cadangannya kalau API gagal. |

## Kerjakan dalam urutan ini
1. **10.00–10.30 | Bagi bahan.** Satu orang pegang makro, satu Shopee publik, satu kompetitor (TikTok Shop Indonesia dulu), satu cek top line fiktif. Dua deck dan CSV sudah ada di folder `demo/`. Pakai 2–3 sumber publik relevan per kelompok, dengan tanggal dan link. Jangan tunggu semua sumber sempurna baru mulai ngoding.
2. **10.30 | Dua coder mulai paralel.** Pakai repo yang sama, beda branch. Buka folder yang ada `manage.py`, bukan bikin project kedua. Charles buka `handbook/DESIGN.md` dan mulai dengan satu hasil dummy berlabel di History. Faris buka deck tabel, buktikan +12% YoY, lalu coba deck chart native. Bagian **First 30 minutes** di `handbook/BUILD.md` punya perintah startup dan prompt siap paste untuk masing-masing.
3. **Paling lambat 14.00 | Sambungkan.** Pakai satu bentuk hasil dari `handbook/CONTRACTS.md`. Ganti hasil dummy Charles dengan hasil fungsi Faris. Minta satu teman upload, cek History, dan simpan feedback tanpa panduan lisan. Sebelum teman yang cuti pulang, pastikan bahan dan catatannya sudah diterima.
4. **14.00–16.15 | Buktikan fitur inti.** Coba satu panggilan AI pakai data fiktif jika akses sudah disetujui. Coba reviewer A dan B: catatannya tidak boleh kecampur. Cek chart native dan satu kasus angka yang tidak cocok. Pilih pertanyaan terbaik, bukan paksa sepuluh.
5. **16.15–18.00 | Berhenti nambah fitur.** Latihan demo, perbaiki yang menghalangi, simpan screenshot atau mode dummy yang jelas berlabel. Kalau waktunya sempit, tunda Deck Builder, OCR, scraping, dan render otomatis. Jangan tunda fitur utama demi polish.

## Demo 90 detik
Upload deck → tunjukkan +12% terverifikasi → buka pertanyaan soal dampak platform dan biaya → simpan feedback → tunjukkan cara feedback muncul sebagai konteks reviewer yang sama. Kalau API bermasalah, sebutkan bahwa hasil cadangan adalah dummy. Yang masih belum dites jangan disebut selesai.

**Mulai dari sini saja.** Baca file teknis ketika sampai bagiannya. Jangan pakai deck asli, angka internal, catatan reviewer sungguhan, atau API key di repo demo.

## Pembagian deck pitch
Deck di folder `demo/` adalah **input uji aplikasi**, bukan slide pitch ke juri. Satu teman bisa mulai pitch empat slide sambil dua coder setup: (1) kenapa revisi deck makan waktu, (2) apa yang aplikasi tunjukkan, (3) demo +12% dan satu pertanyaan tentang subsidi, (4) hasil yang sudah dibuktikan dan keterbatasan. Jangan karang angka waktu yang dihemat.

## Cek layar dalam dua menit
Buka Upload dan History di browser yang dipakai juri, zoom 100%. Pilih file lewat tombol (drag-and-drop juga boleh), lalu cek nama file muncul. Di History, buka dan tutup panel tanpa kehilangan posisi. Coba satu kasus gagal dan pastikan pesannya jelas. Kalau waktunya sempit, tampilan sederhana yang bisa diklik lebih penting daripada memoles warna.

## Checklist pengumpulan (dari Faris)
- **Wajib: link GitHub.** Siapkan repo yang diizinkan dan pastikan juri yang berhak punya akses. Cek link pakai akun reviewer yang diizinkan, atau minta panitia konfirmasi cara akses repo private. Jangan bikin repo berisi data kantor jadi publik.
- **Wajib: link PPT pitch.** Satu orang buat dan cek akses link sejak awal. Bedakan dari PowerPoint dummy yang dipakai untuk upload saat demo.
- **Wajib: project write-up, 200 kata.** Pakai draft di bawah. Sebelum submit, ganti atau hapus fitur yang belum jalan, dan cek ulang jumlah katanya.
- **Opsional: link demo.** Hanya lampirkan kalau benar-benar bisa dibuka juri dan isinya dummy. Kalau belum ada, prioritaskan repo, PPT, dan write-up. Jangan pakai alamat 127.0.0.1 sebagai link submission.
- **Sebelum kirim:** satu orang buka dan cek semua link; orang kedua cocokkan fitur yang diklaim dengan yang lulus demo.

### Draft write-up (200 kata, bahasa Inggris)
Draft untuk diedit sesuai hasil akhir. Jangan kirim sebagai klaim yang sudah teruji sebelum tim memverifikasinya.

Deck Review helps business intelligence teams pressure-test a presentation before sending it to a manager. Analysts often revise the same deck several times because the first draft reports what happened without explaining what decision the evidence supports. The prototype starts with a PowerPoint upload, a business question, and a selected reviewer.

It extracts slide text, native tables, and supported native chart values. A separate check compares comparable metrics, channels, and reporting periods against a reference dataset. The AI then proposes a short list of consequential questions, explains why each matters, and names the evidence needed to answer it. It links feedback to a slide when possible and explicitly flags topics the deck omits.

For the demo, a fictional Live promotion shows average daily orders rising from 1,000 to 1,120. The arithmetic confirms twelve percent year over year. The business question remains open: would doubling the subsidy create additional platform orders, or simply shift purchases from another channel?

The workflow separates AI suggestions from human feedback. Notes saved after a review can inform future reviews for the same reviewer. The goal is to make the next discussion more useful, not to predict a manager’s response or claim approval on their behalf.
