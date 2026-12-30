# Dataset tambahan dari 41 buku tarif scan (OCR penuh)

Parser beku dijalankan pada salinan PDF berlapis teks hasil OCR penuh (`pilot/src/ocr_penuh.py`).
- Teks dibaca Tesseract 5 (ind+eng) pada 300 dpi.
- RapidOCR pada 200 dpi dipakai sebagai mesin kedua.
- Dataset utama dan dataset v2 tidak diubah.

## Ringkasan
- File: 41 dari 41. Peraturan: 36; 1 di antaranya sudah ada di dataset
  utama (file lain dari peraturan yang sama, ditandai dokumen_sudah_ada).
- RS: 34; 23 RS belum ada di dataset utama.
- Baris tarif: 11,947. Di peraturan yang belum ada di dataset utama: 11,728.
- Kelompok:
  - **siap_pakai: 6,767**. Harga terverifikasi, nama layanan terbaca, dan tidak ada
    tanda masalah lain.
  - perlu_dicek: 5,180. Alasannya (satu baris bisa punya lebih dari satu):
    - nama layanan rusak atau tak dikenal: 3,836
    - harga belum terverifikasi: 1,310
    - ada angka lain di kanan harga (mungkin komponen, bukan total): 576
    - dua baris tabel terbaca bertumpuk (nama/harga bisa tertukar): 522
    - bukan angka terakhir di baris (mungkin komponen): 347
    - mesin OCR kedua membaca angka lain di baris ini: 338
    - angka-kata-angka di satu baris (mungkin dua tabel berdampingan): 270
    - peraturan sudah ada di dataset utama: 219
    - nama layanan memuat sisa angka harga: 203
    - baris di scan tidak bisa dipastikan (harga yang sama ada di baris lain): 83
    - komponen dari baris yang totalnya sudah tercatat: 70
    - total di depan, harga tersimpan mungkin komponen: 61

## Verifikasi harga
- dua mesin OCR sepakat di baris yang sama: 7,148
- jumlah komponen cocok: 2,225
- belum terverifikasi: 1,310
- dua mesin sepakat, tetapi ada angka lain di kanan harga (mungkin komponen): 576
- bacaan ulang RapidOCR 300 dpi sepakat dengan harga tersimpan: 268
- harga dibetulkan: RapidOCR dan bacaan ulang Tesseract sepakat: 203
- harga dibetulkan: komponen berjumlah persis total: 147
- komponen dari baris yang totalnya sudah tercatat: 70

## Baca ulang dan perbaikan (pilot/src/baca_ulang_ocr.py)
Pita baris yang harganya belum terverifikasi atau mungkin komponen dibaca ulang. Ada dua versi bacaan ulang, keduanya
dipakai: versi 1 (Tesseract psm 7 400 dpi dan RapidOCR pada potongan tipis, dibekukan di baca_ulang.json.gz) dan versi 2
(Tesseract 300 dpi dan RapidOCR 300 dpi berubin pada potongan dengan ruang konteks, di baca_ulang_v2.json.gz). Harga awal
disimpan di harga_ocr_awal, nama awal di nama_ocr_awal, alasannya di catatan_baca_ulang.
- Harga dibetulkan: 350 baris.
  - 147 karena komponen berjumlah persis sama dengan total
    (hanya tabel tanpa kolom kelas, tepat satu kelompok jumlah, dan bacaan memuat sedikitnya sebanyak angka baris
    parser).
  - 203 karena RapidOCR dan Tesseract yang membaca ulang sama-sama
    membaca satu angka berformat harga yang sama, tidak ada bacaan ulang yang membaca harga tersimpan, dan bacaan ulang
    tidak sekadar kehilangan digit depan harga tersimpan (15.000 yang terbaca ulang 5.000 tidak diubah).
- Harga tersimpan yang terbaca lagi oleh RapidOCR saat dibaca ulang (bacaan_ulang_sepakat):
  268 baris. Tesseract yang membaca ulang dirinya sendiri tidak dihitung
  sebagai bukti, karena bisa mengulang salah baca yang sama ("laparoskopi" 60.000 terbaca 60.002 dua kali).
- Nama dibetulkan: 1,163 baris.
  - 1,107 dari kotak RapidOCR di baris
    harga yang sama (rantai angka diikuti dari harga ke kiri), hanya bila nama tersimpan tidak terbaca, nama RapidOCR
    terbaca, keduanya mirip (>= 0,5), dan pita memang baris parser ini.
  - 56 karena Tesseract dan RapidOCR membaca
    nama yang sama persis pada pita satu baris yang harganya juga terbaca lagi, tanpa kata yang hilang (nama tempat seperti
    "Mangun Harja" tidak ada di kosakata tarif).
- Nama dianggap terbaca bila semua katanya (>= 3 huruf) dikenal kosakata tarif, atau kata isi yang dikenal (>= 4 huruf,
  bukan kata umum seperti "tindakan", "per", "pemeriksaan") sedikitnya dua kali jumlah kata yang tak dikenal. Nama yang
  hanya berisi kata umum ("hari", "Kelas") dan nama satu kata pendek ("Pfr") yang tidak dibaca sama oleh mesin lain
  tidak dianggap terbaca. Koreksi ejaan dengan
  kosakata pernah dicoba lalu dibuang: ia mengubah nama sampah menjadi kata kamus ("Geese zhona" -> "Reese zona") dan salah
  membetulkan ("Terars" -> "Teras", padahal di PDF "Terapi").

## Bacaan ketiga untuk semua baris (konfirmasi_harga, konfirmasi_nama)
Setiap pita baris dibaca sekali lagi oleh RapidOCR 300 dpi (resolusi lain dari bacaan RapidOCR pertama di 200 dpi). Hanya
teks yang melintasi garis tengah pita yang diambil. Tidak menemukan harga BUKAN bukti salah: garis tengah bisa meleset dari
sel harga pada sel bertingkat atau scan miring.
- konfirmasi_harga, semua baris: ya 9,461, tak_terbaca 1,649, - 477, konflik 338, beda 22.
- konfirmasi_harga, baris siap_pakai: ya 6,222, tak_terbaca 516, - 22, beda 7.
  - ya: harga tersimpan terbaca lagi.
  - beda: baris berharga tunggal; bacaan ketiga membaca satu angka lain, padahal RapidOCR 200 dpi dulu membaca harga
    tersimpan (dua bacaan lawan satu).
  - konflik: seperti beda, tetapi RapidOCR tidak pernah membaca harga tersimpan; baris masuk perlu_dicek.
- konfirmasi_nama (mesin lain dari sumber nama tersimpan): ya 4,165, tak_terbaca 4,033, mirip 3,126, - 623.
  "ya" = kata-katanya sama persis, "mirip" = kemiripan >= 0,75. Nama yang tidak dikenal kosakata tarif tetap boleh siap
  pakai bila konfirmasi_nama "ya".

## Cek manual ke gambar scan (30 Desember 2026)
Baris diambil acak, satu per dokumen, lalu dicocokkan dengan potongan gambar scan di posisi barisnya.
- Putaran awal (sebelum baca ulang): harga terverifikasi yang terlihat di gambar umumnya benar, dan harga belum
  terverifikasi memang sering salah baca ("Cruris Ap-Lateral" terbaca 1.300.007 padahal 130.000/250.000).
- Putaran pemeriksaan ulang (bacaan ketiga untuk semua baris, sekitar 200 baris dilihat). Kesalahan yang ditemukan dan
  ditutup dengan aturan:
  - perbaikan harga yang salah: "Gula Darah" 15.000 diubah 5.000 (digit depan samar), "luka bakar 20-40 %" diubah 2.040
    (angka di nama terbaca sebagai harga), "IUD: Kontrol" dan "PROSEDUR ... (SEDANG)" diganti total kelompok kolom lain;
  - nama dari baris tetangga: "Test SPM" menjadi "Eysenck's Q", "Feeding Aid" menjadi "Pasak Tuang", "Inlay/Onlay
    Composite" menjadi "Gigi tiruan sebagian ...";
  - nama rusak yang lolos: "Reese zona" (hasil koreksi ejaan, kini dibuang), "Tw ion) z0ocol", "Pfr", "LIL", "hari";
  - 40 halaman dari 5 file tampil kosong di salinan OCR (teks vektor ikut terhapus); bacaan ulang kini dari PDF asli.
- Sampel akhir, 24 baris siap_pakai (satu per dokumen): 23 harganya cocok dengan scan. 1 tidak bisa dipastikan karena pita
  yang ditemukan ternyata baris lain berharga sama; baris seperti ini kini masuk perlu_dicek. "Mobil Jenazah" 20.000 adalah
  komponen jasa sarana dan memang tercatat begitu di kolom komponen.
- Nama di siap_pakai sebagian masih tidak lengkap: hanya satu baris dari nama bertingkat, atau tanpa judul kelompoknya
  ("Melalui Stoma", "Dengan Komplikasi").
- Risiko yang tersisa: pada scan yang sangat miring, harga bisa milik baris tetangga walaupun dua mesin sepakat dan
  jumlahnya cocok. Ditemukan satu: "PROSEDUR LUTUT DAN TUNGKAI BAWAH SELAIN KAKI (SEDANG)" mendapat angka baris (BERAT).
  Pemeriksaan otomatis untuk ini dicoba, tetapi terlalu banyak salah tandai (1-3 benar dari 12), jadi tidak dipakai.

## Per peraturan
| dokumen_id                              | nama_rs                                                    |   tahun | jenis_scan   |   baris |   siap_pakai |   persen_siap | dokumen_sudah_ada   |
|:----------------------------------------|:-----------------------------------------------------------|--------:|:-------------|--------:|-------------:|--------------:|:--------------------|
| PERBUP-LUWU-UTARA-67-2019               | RSUD Andi Djemma Masamba                                   |    2019 | scan         |       8 |            8 |           100 | False               |
| PERDA-TANJUNG-JABUNG-TIMUR-15-2002      | RSU Kabupaten Tanjung Jabung Timur                         |    2002 | teks_rusak   |      18 |           16 |            89 | False               |
| PERBUP-SEKADAU-74-2024                  | RSUD Sekadau                                               |    2024 | scan         |     593 |          509 |            86 | False               |
| PERBUP-NABIRE-24-2025                   | RSUD Kabupaten Nabire                                      |    2025 | scan         |     331 |          271 |            82 | False               |
| PERDA-LUWU-UTARA-4-2003                 | RSUD Kabupaten Luwu Utara                                  |    2003 | scan         |     166 |          134 |            81 | False               |
| PERBUP-PINRANG-29-2020                  | RSU Lasinrang Kabupaten Pinrang                            |    2020 | scan         |     226 |          180 |            80 | False               |
| PERWALI-PALEMBANG-83-2022               | RSUD Gandus                                                |    2022 | campuran     |     388 |          304 |            78 | False               |
| PERBUP-MAROS-70-2021                    | RSUD dr. LA Palaloi Kabupaten Maros                        |    2021 | scan         |     764 |          594 |            78 | False               |
| PERDA-MUARO-JAMBI-33-2009               | RSUD Kabupaten Muaro Jambi                                 |    2009 | teks_rusak   |      29 |           22 |            76 | False               |
| PERBUP-PANGKAJENE-DAN-KEPULAUAN-31-2017 | RSUD Kabupaten Pangkajenen DAN Kepulauan                   |    2017 | scan         |     588 |          437 |            74 | False               |
| PERBUP-LAMANDAU-10-2022                 | RSUD Lamandau                                              |    2022 | scan         |     392 |          288 |            73 | False               |
| PERWALI-PALOPO-03-2016                  | RSUD Sawerigading Kota Palopo                              |    2016 | campuran     |    1075 |          743 |            69 | False               |
| PERDA-DEPOK-3-2020                      | RSUD Kota Depok                                            |    2020 | scan         |     411 |          282 |            69 | False               |
| PERBUP-LUWU-UTARA-32-2021               | RSUD Andi Djemma Masamba                                   |    2021 | scan         |     186 |          120 |            65 | False               |
| PERBUP-BENGKULU-UTARA-29-2024           | RSUD Arga Makmur                                           |    2024 | scan         |     195 |          127 |            65 | False               |
| PERWALI-SIBOLGA-3-2025                  | RSU Dr. Ferdinand Lumbantobing Sibolga                     |    2025 | teks_rusak   |     260 |          164 |            63 | False               |
| PERBUP-PURWOREJO-4-2015                 | RSUD Saras Husada Purworejo                                |    2015 | scan         |     167 |          104 |            62 | False               |
| PERBUP-MOJOKERTO-77-2013                | RSUD Raden Achmad Basoeni                                  |    2013 | scan         |      72 |           41 |            57 | False               |
| PERBUP-GRESIK-36-2020                   | RSUD Ibnu Sina Kabupaten Gresik                            |    2020 | scan         |    1298 |          708 |            55 | False               |
| PERBUP-KUTAI-KARTANEGARA-22-2018        | RSUD Dayaku Raja                                           |    2018 | teks_rusak   |     165 |           82 |            50 | False               |
| PERBUP-LUWU-UTARA-16-2015               | RSUD Andi Djemma Masamba                                   |    2015 | scan         |       2 |            1 |            50 | False               |
| PERBUP-REJANG-LEBONG-3-2025             | RSUD Kabupaten Rejang Lebong                               |    2025 | scan         |     470 |          228 |            49 | False               |
| PERGUB-JAWA-BARAT-98-2016               | RSUD Al Ihsan Provinsi Jawa Barat                          |    2016 | scan         |    1479 |          664 |            45 | False               |
| PERBUP-PURWOREJO-168-2021               | RSUD Dr. Tjitrowardojo Purworejo                           |    2021 | teks_rusak   |     171 |           72 |            42 | False               |
| PERBUP-PINRANG-40-2021                  | RSUD Madising Kabupaten Pinrang                            |    2021 | scan         |     184 |           78 |            42 | False               |
| PERDA-MAGELANG-14-2000                  | RSUD Kabupaten Magelang                                    |    2000 | teks_rusak   |     374 |          148 |            40 | False               |
| PERBUP-GIANYAR-9-2020                   | RSU Payangan                                               |    2020 | teks_rusak   |     439 |          173 |            39 | False               |
| PERBUP-REJANG-LEBONG-1-2019             | RSUD Curup Kabupaten Rejang Lebong                         |    2019 | teks_rusak   |      19 |            6 |            32 | False               |
| PERBUP-JOMBANG-40-2019                  | RSUD Kabupaten Jombang                                     |    2019 | scan         |     747 |          208 |            28 | False               |
| PERBUP-SUMBA-TENGAH-15-2019             | RSUD Waibakul                                              |    2019 | teks_rusak   |      59 |           16 |            27 | False               |
| PERDA-KALIMANTAN-TENGAH-1-2001          | RSUD Dr.Doris Sylvanus Palangkaraya Kelas B Non Pendidikan |    2001 | teks_rusak   |      78 |           16 |            21 | False               |
| PERDA-SUMATERA-SELATAN-13-2008          | RS Ernaldi Bahar                                           |    2008 | teks_rusak   |     116 |           16 |            14 | False               |
| PERDA-BANYUMAS-2-2006                   | RSUD Ajibarang Kabupaten Banyumas                          |    2006 | teks_rusak   |     162 |            7 |             4 | False               |
| PERBUP-BOMBANA-9-2021                   | RSU Kabupaten Bombana                                      |    2021 | teks_rusak   |      63 |            0 |             0 | False               |
| PERBUP-TAPIN-9-2013                     | RSUD Datu Sanggul Rantau                                   |    2013 | teks_rusak   |     219 |            0 |             0 | True                |
| PERWALI-SALATIGA-3-2025                 | RSUD Kota Salatiga                                         |    2025 | teks_rusak   |      33 |            0 |             0 | False               |
