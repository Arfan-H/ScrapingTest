# Dataset tambahan dari 41 buku tarif scan (dibaca ulang per sel tabel)

Versi ini menggantikan hasil OCR yang lama (11.947 baris). Parser beku, dataset v2, dan dataset utama tidak diubah.
Dibuat oleh `pilot/src/bangun_ocr_scan.py`; semua masukannya ada di repo, jadi bisa dibangun ulang tanpa OCR lagi.

## Ringkasan
- 41 file PDF, 36 peraturan, 34 RS, 1.077 halaman bertarif.
- **43.465 baris tarif.** 43.168 siap pakai, 297 perlu dicek:
  - peraturan sudah ada di dataset utama: 217
  - sebagian digit harga pudar di scan, bacaannya belum pasti: 80

## Kenapa versi lama rusak
- Parser beku bekerja per baris teks. Di scan yang miring atau rapat, dua baris tabel bercampur, jadi nama dan harga tertukar.
- Tesseract salah membaca banyak nama dan angka di tabel bergaris; 301 halaman tabel belum pernah dibaca.
- Dari 6.419 baris yang dulu berlabel siap pakai (di luar halaman ganda): 5.491 sama, 796 harganya benar tetapi namanya kurang
  lengkap atau rusak, 123 ternyata komponen (misalnya jasa sarana) dan bukan tarifnya, 9 bukan tarif atau salah baca.

## Cara yang sekarang
1. Halaman diluruskan, garis tabelnya dicari, lalu setiap sel dibaca dua mesin (PP-OCRv6 medium dan small). Bila bacaannya
   berbeda, PP-OCRv5 latin jadi penengah. Sel harga yang meragukan dibaca lagi khusus sebagai angka (`baca_angka.py`).
2. Baris disusun dari garis tabel, bukan dari baris teks. Arti tiap kolom (total, komponen, kelas, Executive, CITO) diambil
   dari kepala tabel dan, bila tidak terbaca, dari gambar (`kepala_manual_ocr.csv`).
3. Judul bagian dan butir induk ikut menjadi nama bila nama barisnya tidak berarti sendiri ("Sedang", "a. < 5 cm", "Kepala").
   Semua judul kelompok juga dibaca satu per satu: 2.285 baris yang hanya menyebut objek atau pesertanya dilengkapi judulnya
   (`judul_ikut_nama.csv`), misalnya "IgE RAST - Susu", "Parkir Mobil", "Sterilisasi - Set Hernia".
4. Tujuh dokumen dan beberapa halaman yang kabur ditulis ulang langsung dari gambar (`transkrip_ocr/`).
   Halaman transkrip menggantikan 187 baris mesin.
5. 1.317 koreksi dari gambar dicatat satu per satu di `koreksi_manual_ocr.csv`.

## Bukti tiap harga (kolom verifikasi_ocr, rinciannya di bukti_harga)
| bukti terkuat | baris |
|---|---|
| dibaca sama oleh mesin OCR lain (Tesseract/RapidOCR) di letak yang sama | 26.894 |
| jumlah komponennya tepat sama dengan total yang tercetak | 12.215 |
| dibaca langsung dari gambar | 2.140 |
| INA-CBG: nisbah antar-kelasnya tetap | 1.971 |
| komponen dan total di PDF memang tidak berjumlah; angkanya sudah dicocokkan dengan gambar | 155 |
| sebagian digit pudar, belum pasti | 80 |
| salah baca yang dibetulkan dari jumlah komponennya | 10 |

Selisih antar-mesin tidak dipilih dengan suara terbanyak: 362 harga yang dibaca lain oleh mesin lama dan 221 yang dibaca lain
oleh Tesseract per sel dilihat satu per satu di gambar. Bacaan baru yang benar, kecuali satu (Palembang hal. 26, sudah dibetulkan).

## Uji ke gambar (2 Januari 2027)
- 55 halaman acak dari hasil akhir: satu per dokumen (35), lalu 20 lagi. Isinya 1.610 baris dan 2.452 harga. Semua harganya
  sama dengan gambar, kecuali 18 harga Bombana dan Banyumas yang memang sudah ditandai ragu.
- Yang ditemukan hanya soal nama dan kategori (misalnya tujuan ambulans tanpa judul kendaraannya), dan sudah dibetulkan untuk
  semua dokumen.
- Uji silang dengan dataset utama (PDF teks): 25.335 harga layanannya juga ada di sana. Median nisbahnya 1,0 dan separuhnya di antara
  0,74 dan 1,45. Dari 13.632 harga yang pembandingnya sedikitnya 5 RS, 120 jauh di luar kisaran RS lain (38 di antaranya dari
  peraturan tahun 2000-2006). 21 potongan yang paling janggal dilihat di gambar, dan semuanya memang tercetak begitu
  (misalnya Palopo "Ganti Verband / Luka" 556.000).
- Kata di nama yang beda satu huruf dari istilah umum (sekitar 80, misalnya "Befibrilator", "Tendor Transfer") juga dilihat di
  gambar. Hampir semuanya memang salah ketik di PDF-nya dan dibiarkan; dua yang salah baca dibetulkan ("Warna", "harm").
- Ini uji sampel oleh pembuat data, bukan pemeriksaan semua baris oleh orang kedua.

## Yang masih perlu diketahui
- **80 harga masih ragu** karena digitnya pudar (Bombana, Banyumas, dan beberapa lainnya). Semuanya masuk perlu dicek.
- Harga yang janggal tetapi memang tercetak begitu dibiarkan, misalnya Jombang hal. 63 (355.555), Lamandau "Pelvis" (total 100.000
  padahal komponennya 170.000), dan total check up Palopo.
- Salah ketik yang maksudnya jelas dibaca sesuai maksudnya: Palembang hal. 26 "3.9375.00" menjadi 3.937.500, Maros hal. 66 "80.00"
  menjadi 80.000, Lamandau hal. 16 "20 0.000" menjadi 200.000. Sen dibuang (8.126.315,79 menjadi 8.126.315).
- Purworejo 2015: bagian bawah hal. 27, 30, 34, dan 42 terpotong di PDF, jadi beberapa baris tidak bisa diambil.
- Dua harga tidak punya nama di PDF dan tidak dimasukkan: Sibolga hal. 22 (110.000) dan Pinrang 2020 hal. 24 (20.000).
- Gianyar: satu halaman hilang di antara hal. 65 dan 66; butir 39-46 memakai judul umum "Layanan Patologi Klinik".
- Palembang: hal. PDF 25/26 dan 43/44 tertukar urutannya. Nomor halaman di data tetap nomor halaman PDF.
- Lampiran yang tercetak dua kali hanya dipakai sekali (1.145 baris salinan dibuang): Palopo hal. 54-85, Rejang Lebong 2019
  hal. 40, Mojokerto hal. 39.
- Judul yang tidak tercetak tetapi ditambahkan supaya barisnya jelas: Sumba Tengah hal. 11 "Tindakan Operatif", Lamandau hal. 39
  "Persalinan".
- Nama INA-CBG Kutai Kartanegara yang terpotong dilengkapi dari peraturan lain (Lahat 41/2017, Kampar 42/2017, Jombang 40/2019,
  Singkawang 2/2016). Nama yang tidak ada padanannya dibiarkan seperti tercetak.
- Magelang 2000 menulis tarifnya di pasal-pasal, sebagian besar hanya untuk kelas III A. Kelas lain dihitung dengan rumus di
  peraturannya (Pasal 24 dan 26), jadi tidak dijadikan baris.
- Catatan kaki berisi tarif (misalnya tambahan perawat ambulans Gresik hal. 38) tidak dijadikan baris.
- Nama ditulis seperti di PDF, termasuk salah ketiknya. Hanya spasi yang hilang dan salah baca mesin yang dirapikan
  (`ejaan_ocr.csv`), ditambah "02" untuk oksigen yang ditulis O2 dan huruf L di tempat I ("Lnstalasi"). Bacaan aslinya di
  nama_ocr_awal.

## Kolom baru
- `judul_induk`: judul-judul di atas baris itu, dari yang paling luar. Disusun mesin; yang ketahuan salah sudah dibuang
  (`judul_induk_ocr.csv`), tetapi yang menjadi pegangan adalah `kategori_asli`.
- `rincian_komponen`: komponen tarif (jasa sarana, jasa pelayanan, BHP, dr. Bedah, ...) dalam JSON.
- `isi_kelompok`: tindakan yang tercakup satu harga, misalnya "Tindakan Kecil, terdiri dari ...".
- `satuan`, `kode_pdf`, `nomor_pdf`, `bukti_harga`, `posisi_y` (tinggi baris di halaman, dalam pt).
- `flag_qc`: `nama_sama_harga_beda` dan `duplikat` artinya memang tercetak begitu di PDF; `komponen_tanpa_total` artinya PDF tidak
  mencantumkan jumlahnya.
- `tarif_id` memakai huruf S. Nomor lama berhuruf O tidak dipakai lagi.

## Per dokumen
| dokumen | RS | halaman | baris | siap pakai |
|---|---|---|---|---|
| PERBUP-BENGKULU-UTARA-29-2024 | RSUD Arga Makmur | 61 | 2.969 | 2.969 |
| PERBUP-BOMBANA-9-2021 | RSU Kabupaten Bombana | 12 | 818 | 775 |
| PERBUP-GIANYAR-9-2020 | RSU Payangan | 48 | 623 | 623 |
| PERBUP-GRESIK-36-2020 | RSUD Ibnu Sina Kabupaten Gresik | 33 | 2.783 | 2.782 |
| PERBUP-JOMBANG-40-2019 | RSUD Kabupaten Jombang | 72 | 3.370 | 3.370 |
| PERBUP-KUTAI-KARTANEGARA-22-2018 | RSUD Dayaku Raja | 21 | 2.312 | 2.312 |
| PERBUP-LAMANDAU-10-2022 | RSUD Lamandau | 34 | 810 | 810 |
| PERBUP-LUWU-UTARA-16-2015 | RSUD Andi Djemma Masamba | 3 | 95 | 95 |
| PERBUP-LUWU-UTARA-32-2021 | RSUD Andi Djemma Masamba | 17 | 649 | 649 |
| PERBUP-LUWU-UTARA-67-2019 | RSUD Andi Djemma Masamba | 1 | 33 | 33 |
| PERBUP-MAROS-70-2021 | RSUD dr. LA Palaloi Kabupaten Maros | 56 | 1.197 | 1.197 |
| PERBUP-MOJOKERTO-77-2013 | RSUD Raden Achmad Basoeni | 32 | 747 | 747 |
| PERBUP-NABIRE-24-2025 | RSUD Kabupaten Nabire | 95 | 3.665 | 3.665 |
| PERBUP-PANGKAJENE-DAN-KEPULAUAN-31-2017 | RSUD Kabupaten Pangkajenen DAN Kepulauan | 29 | 886 | 886 |
| PERBUP-PINRANG-29-2020 | RSU Lasinrang Kabupaten Pinrang | 19 | 624 | 624 |
| PERBUP-PINRANG-40-2021 | RSUD Madising Kabupaten Pinrang | 19 | 647 | 647 |
| PERBUP-PURWOREJO-168-2021 | RSUD Dr. Tjitrowardojo Purworejo | 45 | 544 | 544 |
| PERBUP-PURWOREJO-4-2015 | RSUD Saras Husada Purworejo | 18 | 405 | 405 |
| PERBUP-REJANG-LEBONG-1-2019 | RSUD Curup Kabupaten Rejang Lebong | 44 | 1.068 | 1.068 |
| PERBUP-REJANG-LEBONG-3-2025 | RSUD Kabupaten Rejang Lebong | 51 | 1.902 | 1.902 |
| PERBUP-SEKADAU-74-2024 | RSUD Sekadau | 46 | 807 | 807 |
| PERBUP-SUMBA-TENGAH-15-2019 | RSUD Waibakul | 6 | 360 | 358 |
| PERBUP-TAPIN-9-2013 | RSUD Datu Sanggul Rantau | 2 | 217 | 0 |
| PERDA-BANYUMAS-2-2006 | RSUD Ajibarang Kabupaten Banyumas | 5 | 597 | 567 |
| PERDA-DEPOK-3-2020 | RSUD Kota Depok | 57 | 2.207 | 2.207 |
| PERDA-KALIMANTAN-TENGAH-1-2001 | RSUD Dr.Doris Sylvanus Palangkaraya Kelas B Non Pendidikan | 10 | 269 | 269 |
| PERDA-LUWU-UTARA-4-2003 | RSUD Kabupaten Luwu Utara | 12 | 227 | 227 |
| PERDA-MAGELANG-14-2000 | RSUD Kabupaten Magelang | 38 | 636 | 633 |
| PERDA-MUARO-JAMBI-33-2009 | RSUD Kabupaten Muaro Jambi | 3 | 45 | 45 |
| PERDA-SUMATERA-SELATAN-13-2008 | RS Ernaldi Bahar | 7 | 370 | 370 |
| PERDA-TANJUNG-JABUNG-TIMUR-15-2002 | RSU Kabupaten Tanjung Jabung Timur | 7 | 138 | 137 |
| PERGUB-JAWA-BARAT-98-2016 | RSUD Al Ihsan Provinsi Jawa Barat | 45 | 7.139 | 7.139 |
| PERWALI-PALEMBANG-83-2022 | RSUD Gandus | 69 | 2.396 | 2.396 |
| PERWALI-PALOPO-03-2016 | RSUD Sawerigading Kota Palopo | 31 | 1.077 | 1.077 |
| PERWALI-SALATIGA-3-2025 | RSUD Kota Salatiga | 2 | 33 | 33 |
| PERWALI-SIBOLGA-3-2025 | RSU Dr. Ferdinand Lumbantobing Sibolga | 21 | 800 | 800 |
