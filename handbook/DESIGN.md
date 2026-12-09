# DESIGN.md — Deck Review
Versi keputusan terbaru untuk demo 9 Desember 2026. Simpan sebagai handbook/DESIGN.md. Arah UI: minimalist SaaS desktop ala Linear, dengan drawer detail ala Notion. Dokumen ini melengkapi PRODUCT.md, CONTRACTS.md dan TESTS.md. Jika catatan lama bilang chart di luar MVP, lihat bagian Native chart di bawah.

## Visual
- **Override (9 Des 2026, keputusan Charles):** tata letak mengikuti Figma "Hackaton AI Shopee 9 Dec 2026" (sidebar kiri + Home/KB/Reviewers/Deck files), tema diganti ke merah mewah bernama Deck Devil (primary #8B1A2B, panel gelap #5A0F1D, aksen emas #C2A063, latar #FAF6F4). Ini menggantikan palet indigo dan "tanpa menu Reviewers/KB" di bawah. Token ada di reviews/static/reviews/css/app.css. Field kontrak (business question, reviewer) tetap ada di form Upload. Perlu disetujui Faris bila ingin mengubah kontrak.
- Light mode saja untuk demo. Latar #F7F8FA, surface #FFFFFF, teks utama #182230, teks sekunder #475467, border #E2E7EF, aksen #4F46E5. Warna status selalu disertai label teks.
- Inter Variable dengan fallback system-ui. Heading 600, isi 400, label 500. H1 28px, judul drawer 20px, body 14px, metadata 13px. Ukuran dasar spasi 8px; radius 8–12px; garis pemisah 1px. Hindari gradient, kartu bertumpuk dan animasi dekoratif.
- Icon: Lucide outline, sekitar 18px (24px untuk drop zone), stroke 1.75–2px. Simpan SVG terpilih di static/reviews/icons/ bila lingkungan kantor tidak mengizinkan CDN. Gunakan ikon dan label, bukan ikon sebagai pengganti teks. Tombol tutup ikon punya accessible name.
- Ikon: upload untuk kotak upload; file-text untuk tipe deck; clock untuk riwayat; chevron-right untuk Show more; circle-check dan circle-alert untuk hasil; x untuk tutup. Ikon dekoratif ditandai aria-hidden. Jangan meniru logo atau merek Linear/GOV.UK.

## Layout dan alur
1. Header desktop: nama aplikasi sementara di kiri, Upload dan History, Deck Builder jika waktu cukup, profil di kanan. Satu kolom sekitar 980px di halaman Upload. Tidak ada menu khusus Sources/Reviewers untuk MVP.
2. Upload: kotak lebar dengan border putus-putus sekitar 176px tinggi, area drag-and-drop, tombol Choose file, dan teks “PowerPoint (.pptx), maks. 15 MB”. Tombol bisa difokuskan keyboard; drag-and-drop bukan satu-satunya cara. Sesudah pilih, tampilkan nama file, status dan opsi Ganti. Tolak tipe/ukuran salah dengan alasan spesifik dan pertahankan field lain. Review tidak mulai saat drop: di bawah kotak ada Business question, Reviewer yang bisa dicari plus tambah, lalu tombol aksi utama Review deck.
3. History: satu deck per baris. Judul dominan, preview awal berupa tile judul slide (tanpa render), reviewer, tanggal upload/review, status, 1–2 temuan maksimal, dan Show more. Kalau belum ada, tampilkan “Belum ada deck” dan tautan ke Upload.
4. Show more membuka drawer kanan 480–560px, judul + tombol tutup, isi bisa scroll. Buka dari tombol, fokus pindah ke drawer, Escape menutup, fokus kembali ke baris. Tabel tidak di-reset. Kelompok isi: Top-line checks, AI findings, Human feedback. Review AI 1–10 temuan tanpa filler. Pisahkan feedback reviewer asli dan AI secara visual. Catatan baru tersimpan hanya lewat Save feedback.
5. Tampilkan Processing, Ready dan Failed; untuk gagal ada alasan singkat dan Retry pada record yang sama. Ketika loading, cegah submit ganda. Pesan status dapat dibaca teknologi bantu. Di layar sempit, drawer jadi tampilan satu layar; demo utama tetap desktop.

## Native chart: pembaruan scope demo
- Demo memakai PPTX fiktif tanpa gambar. Ekstrak teks, tabel native, dan chart PowerPoint native untuk jenis yang telah dites (mulai dari chart batang/garis sederhana). Simpan nomor slide, nama seri, kategori, nilai, unit bila jelas, judul, dan keterangan keterbacaan. Baca data yang sudah tertanam di file; jangan membuka link eksternal atau mengeksekusi makro.
- Nilai native chart adalah data yang bisa dicocokkan secara deterministik. Scope, metrik atau periode yang tidak jelas tetap “belum bisa diverifikasi”. Chart kompleks atau data hilang harus diberi warning; jangan janjikan semua tipe PowerPoint sebelum dites. AI boleh mengomentari implikasi/tren; jangan mengklaim membaca tampilan sumbu kalau tidak punya bukti visual.
- Tes minimum tambahan: buat native bar atau line dengan seri Live Nov 2025=1.000 dan Nov 2026=1.120. Ekspektasi: dua kategori, dua nilai, nomor slide benar, YoY +12% kalau scope/periode cocok. Deck tanpa gambar yang sudah dikirim menguji tabel; tambahkan fixture chart native terpisah untuk menguji chart.
- OCR, screenshot/image review dan render otomatis adalah fitur tambahan. Jika ditambahkan setelah alur utama stabil, kirim hanya gambar slide relevan ke model yang mendukung vision. Hasil bacaan gambar adalah kandidat angka, belum otomatis cocok dengan top line.

## Referensi
- History: https://linear.app/docs/my-issues (bagian Assigned issues)
- Drawer: https://www.notion.com/help/views-filters-and-sorts (Side peek)
- Kotak upload: https://design-system.service.gov.uk/components/file-upload/enhanced/
- Font: https://linear.app/now/how-we-redesigned-the-linear-ui
- Ikon: https://lucide.dev/icons/
