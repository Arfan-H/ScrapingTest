# Mutu hasil parser dan nama layanan ganda (2026-12-30)

Angka di sini dihitung dari `pilot/out/dataset_v2/tarif_v2.csv.gz` (479.733 baris, parser beku `cb968f4`).

**Ini indikator, bukan akurasi.** Akurasi resmi (dicocokkan dengan gambar PDF) menunggu penilaian gold set ekstraksi
v3 yang sudah dipra-registrasi. Contoh yang dikutip hanya dari dokumen pengembangan.

## 1. Apakah hasil parser sudah benar?

### Harga
- **Sudah terukur:** 99,9% harga ada di teks baris PDF-nya: 456.533 cocok langsung dan 22.662 cocok gabungan. 451 baris
  tidak cocok, dan baris itu sudah ditandai.
- **Batasan:** "cocok" berarti angka itu terbaca dari teks baris. Itu belum membuktikan teksnya sama dengan gambar PDF
  (salah OCR), atau bahwa angka itu masuk ke kelas/kolom yang benar.
  - Cek visual 40 baris (v10) menemukan 3 sampai 4 salah tanpa tanda. Angka ini bias optimistis dan tidak untuk
    dikutip.
- **Rincian komponen:** jasa sarana dan jasa pelayanan tidak disimpan parser. Kini diturunkan di
  `pilot/out/komponen_turunan/` untuk 180.297 baris.

### Nama layanan
- **Sudah terukur:** 97% nama tanpa sisa kode atau angka.
- **Masalah yang diketahui:**
  - 3,0% nama membawa kode atau angka sisa parser. Ini dibersihkan di lapis nama baku v1.2.
  - 48.583 nama digabung dari beberapa baris PDF, dan 31.033 nama diambil dari baris atasnya.
  - Ada sisa OCR, mis. "Prostatektoml".
  - Nama multi-baris kadang terpotong: Bekasi 39/2021 hlm. 57 menyimpan "(SGOT, SGPT)" Rp 26.400, padahal tata letak
    barisnya pecah dua.

### Kelas kamar
- **Sudah terukur:** 20,6% baris berkelas standar (III, II, I, VIP, VVIP, Utama). 65,8% Non-kelas, yaitu tabel tanpa
  kolom kelas.
  - Pemetaan kolom kelas dicek di Pati 12/2021 hlm. 11: judul "II, I, UTAMA, VIP" terbaca benar.
- **Masalah yang diketahui:**
  - 7,1% baris punya judul kolom kelas yang tak terbaca ("kolom 1/3").
  - 6,6% berlabel lain. Termasuk 12.406 baris "RS kelas B/C" dari **PMK 36/2024**. Itu tarif PNBP rumah sakit di
    lingkungan Kejaksaan menurut kelas RUMAH SAKIT, bukan kelas kamar, dan bukan tarif RSUD.
  - Kelas yang ditulis sebagai judul bagian ("KELAS 2") tidak tertangkap sebagai kelas.

### Tarif per kamar
- **Sudah terukur:** 3.509 baris bernama kamar, rawat inap, atau akomodasi; 41,4% berkelas standar. Dari 229 nama
  kamar yang punya >= 2 kelas di satu dokumen, 6 (2,6%) urutan harganya tidak naik dari III ke VIP. Itu kemungkinan
  kolom tertukar.
- **Masalah yang diketahui:** 1.639 baris (46,7%) Non-kelas.
  - 11,7% di antaranya menulis kelasnya di nama ("Kamar Kelas I"), dan 1,6% hanya di judul tabel.
  - Sisanya umumnya bukan tarif kamar per kelas, mis. "Administrasi Rawat Inap" atau "Konseling ASI (1 kali/rawat
    inap)".

### Kategori
- **Sudah terukur:** 98,5% baris punya judul tabel/bagian asli.
- **Masalah yang diketahui:** `kategori_std` 55,3% jatuh ke "Tindakan Lain", karena pemetaan kategorinya masih kasar.

## 2. Nama sama, harga berbeda, di satu dokumen

57.701 pasangan dokumen x nama (49,9% baris) muncul dengan lebih dari satu harga. Itu bisa item yang berbeda. Pembeda
pertama yang tersimpan:

| Pembeda | Porsi |
|---|---|
| Kelas kamar | 58,7% |
| Halaman lain (tabel lain dengan judul sama) | 13,7% |
| Judul tabel/bagian (mis. rawat jalan vs rawat inap, MCU) | 12,7% |
| Varian (cito, eksekutif, luar jam kerja, reguler) | 6,4% |
| Jenis rawat | 3,1% |
| Komponen | 0,7% |
| Satuan | 0,3% |
| **Tidak ada pembeda tersimpan** | **4,4%** (2.540 kelompok, `nama_ganda_tanpa_pembeda.csv`) |

Jadi "kategori harga" (kelas, varian, jenis rawat) menjelaskan sekitar dua pertiga kasus. Sisanya dibedakan oleh
tabel tempat nama itu muncul.

Contoh pembeda yang hilang (dokumen pengembangan):
- Kelas ditulis sebagai judul bagian ("KELAS 2"), Boyolali 60/2021 hlm. 17.
- Sub-kelompok layanan di bawah judul yang sama: Jawa Tengah 34/2024 hlm. 30, "Ahli Gizi" Rp 25.000 dan Rp 50.000.
- Kolom harga yang judulnya tak terbaca: Boyolali 12/2018, "Tumpatan composit/sinar" dengan tiga harga.

Ini bahan perbaikan parser setelah gold set dinilai: judul bagian yang berisi kelas atau kategori harga perlu
ditangkap sebagai kelas atau varian.

## 3. Nama gabungan (paket) dan tanda "/"
- Nama "A/B" **bukan** paket. 59% berharga setara satu item, dan banyak yang sinonim ("AST/SGOT", "Urea/Ureum").
- Koma juga bisa berarti harga per tes. PMK 94/2024 hlm. 83 menulis "SGOT, SGPT | per pemeriksaan | 40.000".
- Paket dan harga gabungannya disusun di lapisan graf saja (`pilot/src/paket.py`, node `Paket` di graf v3). Rinciannya
  ada di `pilot/out/graf_v3/RINGKASAN_graf_v3.md`.
