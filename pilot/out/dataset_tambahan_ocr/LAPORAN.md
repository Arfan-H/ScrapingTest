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
  - **siap_pakai: 8,266**. Harga terverifikasi, nama layanan terbaca, dan tidak ada
    tanda masalah lain.
  - perlu_dicek: 3,681. Alasannya (satu baris bisa punya lebih dari satu):
    - nama layanan rusak atau tak dikenal: 1,610
    - harga belum terverifikasi: 1,351
    - ada angka lain di kanan harga (mungkin komponen, bukan total): 590
    - dua baris tabel terbaca bertumpuk (nama/harga bisa tertukar): 522
    - bukan angka terakhir di baris (mungkin komponen): 346
    - angka-kata-angka di satu baris (mungkin dua tabel berdampingan): 270
    - peraturan sudah ada di dataset utama: 219
    - nama layanan memuat sisa angka harga: 140
    - komponen dari baris yang totalnya sudah tercatat: 67
    - total di depan, harga tersimpan mungkin komponen: 54

## Verifikasi harga
- dua mesin OCR sepakat di baris yang sama: 7,149
- jumlah komponen cocok: 2,224
- belum terverifikasi: 1,351
- dua mesin sepakat, tetapi ada angka lain di kanan harga (mungkin komponen): 590
- bacaan ulang 400 dpi sepakat dengan harga tersimpan: 322
- harga dibetulkan: RapidOCR dan bacaan ulang Tesseract sepakat: 128
- harga dibetulkan: komponen berjumlah persis total: 116
- komponen dari baris yang totalnya sudah tercatat: 67

## Baca ulang dan perbaikan (pilot/src/baca_ulang_ocr.py)
- Harga dibetulkan: 244 baris. Harga awal disimpan di harga_ocr_awal, alasannya di
  catatan_baca_ulang.
  - Dibetulkan bila komponen berjumlah persis sama dengan total (hanya tabel tanpa kolom kelas, tepat satu kelompok
    jumlah).
  - Atau bila RapidOCR dan bacaan ulang Tesseract 400 dpi sepakat pada satu angka.
- Nama dibetulkan: 2,756 baris. Nama dari bacaan RapidOCR
  yang sebaris dipakai bila kata-katanya jelas lebih dikenal. Nama awal disimpan di nama_ocr_awal.

## Cek manual ke gambar scan (2026-12-30)
Baris diambil acak, satu per dokumen, lalu dicocokkan dengan potongan gambar scan di posisi barisnya.
- Uji awal (8 file): 7 harga terverifikasi yang terbaca di gambar semuanya benar. 3 dari 3 harga belum terverifikasi
  memang salah baca, mis. "Cruris Ap-Lateral" terbaca 1.300.007 padahal 130.000/250.000.
- Dua putaran berikutnya, masing-masing 12 baris "siap pakai":
  - 18 benar.
  - 3 tidak bisa dipastikan karena potongan gambarnya tidak memuat angka.
  - 3 bermasalah, dan semuanya sekarang tersaring ke perlu_dicek oleh pemeriksaan tambahan:
    - komponen terbaca sebagai total karena baris scan miring terpotong ("Vaginal/Rectal Toucher" 15.000, totalnya
      20.000);
    - komponen pertama rusak OCR ("Sitologi Cairan Efusi" 200.000, totalnya 400.000);
    - dua tabel berdampingan.
- Nama layanan dari scan masih bisa salah eja ("Debridemen lika"). Nama yang terlalu rusak masuk perlu_dicek.
- Setelah baca ulang dan perbaikan:
  - 12 baris "siap pakai" acak: 11 benar atau masuk akal, dan 1 tidak bisa dipastikan karena potongan gambarnya tidak
    memuat angka. Tidak ada yang salah.
  - Perbaikan yang dicek benar, mis. "Anti Toxoplasma IgM (ELISA)" 255.000 -> 235.000, "Perawatan luka kolostomi per
    hari" 280.001 -> 28.000, "Siswa SMK... 28.000 + 22.000" 2.200 -> 50.000, dan nama "Tw UU" -> "Retikulosit".
  - Dua jebakan ditutup:
    - di tabel berkolom kelas, jumlah bisa milik kelas lain, jadi koreksi jumlah tidak dipakai di sana;
    - nama dari dua baris bertumpuk ("Pelayanan Berat Pelayanan Sedang") kini hanya diambil dari kotak yang sebaris.

## Per peraturan
| dokumen_id                              | nama_rs                                                    |   tahun | jenis_scan   |   baris |   siap_pakai |   persen_siap | dokumen_sudah_ada   |
|:----------------------------------------|:-----------------------------------------------------------|--------:|:-------------|--------:|-------------:|--------------:|:--------------------|
| PERBUP-LUWU-UTARA-67-2019               | RSUD Andi Djemma Masamba                                   |    2019 | scan         |       8 |            8 |           100 | False               |
| PERBUP-LUWU-UTARA-16-2015               | RSUD Andi Djemma Masamba                                   |    2015 | scan         |       2 |            2 |           100 | False               |
| PERBUP-NABIRE-24-2025                   | RSUD Kabupaten Nabire                                      |    2025 | scan         |     331 |          323 |            98 | False               |
| PERBUP-MAROS-70-2021                    | RSUD dr. LA Palaloi Kabupaten Maros                        |    2021 | scan         |     764 |          700 |            92 | False               |
| PERWALI-SIBOLGA-3-2025                  | RSU Dr. Ferdinand Lumbantobing Sibolga                     |    2025 | teks_rusak   |     260 |          239 |            92 | False               |
| PERBUP-SEKADAU-74-2024                  | RSUD Sekadau                                               |    2024 | scan         |     593 |          539 |            91 | False               |
| PERDA-MUARO-JAMBI-33-2009               | RSUD Kabupaten Muaro Jambi                                 |    2009 | teks_rusak   |      29 |           26 |            90 | False               |
| PERDA-TANJUNG-JABUNG-TIMUR-15-2002      | RSU Kabupaten Tanjung Jabung Timur                         |    2002 | teks_rusak   |      18 |           16 |            89 | False               |
| PERBUP-PINRANG-29-2020                  | RSU Lasinrang Kabupaten Pinrang                            |    2020 | scan         |     226 |          199 |            88 | False               |
| PERDA-LUWU-UTARA-4-2003                 | RSUD Kabupaten Luwu Utara                                  |    2003 | scan         |     166 |          146 |            88 | False               |
| PERBUP-PURWOREJO-4-2015                 | RSUD Saras Husada Purworejo                                |    2015 | scan         |     167 |          145 |            87 | False               |
| PERBUP-PANGKAJENE-DAN-KEPULAUAN-31-2017 | RSUD Kabupaten Pangkajenen DAN Kepulauan                   |    2017 | scan         |     588 |          507 |            86 | False               |
| PERDA-DEPOK-3-2020                      | RSUD Kota Depok                                            |    2020 | scan         |     411 |          348 |            85 | False               |
| PERBUP-LAMANDAU-10-2022                 | RSUD Lamandau                                              |    2022 | scan         |     392 |          334 |            85 | False               |
| PERWALI-PALOPO-03-2016                  | RSUD Sawerigading Kota Palopo                              |    2016 | campuran     |    1075 |          877 |            82 | False               |
| PERWALI-PALEMBANG-83-2022               | RSUD Gandus                                                |    2022 | campuran     |     388 |          320 |            82 | False               |
| PERBUP-LUWU-UTARA-32-2021               | RSUD Andi Djemma Masamba                                   |    2021 | scan         |     186 |          149 |            80 | False               |
| PERBUP-MOJOKERTO-77-2013                | RSUD Raden Achmad Basoeni                                  |    2013 | scan         |      72 |           56 |            78 | False               |
| PERBUP-BENGKULU-UTARA-29-2024           | RSUD Arga Makmur                                           |    2024 | scan         |     195 |          140 |            72 | False               |
| PERBUP-GIANYAR-9-2020                   | RSU Payangan                                               |    2020 | teks_rusak   |     439 |          305 |            69 | False               |
| PERDA-MAGELANG-14-2000                  | RSUD Kabupaten Magelang                                    |    2000 | teks_rusak   |     374 |          247 |            66 | False               |
| PERBUP-PURWOREJO-168-2021               | RSUD Dr. Tjitrowardojo Purworejo                           |    2021 | teks_rusak   |     171 |          112 |            65 | False               |
| PERBUP-KUTAI-KARTANEGARA-22-2018        | RSUD Dayaku Raja                                           |    2018 | teks_rusak   |     165 |          104 |            63 | False               |
| PERBUP-GRESIK-36-2020                   | RSUD Ibnu Sina Kabupaten Gresik                            |    2020 | scan         |    1298 |          795 |            61 | False               |
| PERBUP-REJANG-LEBONG-3-2025             | RSUD Kabupaten Rejang Lebong                               |    2025 | scan         |     470 |          279 |            59 | False               |
| PERGUB-JAWA-BARAT-98-2016               | RSUD Al Ihsan Provinsi Jawa Barat                          |    2016 | scan         |    1479 |          833 |            56 | False               |
| PERBUP-PINRANG-40-2021                  | RSUD Madising Kabupaten Pinrang                            |    2021 | scan         |     184 |           99 |            54 | False               |
| PERBUP-REJANG-LEBONG-1-2019             | RSUD Curup Kabupaten Rejang Lebong                         |    2019 | teks_rusak   |      19 |            9 |            47 | False               |
| PERBUP-SUMBA-TENGAH-15-2019             | RSUD Waibakul                                              |    2019 | teks_rusak   |      59 |           23 |            39 | False               |
| PERBUP-JOMBANG-40-2019                  | RSUD Kabupaten Jombang                                     |    2019 | scan         |     747 |          284 |            38 | False               |
| PERDA-SUMATERA-SELATAN-13-2008          | RS Ernaldi Bahar                                           |    2008 | teks_rusak   |     116 |           41 |            35 | False               |
| PERDA-KALIMANTAN-TENGAH-1-2001          | RSUD Dr.Doris Sylvanus Palangkaraya Kelas B Non Pendidikan |    2001 | teks_rusak   |      78 |           27 |            35 | False               |
| PERDA-BANYUMAS-2-2006                   | RSUD Ajibarang Kabupaten Banyumas                          |    2006 | teks_rusak   |     162 |           33 |            20 | False               |
| PERBUP-BOMBANA-9-2021                   | RSU Kabupaten Bombana                                      |    2021 | teks_rusak   |      63 |            1 |             2 | False               |
| PERBUP-TAPIN-9-2013                     | RSUD Datu Sanggul Rantau                                   |    2013 | teks_rusak   |     219 |            0 |             0 | True                |
| PERWALI-SALATIGA-3-2025                 | RSUD Kota Salatiga                                         |    2025 | teks_rusak   |      33 |            0 |             0 | False               |
