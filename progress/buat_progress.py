"""Buat progress/PROGRESS_proyek.xlsx (status proyek, tugas, angka kunci, riwayat, saran lanjutan, risiko).

Isi ditulis di skrip ini supaya mudah diperbarui: ubah daftar di bawah, lalu jalankan
    python -I progress/buat_progress.py
Status per 2026-12-30. Tidak memuat isi sampel gold set v3 (penilaian belum selesai).
"""
import os

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
TANGGAL = "2027-01-02"

TAHAPAN = [
    # tahap, tujuan/RQ, status, persen, bukti, catatan
    ("A. Pengumpulan data", "Resource", "Selesai", 100,
     "bpk_v3/ (514 PDF, 505 peraturan)", "JDIH BPK 2001-2026; 342-343 RS, 34 provinsi; status berlaku/diubah/dicabut dan urutan versi per RS."),
    ("B. Ekstraksi & dataset tarif", "RQ1 / Resource", "Selesai (parser dibekukan)", 100,
     "pilot/src/to_standard.py @ cb968f4; pilot/out/dataset/tarif.csv.gz @ cd71555", "479.733 baris format panjang; OCR ulang untuk halaman scan; parser tidak diubah lagi sebelum gold set dinilai."),
    ("C. Verifikasi & kontrol mutu otomatis", "RQ1", "Selesai", 100,
     "pilot/out/dataset/verifikasi_harga.csv", "99,9% harga cocok dengan teks baris PDF (451 tidak cocok); ~15% baris bertanda qc_masalah. Ini konsistensi teks, BUKAN akurasi terhadap gambar PDF."),
    ("D. Evaluasi akurasi ekstraksi (gold set)", "RQ1", "Berjalan: menunggu penilaian", 45,
     "pilot/eval/gold/ (v3), tag gold-v3-prereg", "Desain v3 + pra-registrasi selesai dan dikunci (tag dibuat 2026-11-23). Penilaian penilai 1 dan 2 belum dimulai. Unggah pra-registrasi ke OSF/Zenodo belum."),
    ("E. Pemetaan kode ICD-9-CM / LOINC", "RQ2", "Berjalan: pipeline v2 + tautan bertipe, menunggu gold set kode", 55,
     "pilot/out/pemetaan/ (baseline_v1, v2); pilot/ref/icd9cm_2010/; eksperimen/nama_baku/", "Kode dipakai sebagai TAUTAN bertipe (exact/broader/related), bukan identitas layanan. Referensi ICD-9-CM edisi 2010 (CMS v27): 0,4% tautan menunjuk kode yang belum ada di 2010. Belum ada validasi PMIK; KFA belum didapat."),
    ("F. Analisis variasi tarif", "RQ3", "Awal per konsep nama baku; IHK belum tersedia", 45,
     "eksperimen/variasi_konsep/ (out = v1, out_v14 = v1.4)", "Konsep v1.4: 1.330 grup konsep x kelas (>= 10 RS), median p90/p10 4,40; tahun >= 2018: 3,92. Harga masih nominal (seri IHK kesehatan BPS belum didapat). Belum: model campuran, kovariat RS."),
    ("G. Knowledge graph", "RQ4", "Graf + nama baku dibangun; menunggu penilaian gold pasangan", 50,
     "pilot/out/graf_v3/ (graf v2 + konsep); eksperimen/nama_baku/ (out, out_v2); eksperimen/banding_encoder/", "Nama baku (model bintang dua lapis) v1.4: 143.321 konsep, cakupan antar-RS 55,7% (nama persis 41,6%); batas ukuran (< 10 dan > 10) tidak lagi tercampur. Uji encoder (label silver): hibrida e5-small + TF-IDF + pemilih ulang berbasis penjaga terbaik (hit@1 85,2%). Ketepatan menunggu gold pasangan."),
    ("H. Literatur & penulisan", "Semua", "Berjalan", 15,
     "literatur/CLAUDE.md", "Peta tema, kata kunci, matriks metode. Rujukan 'ditemukan, belum dibaca penuh'. Draf paper belum."),
    ("I. Rilis dataset & lisensi", "Resource", "Belum", 10,
     "Loinc_2.83/NOTICE_LOINC.md", "Repo privat. Belum: datasheet, kamus data, lisensi data, DOI, keputusan soal tabel LOINC."),
    ("J. Parser Permenkes (proyek turunan)", "Perluasan", "Rencana", 5,
     "spesifikasi .md (di percakapan 2026-11-26)", "Kerangka CLAUDE.md untuk parser Permenkes -> Excel sudah ada; perlu satu PDF contoh untuk menyesuaikan aturan INA-CBG."),
]

TUGAS = [
    # id, tahap, tugas, status, PIC, prioritas, keluaran/bukti, catatan
    ("A1", "A", "Unduh 514 PDF tarif dari JDIH BPK + metadata", "Selesai", "Claude", "-", "bpk_v3/", ""),
    ("A2", "A", "Pilah buku tarif (teks/OCR) vs dokumen lain", "Selesai", "Claude", "-", "commit 902253d", ""),
    ("B1", "B", "Parser tata letak + OCR ulang + 12 putaran perbaikan", "Selesai", "Claude", "-", "commit cb968f4", "Cek visual v3->v10: 13 -> 3-4 salah tak bertanda (bias optimistis)."),
    ("B2", "B", "Bekukan parser sebelum evaluasi", "Selesai", "Claude", "-", "tag gold-v3-prereg", ""),
    ("C1", "C", "Verifikasi harga terhadap baris PDF sumber", "Selesai", "Claude", "-", "verifikasi_harga.csv", "451 baris tidak cocok ditandai."),
    ("C2", "C", "Status BHP dari pasal peraturan", "Selesai", "Claude", "-", "commit 0f22100", "~63% baris BHP 'tidak jelas'."),
    ("D1", "D", "Desain gold set v3 (presisi + cakupan, kontrol, 2 penilai)", "Selesai", "Claude", "-", "pilot/eval/buat_gold_ekstraksi.py", "v1, v2 digantikan (lihat folder *_tidak_dipakai)."),
    ("D2", "D", "Skrip skor + simulasi estimator + pra-registrasi", "Selesai", "Claude", "-", "nilai_gold_ekstraksi.py, PRAREGISTRASI_gold_v3.md", "Makro per dokumen; simulasi: bias < 0,1 pp, cakupan CI 88-90%."),
    ("D3", "D", "Buat dan push tag gold-v3-prereg", "Selesai", "Anda", "-", "refs/tags/gold-v3-prereg -> f70fac9", "Push tag dari sesi Claude diblokir (403); dibuat dari komputer Anda."),
    ("D4", "D", "Unggah PRAREGISTRASI_gold_v3.md ke OSF/Zenodo", "Belum", "Anda", "Tinggi", "tautan registrasi", "Cap waktu di luar repo."),
    ("D5", "D", "Cek SHA-256 gold_ekstraksi_v3.xlsx sebelum diisi", "Belum", "Anda", "Tinggi", "680afeff...2038", ""),
    ("D6", "D", "Uji coba 10-15 butir, perjelas petunjuk bila perlu", "Belum", "Anda", "Tinggi", "Riwayat petunjuk", "Bila aturan diubah: catat versi, nilai ulang butir uji coba."),
    ("D7", "D", "Penilaian penuh penilai pertama (360 + 119 butir)", "Belum", "Anda", "Tinggi", "gold_ekstraksi_v3 terisi", "~5-6 jam, boleh dicicil."),
    ("D8", "D", "Cari penilai kedua yang naif dan nilai file _penilai2", "Belum", "Penilai kedua", "Tinggi", "gold_ekstraksi_v3_penilai2 terisi", "153 + 30 butir; belum pernah melihat kode/laporan."),
    ("D9", "D", "Hitung skor, analisis galat, laporan RQ1", "Belum", "Claude", "Tinggi", "hasil_*.md", "Setelah D7 (dan D8)."),
    ("E1", "E", "Usulan kode otomatis seluruh nama unik", "Selesai", "Claude", "-", "pemetaan_kode.csv.gz", ""),
    ("E1b", "E", "Simpan baseline v1 pada dataset final sebelum perubahan", "Selesai", "Claude", "-", "pilot/out/pemetaan/baseline_v1/", "Untuk perbandingan sebelum/sesudah."),
    ("E1c", "E", "Kamus alias v3: frasa utuh + syarat konteks", "Selesai", "Claude", "-", "pilot/config/kamus_alias_v3.csv", "Belum divalidasi PMIK; nama yang dipakai menyusunnya = data pengembangan."),
    ("E1d", "E", "Pipeline kandidat -> re-ranking -> keputusan (bobot sementara)", "Selesai", "Claude", "-", "pilot/out/pemetaan/v2/", "Bobot dan ambang akan dilatih/dikalibrasi dari bagian dev gold set kode."),
    ("E2", "E", "Desain gold set pemetaan kode (bertingkat ICD/LOINC/Lokal)", "Belum", "Claude", "Tinggi", "", "Disiplin sama dengan gold ekstraksi: held-out, pra-registrasi."),
    ("E3", "E", "Penilaian kode oleh PMIK (ICD-9-CM) dan analis lab (LOINC)", "Belum", "PMIK / Analis lab", "Tinggi", "", "Butuh ketersediaan ahli."),
    ("E1e", "E", "Referensi ICD-9-CM edisi 2010 (CMS v27) + banding v32", "Selesai", "Claude", "-", "pilot/ref/icd9cm_2010/", "46 kode baru di v32; 0,4% tautan menunjuk kode non-2010 (terutama 38.97)."),
    ("E4", "E", "Bandingkan baseline: TF-IDF, e5, e5+kamus, reranker LLM, fine-tuning", "Berjalan", "Claude", "Sedang", "eksperimen/banding_encoder/", "Uji encoder nama -> konsep (label silver) selesai: TF-IDF 76,1 / e5-small 70,4 / e5-base 69,8 / SapBERT 59,6 / hibrida 80,5 / hibrida + pemilih ulang 85,2 hit@1. Angka resmi menunggu gold manusia."),
    ("E5", "E", "LLM kecil MiniMind untuk normalisasi nama", "Berjalan", "Claude (sesi lain)", "Rendah", "eksperimen/llm_minimind/", "Dikerjakan di sesi Claude Code terpisah."),
    ("E6", "E", "Data KFA (Kamus Farmasi & Alkes) SATUSEHAT", "Terblokir", "Anda", "Rendah", "pilot/ref/kfa/ (belum ada)", "Tidak ada unduhan resmi tanpa akun; host diblokir dari sesi Claude. Perlu unduh manual + SUMBER.md."),
    ("F1", "F", "Analisis variasi awal (nama persis)", "Selesai", "Claude", "-", "LAPORAN_variasi_awal.md", "Label 'awal, jangan dikutip'."),
    ("F2", "F", "Kelompok layanan = nama + judul tabel (kategori_asli), diberi versi", "Selesai", "Claude", "-", "layanan_kunci di dataset_v2", "Heuristik; belum diukur."),
    ("F2b", "F", "Ulang analisis variasi memakai layanan_kunci dan konsep nama baku", "Selesai", "Claude", "-", "eksperimen/variasi_konsep/", "Nama persis 804 grup (4,32); layanan_kunci 549 (3,92); konsep v1 1.067 (4,35); konsep v1.4 1.330 (4,40)."),
    ("B3", "B", "Kolom template: satuan, jenis_rawat, kategori bertingkat, jejak sumber, identitas peraturan", "Selesai", "Claude", "-", "pilot/out/dataset_v2/", "Turunan heuristik tanpa mengubah parser; hierarki judul lengkap butuh perubahan parser (setelah gold set)."),
    ("F3", "F", "Penyesuaian IHK kesehatan BPS ke tahun dasar", "Terblokir", "Anda / Claude", "Sedang", "pilot/ref/ihk/README.md", "bps.go.id diblokir dari sesi Claude; perlu unduh manual seri 2001-2026 (rantai basis 2002/2007/2012/2018/2022). Skrip siap."),
    ("F4", "F", "Kovariat RS: kelas RS, BLUD, jumlah TT, wilayah", "Belum", "Anda / Claude", "Sedang", "", "Sumber: RS Online/SIRS Kemenkes, BPS."),
    ("F5", "F", "Model campuran log-harga", "Belum", "Claude", "Sedang", "", "Efek acak layanan & RS; efek tetap tahun, kelas, tipe RS, wilayah, BHP."),
    ("G1", "G", "Bangun graf untuk 505 peraturan", "Selesai", "Claude", "-", "pilot/out/graf_v2/", "Relasi usulan kode & kandidat padanan belum divalidasi."),
    ("G1b", "G", "Kandidat padanan antar-layanan + fitur graf", "Selesai", "Claude", "-", "kandidat_padanan_layanan.csv.gz", "562.341 pasangan; label sementara."),
    ("G1e", "G", "Graf v3: graf v2 + lapisan Konsep nama baku v1.4 (ANGGOTA_KONSEP, MENARIFKAN, TAUTAN_KODE bertipe)", "Selesai", "Claude", "-", "pilot/out/graf_v3/", "344.891 node, 2,0 juta relasi. Konsep & tautan kode belum divalidasi."),
    ("G1f", "G", "Penjelajah graf v3 untuk memeriksa konsep, harga per RS (dengan halaman PDF), kode, dan tanda galat", "Selesai", "Claude", "-", "pilot/penjelajah/ (artefak claude.ai)", "PDF teks: hanya dokumen pengembangan (185 dok, 149 RS); PDF scan: G1m. 408 nama gold pasangan disembunyikan. Graf lingkungan per konsep (node-link). Penilaian tersimpan di database artefak."),
    ("G1g", "G", "Rincian komponen tarif (jasa sarana/pelayanan/BHP) dari teks baris PDF", "Selesai", "Claude", "-", "pilot/out/komponen_turunan/", "180.297 baris (329 dokumen), hanya bila jumlahnya persis = total tersimpan; nama komponen dari judul kolom tabel (26.537 baris), sisanya 'komponen 1..k'. Dataset v2 tidak diubah."),
    ("G1h", "G", "Lapisan paket di graf v3: nama gabungan >= 2 tes lab (SGOT, SGPT) + harga gabungan per RS", "Selesai", "Claude", "-", "pilot/src/paket.py, pilot/out/graf_v3/", "48 paket; 2.676 relasi HARGA_PAKET (223 harga paket di PDF, 2.453 jumlah item terpisah dengan rincian). '/' bukan pemisah paket. Hanya di graf; data tabular tidak diberi baris jumlahan."),
    ("G1i", "G", "Label kolom turunan untuk baris 'kolom k/n (judul tak terbaca)' dari judul kolom PDF", "Selesai", "Claude", "-", "pilot/out/label_kolom_turunan/", "1.255 dari 8.841 baris PDF (3.455 baris dataset) terbaca dengan yakin: 644 dari judul kolom (posisi), 611 harga kembar + 0/-; sisanya tetap 'tak terbaca' (kebanyakan judul rusak OCR). Sampel dokumen pengembangan 14/14 benar setelah aturan diperketat."),
    ("G1j", "G", "Filter tahun dokumen (dropdown kotak centang) di penjelajah", "Selesai", "Claude", "-", "pilot/penjelajah/", "Menyaring angka ringkasan, graf, sidik harga, RS dan harga, baris tarif, dan paket."),
    ("G1l", "G", "Lapisan OCR untuk graf v3: baris siap pakai dataset tambahan OCR masuk graf", "Selesai", "Claude", "-", "pilot/out/graf_v3_ocr/", "43.168 baris, 35 peraturan, 33 RS (23 baru), 13.234 layanan baru. Konsep: 22.509 baris kunci sama dengan nama baku v1.3, 3.001 baris pasangan ejaan, 17.658 baris konsep baru OCR (10.076 konsep KOCR, belum divalidasi). 9.562 konsep punya harga dari RS OCR dan RS PDF teks. Angka, angka Romawi, dan tanda < > di nama harus sama. Gabung: muat_graf_v3_ocr()."),
    ("G1m", "G", "RS dan harga dari PDF scan di penjelajah, hanya baris yang yakin", "Selesai", "Claude", "-", "pilot/penjelajah/", "42.940 baris, 33 RS (29 baru di penjelajah), 19.636 konsep (8.849 juga ada di PDF teks). Tidak tampil: 297 baris perlu dicek dan 228 baris bernama gold pasangan. Ditandai scan, ada saringan sumber. 102 harga pencilan scan sudah dicocokkan dengan gambar. Diperiksa pembuat data, belum oleh orang kedua."),
    ("G1n", "G", "Nama baku v1.3: konsep yang mencampur batas ukuran (< 10 dan > 10) dipisah; graf v3, lapisan scan, variasi, dan penjelajah dibangun ulang", "Selesai", "Claude", "-", "eksperimen/nama_baku/out_v2/pisah_batas.csv", "205 konsep menjadi 421; 97 di antaranya berisi batas berlawanan (80 yang dilaporkan semula + yang tandanya ≤ ≥ atau ditulis kurang/lebih dari). Di RS dan kelas yang sama, ukuran lebih besar lebih mahal pada 143 dari 158 perbandingan, lebih murah pada 2 (memang tercetak begitu). Tidak ada harga yang berubah."),
    ("G1o", "G", "Kode item dibuang dari graf: awalan kode dilepas dari nama, baris yang isinya kode saja tidak masuk graf", "Selesai", "Claude", "-", "pilot/config/awalan_kode_item.txt; eksperimen/nama_baku/out_v2/kode_item_dibuang.csv", "16.906 baris namanya dibersihkan dari kode atau penomoran; 216 baris isinya kode saja. Dataset v2 tidak diubah."),
    ("G1p", "G", "Pemeriksaan bernama pendek (T3, T4, FT4, CD4, CA 125, LH, ...) dari PDF teks sebagai lapisan terpisah", "Selesai", "Claude", "-", "pilot/out/nama_pendek/", "1.204 baris siap pakai, 201 peraturan, 167 RS, 39 konsep; 125 baris perlu dicek tidak masuk graf. Parser beku tidak diubah (ambangnya dilonggarkan di memori). Pembaca PDF kedua setuju pada 1.004 dari 1.014 harga yang bisa dibandingkan."),
    ("G1k", "G", "Kelas kamar yang nyasar ke nama layanan dipindah ke kolom kelas (lapisan turunan, di graf)", "Selesai", "Claude", "-", "pilot/out/kelas_dari_nama/", "4.738 baris; 1.062 pindah ke konsep layanannya (kamar + kelas -> Akomodasi). Data tabular tidak diubah."),
    ("B4", "B", "OCR penuh 41 buku tarif scan + dataset tambahan (terpisah dari dataset v2)", "Selesai", "Claude", "-", "pilot/out/dataset_tambahan_ocr/", "Hasil pertama (sudah digantikan B9): 11.947 baris, 36 peraturan, 23 RS baru. Setelah pemeriksaan ulang (B6-B8): siap_pakai 7.124, perlu dicek 4.823; harga, nama, dan kelas yang dibetulkan disimpan nilai awalnya. Siap pakai sudah masuk graf (lapisan OCR graf v3, G1l) dan penjelajah (G1m)."),
    ("B6", "B", "Pastikan ulang baris siap pakai dan cek ulang baris perlu dicek (dataset tambahan OCR)", "Selesai", "Claude", "-", "pilot/out/dataset_tambahan_ocr/LAPORAN.md", "Bacaan ketiga RapidOCR 300 dpi untuk semua baris (harga 91,9% siap pakai terbaca lagi); aturan diperketat dari audit +-200 baris ke scan (koreksi harga salah, nama baris tetangga, nama rusak lolos, 40 halaman kosong di salinan OCR). Sampel akhir 24 baris: 23 harga cocok, 1 tak bisa dipastikan (kini perlu dicek). Risiko sisa: scan sangat miring (dikoreksi di B7: contoh 'PROSEDUR LUTUT (SEDANG)' ternyata benar)."),
    ("B7", "B", "Putaran kedua: cek ulang dengan garis tabel scan (kesejajaran nama-harga, baca sel harga, nama dari sel)", "Selesai", "Claude", "-", "pilot/src/sel_tabel.py", "Garis tabel terdeteksi di 862 dari 921 halaman. Nama-harga satu sel: 9.559 baris, beda sel 14. Sel harga dibaca ulang 400 dpi: 6.898 sepakat, 545 harga dibetulkan (30 di antaranya tadinya dianggap terverifikasi). 496 nama dari isi sel. Audit 12/12 per jenis; sampel akhir 24/24 harga siap pakai cocok."),
    ("B8", "B", "Putaran ketiga: tuntaskan keraguan tersisa (konfirmasi wajib, potongan harga, tabel berkolom kelas, label Executive)", "Selesai", "Claude", "-", "pilot/out/dataset_tambahan_ocr/LAPORAN.md", "Siap pakai wajib punya konfirmasi tambahan; 1.755 harga dikonfirmasi potongan kata, 36 dibetulkan; 119 'bertumpuk' dibantah garis tabel; 235 baris tabel berkolom kelas ditandai; 758 baris Gresik diberi label Executive/Non Executive dari judul kolom. Sampel akhir 16/16. Pola tabel kelas tercatat Non-kelas juga ada di dataset utama (+-5,5% baris Non-kelas)."),
    ("B9", "B", "Baca ulang 41 buku tarif scan per sel tabel, susun ulang dataset tambahan (menggantikan hasil B4-B8)", "Selesai", "Claude", "-", "pilot/out/dataset_tambahan_ocr/LAPORAN.md", "43.465 baris (dulu 11.947), siap pakai 43.168. 1.138 halaman dibaca PP-OCRv6; 7 dokumen kabur ditulis ulang dari gambar; 1.321 koreksi dari gambar. Uji ke gambar: 55 halaman acak, 2.452 harga, tidak ada yang salah selain 18 yang sudah ditandai ragu. Diperiksa pembuat data, belum oleh orang kedua."),
    ("B5", "B", "Tinjau 80 harga yang digitnya pudar di dataset tambahan OCR", "Belum", "Anda", "Rendah", "pilot/out/dataset_tambahan_ocr/tarif_tambahan.csv.gz", "verifikasi_ocr = ragu: Bombana 43, Banyumas 30, sisanya 7. 217 baris perlu dicek lainnya milik Tapin yang sudah ada di dataset utama."),
    ("G7", "G", "Tinjau konsep di penjelajah (mulai dari Antrean cek)", "Belum", "Anda", "Sedang", "pilot/penjelajah/", "Penilaian benar / salah gabung / ragu dibaca Claude untuk memperbaiki nama baku."),
    ("G1c", "G", "Nama baku v1: normalisasi berkonteks + model bintang + penjaga + tautan kode", "Selesai", "Claude", "-", "eksperimen/nama_baku/out/", "161.016 konsep; cakupan 49,9%; 39 uji unit penjaga."),
    ("G1d", "G", "Nama baku v1.2: gabung konsep yang terpecah (ejaan, awalan kategori, singkatan, daftar ganda)", "Selesai", "Claude", "-", "eksperimen/nama_baku/out_v2/", "134 anggota dilepas penjaga + 17.309 penggabungan (termasuk kode/angka sisa parser dibersihkan); cakupan 55,5%; v1 tidak diubah."),
    ("G2", "G", "Gold set pasangan layanan antar-RS (200 pasangan buta, dokumen pengembangan)", "Selesai", "Claude", "-", "eksperimen/nama_baku/out/gold_pasangan_v1.xlsx", "Lembar siap dinilai; manifest terpisah, jangan dibuka."),
    ("G3", "G", "Nilai gold_pasangan_v1.xlsx", "Belum", "Anda", "Tinggi", "", "Untuk ambang & ketepatan nama baku serta angka resmi uji encoder."),
    ("G4", "G", "Nilai 60 pasangan sampel_tinjau_gabung_ejaan.csv", "Belum", "Anda", "Sedang", "eksperimen/nama_baku/out_v2/", "Ketepatan penggabungan varian ejaan v1.1."),
    ("G5", "G", "Tinjau daftar_generik_untuk_ditinjau.csv (1.162 nama)", "Belum", "Anda", "Rendah", "eksperimen/nama_baku/out/", ""),
    ("G6", "G", "Putuskan sumber uji held-out untuk gold pasangan", "Belum", "Anda", "Sedang", "", "Pool cadangan akan terpakai bila dipilih."),
    ("H1", "H", "Baca penuh rujukan inti per tema", "Belum", "Anda", "Sedang", "literatur/", ""),
    ("H2", "H", "Draf paper 1 (dataset + akurasi ekstraksi)", "Belum", "Anda / Claude", "Sedang", "", "Setelah D9."),
    ("I1", "I", "Datasheet + kamus data + lisensi + DOI", "Belum", "Anda / Claude", "Sedang", "", "Putuskan juga apakah tabel LOINC ikut dirilis."),
    ("J1", "J", "Parser Permenkes -> Excel (mulai dari satu PDF contoh)", "Belum", "Anda / Claude", "Rendah", "", "Berguna untuk pembanding tarif JKN."),
]

ANGKA = [
    ("Peraturan / file PDF", "505 / 514", "dokumen.csv", ""),
    ("Rumah sakit / provinsi", "342-343 / 34", "rumah_sakit.csv", ""),
    ("Baris tarif", "479.733", "tarif.csv.gz @ cd71555", "SHA-256 febb4601...ddfa"),
    ("Harga cocok dengan teks baris PDF", "99,9% (451 tidak cocok)", "verifikasi_harga.csv", "Konsistensi teks, bukan akurasi."),
    ("Baris bertanda qc_masalah", "~14,9%", "tarif.csv.gz", ""),
    ("Cek visual 40 baris (v10): salah tak bertanda", "3-4 dari 40", "pilot/eval/cek_manual_40_v10.csv", "Bias optimistis: tidak untuk dikutip."),
    ("Nama layanan unik", "169.803", "pemetaan_kode.csv.gz", "Nama di >= 2 RS mencakup 42,5% baris."),
    ("Perutean kode (nama unik)", "ICD-9-CM 77% / LOINC 12% / Lokal 11%", "pemetaan_kode.csv.gz", "Heuristik per kategori."),
    ("Keyakinan usulan kode", "tinggi 22.454 / sedang 49.609 / rendah 78.792", "pemetaan_kode.csv.gz", "Belum divalidasi."),
    ("Gold set v3: dokumen / butir", "60 dok; 327 presisi + 33 kontrol; 119 cakupan", "PRAREGISTRASI_gold_v3.md", "Penilai 2: 120 + 33 + 30."),
    ("Gold set v3: pool cadangan 'sesudah'", "199 dokumen", "pool_cadangan_sesudah.txt", "Tidak boleh dibuka per dokumen."),
    ("Simulasi estimator utama (makro)", "bias < 0,1 pp; cakupan CI 88-90%", "simulasi_estimator_gold.py", "Kish ~30 dokumen efektif."),
    ("Variasi tarif awal", "826 grup; median p90/p10 4,36", "LAPORAN_variasi_awal.md", "Nama persis; harga nominal."),
    ("Kenaikan tarif antar-versi", "median 3,1%/tahun (63 RS)", "perubahan_versi.csv", "Bias seleksi: RS dengan >= 2 versi."),
    ("Dataset v2: layanan_kunci", "199.942 kunci (vs 180.354 nama_norm)", "dataset_v2/tarif_v2.csv.gz", "Nama <= 2 kata digabung bagian."),
    ("Dataset v2: kolom turunan terisi", "jenis_rawat 27,9%; satuan 11,0%; bagian kanonik 57,7%", "KAMUS_DATA_v2.md", "Heuristik."),
    ("Pemetaan v2: keputusan", "kuat 16.803 / lemah 59.350 / tanpa padanan 89.899 / lokal 33.887", "LAPORAN_pemetaan_v2.md", "Ambang sementara."),
    ("Pemetaan v2 vs baseline v1", "top-1 berubah 14,7% kunci berkode", "perbandingan_v1_v2.csv.gz", "Akurasi menunggu gold set kode."),
    ("Graf v2", "205.441 node; 1.366.046 relasi", "graf_v2/RINGKASAN_graf_v2.md", ""),
    ("Graf v3 (+ konsep nama baku v1.4)", "344.891 node; 1.971.968 relasi", "graf_v3/RINGKASAN_graf_v3.md", "Lapisan konsep belum divalidasi."),
    ("Nama baku v1 / v1.2 / v1.3 / v1.4: konsep", "161.016 / 143.841 / 144.011 / 143.321", "eksperimen/nama_baku/out, out_v2", "Ketepatan belum diukur."),
    ("Cakupan antar-RS (baris, id di >= 2 RS)", "nama persis 41,6% / nama baku v1 49,9% / v1.4 55,7%", "LAPORAN.md, LAPORAN_v2.md", "Tabrakan di dalam dokumen 1,7% (daftar ganda di tabel lain sengaja digabung sejak v1.2)."),
    ("Uji encoder nama -> konsep (hit@1, label silver)", "TF-IDF 76,1 / e5-small 70,4 / e5-base 69,8 / SapBERT 59,6 / hibrida 80,5 / hibrida + pemilih ulang 85,2", "eksperimen/banding_encoder/out/", "Label condong ke e5-small + TF-IDF; bukan angka resmi."),
    ("Variasi tarif per konsep v1.4", "1.330 grup; median p90/p10 4,40", "eksperimen/variasi_konsep/out_v14/", "Harga nominal."),
    ("ICD-9-CM 2010 vs v32", "46 kode baru; 0,4% tautan ke kode non-2010", "pilot/ref/icd9cm_2010/LAPORAN.md", ""),
]

RIWAYAT = [
    ("2026-11-18", "29b06f2..21eb259", "Pilot Rembang & Cimacan: tabel standar, graf, penjelajah graf, usulan kode ICD-9-CM/LOINC"),
    ("2026-11-19", "0b01a44..ca8c28d", "Konverter banyak dokumen; data BPK (4 batch); status BHP; graf 9 dokumen; variasi awal pilot"),
    ("2026-11-19", "b41aac9", "Uji parser skala besar pada 514 buku tarif"),
    ("2026-11-20", "6426e5e", "Dataset tarif standar BPK: 505 peraturan, 343 RS, 437.499 baris"),
    ("2026-11-20", "64d1690", "Verifikasi harga terhadap baris PDF: 99,89% cocok"),
    ("2026-11-20", "bab93d2..33984dc", "Pemetaan kode skala dataset BPK"),
    ("2026-11-20", "588acb0", "Cek visual pertama: 13 dari 40 salah tak bertanda"),
    ("2026-11-20", "b84b6cc..d9d407b", "OCR ulang halaman scan (RapidOCR) + pemilihan teks berbasis kosakata"),
    ("2026-11-20", "fcab50f..ad20895", "Putaran perbaikan parser 4-10, cek visual v4-v10"),
    ("2026-11-23", "2bc9f24", "literatur/CLAUDE.md: peta literatur dan matriks metode"),
    ("2026-11-23", "c604eb6..cb968f4", "Putaran 11-12: nomor baris OCR, S1/S2/S3/O2, lanjutan nama; parser dibekukan"),
    ("2026-11-23", "cd71555", "Rantai final: 479.733 baris"),
    ("2026-11-23", "664f297", "Gold set v1 (kemudian digantikan)"),
    ("2026-11-23", "6da0ef6", "Analisis variasi tarif awal (826 grup, 330 RS)"),
    ("2026-11-23", "7f160dc", "Gold set v2 (kemudian digantikan: kontrol bisa ditebak)"),
    ("2026-11-23", "cf898e3", "Gold set v3: kontrol buta, bobot cakupan sisi PDF, file penilai kedua"),
    ("2026-11-23", "f70fac9 (tag gold-v3-prereg)", "Pra-registrasi: estimator makro utama, aturan dikunci, pool cadangan, hash data"),
    ("2026-11-26", "1e3f8d0", "Excel progress proyek"),
    ("2026-12-11", "214bbfb..7d3f985", "Dataset v2 (kolom template), kamus alias v3, baseline pemetaan v1"),
    ("2026-12-11", "fd01540 + berikutnya", "Pemetaan v2, kandidat padanan, knowledge graph v2 semua peraturan"),
    ("2026-12-16", "a399290", "Eksperimen acuan normalisasi + tautan bertipe ke LOINC/ICD-9-CM"),
    ("2026-12-16", "71ca153..ac7ba2f", "Nama baku v1 (model bintang dua lapis, penjaga, tautan kode) + lembar gold pasangan v1"),
    ("2026-12-24", "0f57ba7", "Referensi ICD-9-CM edisi 2010 (CMS v27) + perbandingan v32"),
    ("2026-12-24", "27ee1d2, e137dc7", "Variasi tarif RQ3 per konsep nama baku v1 dan v1.1"),
    ("2026-12-24", "971326f..8313433", "Uji banding encoder (TF-IDF, e5-small/base, SapBERT, hibrida, jenis galat)"),
    ("2026-12-24", "a4a5e14", "Nama baku v1.1: gabung varian ejaan"),
    ("2026-12-24", "461bdc2, 84155d1", "MiniMind (sesi Claude Code lain)"),
    ("2026-12-24", "109958f", "Penjaga lat -> lateral; v1.1 melepas 108 anggota salah gabung"),
    ("2026-12-30", "faa4d44", "Knowledge graph v3: lapisan konsep nama baku untuk semua RS"),
    ("2026-12-30", "e26d27b", "Penjelajah graf v3 (tampilan pemeriksaan, tema Hallmark Console)"),
    ("2026-12-30", "31bf654", "Nama baku v1.2: gabung SGPT/SC/vena seksi dkk. (ejaan, awalan, singkatan, daftar ganda); graf, penjelajah, variasi dibangun ulang"),
    ("2026-12-30", "bb68bd1", "Bersihkan kode/angka sisa parser di nama baku; graf lingkungan node-link di penjelajah"),
    ("2026-12-30", "aa70c04..d26f7d9", "Lapisan turunan di graf: rincian komponen, paket lab, label kolom, kelas dari nama; filter tahun di penjelajah"),
    ("2026-12-30", "19d737d..12dfc44", "OCR penuh 41 buku tarif scan (versi pertama) dan tiga putaran pemeriksaan"),
    ("2027-01-01", "5b00230", "Lapisan OCR untuk graf v3 (dari versi pertama)"),
    ("2027-01-02", "c9a8119..a0680d6", "Buku tarif scan dibaca ulang per sel tabel: 43.465 baris, 43.168 siap pakai; lapisan graf OCR dibangun ulang"),
    ("2027-01-02", "603f965", "RS dan harga dari PDF scan tampil di penjelajah (42.940 baris yakin, 33 RS); konsep scan tidak lagi mencampur angka dan tanda < >"),
    ("2027-01-02", "f37815d", "Nama baku v1.3: 205 konsep yang mencampur batas ukuran (< 10 dan > 10) dipisah menjadi 421; graf v3, lapisan scan, variasi, dan penjelajah dibangun ulang"),
    ("2027-01-02", "cea13af", "Nama pemeriksaan pendek (T3, T4, CA 125, ...) dari PDF teks masuk graf: 1.204 baris, 167 RS; kode item dibuang dari nama (nama baku v1.4)"),
]

SARAN = [
    # no, saran, mengapa, cara, keluaran, RQ, prioritas, upaya
    (1, "Selesaikan gold set v3 dan laporkan RQ1",
     "Semua klaim mutu dataset bergantung pada angka ini; desain sudah dikunci.",
     "Uji coba 10-15 butir -> penilaian penuh -> penilai kedua -> skrip skor. Laporkan per strata + gabungan, CI apa adanya.",
     "Akurasi presisi & cakupan dengan CI; tabel per strata; ketelitian penilai.", "RQ1", "Tinggi", "5-6 jam penilai 1 + 2-3 jam penilai 2"),
    (2, "Taksonomi galat dan nilai flag QC sebagai detektor galat",
     "Menunjukkan bagian pipeline mana yang lemah dan apakah flag qc_masalah benar-benar berguna bagi pengguna data.",
     "Kodekan setiap galat gold (nama terpotong, kelas salah, komponen salah, digit, baris hilang); hitung presisi/recall flag_qc terhadap galat.",
     "Tabel jenis galat x strata; sensitivitas/spesifisitas flag QC.", "RQ1", "Tinggi", "1-2 hari setelah no. 1"),
    (3, "Gold set pemetaan kode dengan validasi ahli",
     "Pemetaan saat ini usulan otomatis; tanpa gold manusia tidak ada klaim RQ2.",
     "Sampel bertingkat nama unik (ICD-9-CM / LOINC / Lokal, frekuensi tinggi vs rendah); PMIK & analis lab menilai buta; pra-registrasi seperti gold ekstraksi; ukur juga 'tidak ada padanan'.",
     "hit@k dengan CI; proporsi tanpa padanan; kesepakatan ahli.", "RQ2", "Tinggi", "2-4 minggu (tergantung ahli)"),
    (4, "Bandingkan metode pemetaan lintas bahasa",
     "Kontribusi metodologis: seberapa jauh embedding multilingual, kamus istilah, LLM, dan fine-tuning membantu.",
     "Di atas gold no. 3: TF-IDF, e5 (query/passage), e5+kamus, reranker LLM, fine-tuning ringan; uji signifikansi berpasangan.",
     "Tabel perbandingan metode; analisis kesalahan.", "RQ2", "Sedang", "1-2 minggu"),
    (5, "Definisikan 'layanan setara' sebelum membandingkan harga",
     "Kasus 'Thorax' Rp 38.500 vs Rp 3,5 juta: nama pendek tanpa judul tabel menggabungkan rontgen dan CT.",
     "Kelompok = nama + judul tabel (kategori_asli), lalu sinonim lewat kode tervalidasi; beri versi.",
     "Definisi kelompok yang terdokumentasi; ukuran grup baru.", "RQ3", "Tinggi", "3-5 hari"),
    (6, "Model variasi tarif dengan kovariat RS dan waktu",
     "Rasio p90/p10 mentah mencampur beda waktu, kelas, dan wilayah.",
     "IHK kesehatan BPS; gabung kelas RS/BLUD/jumlah TT (RS Online/SIRS Kemenkes); model campuran log-harga dengan efek acak layanan dan RS.",
     "Dekomposisi variasi (antar-RS vs antar-wilayah vs waktu); faktor yang berasosiasi.", "RQ3", "Sedang", "2-3 minggu"),
    (7, "Bandingkan tarif RSUD dengan tarif JKN (INA-CBG / Permenkes)",
     "Pertanyaan kebijakan: seberapa jauh tarif umum RSUD berbeda dari tarif JKN untuk layanan serupa.",
     "Selesaikan parser Permenkes; petakan layanan RSUD ke grup/tarif JKN yang sebanding (hati-hati: paket CBG vs tarif per tindakan).",
     "Rasio tarif RSUD/JKN per jenis layanan dan kelas RS.", "Perluasan RQ3", "Sedang", "3-4 minggu"),
    (8, "Dinamika tarif dari waktu ke waktu",
     "Data punya urutan versi per RS (2001-2026).",
     "Panel RS dengan >= 2 versi; kenaikan riil setelah IHK; laporkan bias seleksi (RS yang memperbarui vs tidak).",
     "Laju kenaikan riil dan faktor penyerta.", "RQ3", "Rendah", "1-2 minggu"),
    (9, "Knowledge graph penuh dan uji manfaat graf untuk pencocokan",
     "RQ4 belum diuji; graf baru pilot 9 dokumen.",
     "Bangun graf 505 peraturan setelah no. 5 & 3; gold pasangan layanan antar-RS; bandingkan pencocokan nama/embedding vs embedding + fitur graf.",
     "Hasil RQ4; graf terbuka.", "RQ4", "Rendah", "3-4 minggu"),
    (10, "Rilis dataset sebagai resource",
      "Nilai utama proyek: dataset terbuka yang bisa ditelusuri ke halaman PDF.",
      "Datasheet for datasets, kamus data, lisensi data, versi + DOI (Zenodo), pernyataan batasan dan akurasi dari gold set; perhatikan lisensi LOINC.",
      "Dataset berversi dengan DOI; paper resource (mis. Scientific Data / Data in Brief, kandidat).", "Resource", "Sedang", "1-2 minggu setelah no. 1"),
    (11, "Uji generalisasi parser pada dokumen baru",
      "Bila parser diubah, perlu bukti perbaikan pada dokumen yang belum pernah dilihat.",
      "Ambil sampel baru dari 199 dokumen pool cadangan; ukur dengan prosedur yang sama; laporkan 'sebelum vs sesudah'.",
      "Akurasi sesudah perbaikan.", "RQ1", "Rendah (bila parser diubah)", "1 minggu + penilaian"),
]

RISIKO = [
    ("Penilai kedua yang naif tidak tersedia", "Ketelitian penilai dan kesepakatan tidak bisa diukur dengan bersih",
     "Cari mahasiswa/rekan di luar proyek; bila tidak ada, laporkan sebagai batasan."),
    ("PMIK / analis lab terlambat", "RQ2 tertunda", "Mulai dengan subset kecil; desain gold kode disiapkan lebih dulu."),
    ("CI terlalu sempit (Kish ~30 dokumen)", "Klaim presisi berlebihan", "Sajikan CI sebagai perkiraan kasar; laporkan per strata."),
    ("Paparan sampel (30/60 dokumen v3 pernah di v1/v2)", "Penilai pertama bisa terpengaruh",
     "Dilaporkan; uji sensitivitas tanpa 11 butir yang sama; penilai kedua naif."),
    ("Harga nominal lintas 25 tahun", "Variasi tercampur inflasi", "IHK kesehatan BPS; model dengan efek tahun."),
    ("Nama sama untuk layanan berbeda", "Variasi semu", "Kelompok nama + judul tabel; kode tervalidasi."),
    ("Lisensi LOINC", "Rilis data terhambat", "Rilis kode saja sesuai ketentuan; jangan sertakan tabel LOINC; sertakan pemberitahuan hak cipta."),
    ("Perubahan parser setelah evaluasi", "Hasil v3 tidak lagi mewakili data", "v3 = 'sebelum'; 'sesudah' dari pool cadangan."),
]

# ---------------------------------------------------------------------------------------------------------------
HEAD = PatternFill("solid", fgColor="1F4E78")
HFONT = Font(bold=True, color="FFFFFF")
THIN = Side(style="thin", color="BFBFBF")
BOX = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
STATUS_COLORS = {"Selesai": "C6EFCE", "Berjalan": "FFEB9C", "Belum": "F2F2F2", "Rencana": "DDEBF7", "Terblokir": "FFC7CE"}


def table(ws, head, rows, widths, start=1):
    for j, h in enumerate(head, 1):
        c = ws.cell(start, j, h)
        c.fill, c.font, c.alignment, c.border = HEAD, HFONT, WRAP, BOX
    for i, r in enumerate(rows, start + 1):
        for j, v in enumerate(r, 1):
            c = ws.cell(i, j, v)
            c.alignment, c.border = WRAP, BOX
    for j, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = ws.cell(start + 1, 1)
    ws.auto_filter.ref = f"A{start}:{get_column_letter(len(head))}{start + len(rows)}"


def color_status(ws, col, first, last):
    for k, v in STATUS_COLORS.items():
        ws.conditional_formatting.add(f"{col}{first}:{col}{last}",
                                      CellIsRule(operator="beginsWith" if False else "equal", formula=[f'"{k}"'],
                                                 fill=PatternFill("solid", fgColor=v)))


def main():
    wb = Workbook()
    ws = wb.active
    ws.title = "Ringkasan"
    ws["A1"] = "Progress proyek: Dataset & graf tarif RSUD Indonesia dari peraturan daerah"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"Status per {TANGGAL}. Sumber: repo branch claude/bts-i2c-2026-ieee-17zfxo, tag gold-v3-prereg (f70fac9)."
    total = round(sum(t[3] for t in TAHAPAN[:9]) / 9)
    ws["A3"] = f"Kemajuan rata-rata tahap A-I (bobot sama): {total}%"
    ws["A3"].font = Font(bold=True)
    table(ws, ["Tahap", "Tujuan / RQ", "Status", "% selesai", "Bukti", "Catatan"], TAHAPAN, [34, 14, 26, 10, 44, 80], start=5)
    for i in range(6, 6 + len(TAHAPAN)):
        ws[f"D{i}"].number_format = '0"%"'
    from openpyxl.formatting.rule import DataBarRule
    ws.conditional_formatting.add(f"D6:D{5 + len(TAHAPAN)}", DataBarRule(start_type="num", start_value=0, end_type="num",
                                                                          end_value=100, color="5B9BD5"))
    r = 7 + len(TAHAPAN)
    ws.cell(r, 1, "Tiga langkah berikut").font = Font(bold=True, size=12)
    nxt = ["1. Anda (kapan saja): uji coba 10-15 butir gold set v3, lalu penilaian penuh; unggah pra-registrasi ke OSF/Zenodo.",
           "2. Anda + penilai kedua: penilaian penuh gold set v3 (penilai kedua sebaiknya orang di luar proyek).",
           "3. Anda: nilai gold_pasangan_v1.xlsx (200 pasangan) dan unduh seri IHK kesehatan BPS ke pilot/ref/ihk/; Claude lalu mengukur nama baku dan menjalankan variasi harga riil."]
    for k, t in enumerate(nxt, r + 1):
        ws.cell(k, 1, t)
    ws.freeze_panes = None

    w2 = wb.create_sheet("Tugas")
    table(w2, ["ID", "Tahap", "Tugas", "Status", "PIC", "Prioritas", "Keluaran / bukti", "Catatan"], TUGAS,
          [6, 7, 58, 12, 18, 10, 40, 60])
    dv = DataValidation(type="list", formula1='"Selesai,Berjalan,Belum,Rencana,Terblokir"', allow_blank=False)
    w2.add_data_validation(dv)
    dv.add(f"D2:D{len(TUGAS) + 1}")
    color_status(w2, "D", 2, len(TUGAS) + 1)

    w3 = wb.create_sheet("Angka_kunci")
    table(w3, ["Ukuran", "Nilai", "Sumber", "Catatan"], ANGKA, [44, 40, 38, 50])

    w4 = wb.create_sheet("Riwayat")
    table(w4, ["Tanggal", "Commit", "Ringkasan"], RIWAYAT, [12, 26, 100])

    w5 = wb.create_sheet("Saran_lanjutan")
    table(w5, ["No", "Saran", "Mengapa", "Cara", "Keluaran", "RQ", "Prioritas", "Perkiraan upaya"], SARAN,
          [5, 34, 46, 60, 40, 12, 12, 22])

    w6 = wb.create_sheet("Risiko")
    table(w6, ["Risiko", "Dampak", "Mitigasi"], RISIKO, [40, 40, 70])

    out = os.path.join(HERE, "PROGRESS_proyek.xlsx")
    wb.save(out)
    print("->", out)


if __name__ == "__main__":
    main()
