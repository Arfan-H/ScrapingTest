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
  - **siap_pakai: 7,130**. Harga terverifikasi, nama layanan terbaca, dan tidak ada
    tanda masalah lain.
  - perlu_dicek: 4,817. Alasannya (satu baris bisa punya lebih dari satu):
    - nama layanan rusak atau tak dikenal: 3,376
    - harga belum terverifikasi: 788
    - ada angka lain di kanan harga (mungkin komponen, bukan total): 571
    - dua baris tabel terbaca bertumpuk (nama/harga bisa tertukar): 522
    - bukan angka terakhir di baris (mungkin komponen): 338
    - angka-kata-angka di satu baris (mungkin dua tabel berdampingan): 270
    - peraturan sudah ada di dataset utama: 219
    - nama layanan memuat sisa angka harga: 181
    - mesin OCR kedua membaca angka lain di baris ini: 134
    - baris di scan tidak bisa dipastikan (harga yang sama ada di baris lain): 83
    - komponen dari baris yang totalnya sudah tercatat: 70
    - total di depan, harga tersimpan mungkin komponen: 61
    - nama dan harga dipisah garis tabel (bisa beda baris): 14
    - sel harga terbaca lain oleh dua mesin (lihat harga_sel): 3

## Verifikasi harga
- dua mesin OCR sepakat di baris yang sama: 7,129
- jumlah komponen cocok: 2,222
- belum terverifikasi: 788
- dua mesin sepakat, tetapi ada angka lain di kanan harga (mungkin komponen): 571
- harga dibetulkan: sel tabel 400 dpi, Tesseract dan RapidOCR sepakat: 545
- bacaan ulang RapidOCR 300 dpi sepakat dengan harga tersimpan: 266
- harga dibetulkan: RapidOCR dan bacaan ulang Tesseract sepakat: 202
- harga dibetulkan: komponen berjumlah persis total: 147
- komponen dari baris yang totalnya sudah tercatat: 70
- sel tabel 400 dpi: Tesseract dan RapidOCR sepakat dengan harga tersimpan: 7

## Baca ulang dan perbaikan (pilot/src/baca_ulang_ocr.py)
Pita baris yang harganya belum terverifikasi atau mungkin komponen dibaca ulang. Ada dua versi bacaan ulang, keduanya
dipakai: versi 1 (Tesseract psm 7 400 dpi dan RapidOCR pada potongan tipis, dibekukan di baca_ulang.json.gz) dan versi 2
(Tesseract 300 dpi dan RapidOCR 300 dpi berubin pada potongan dengan ruang konteks, di baca_ulang_v2.json.gz). Harga awal
disimpan di harga_ocr_awal, nama awal di nama_ocr_awal, alasannya di catatan_baca_ulang.
- Harga dibetulkan: 894 baris.
  - 147 karena komponen berjumlah persis sama dengan total
    (hanya tabel tanpa kolom kelas, tepat satu kelompok jumlah, dan bacaan memuat sedikitnya sebanyak angka baris
    parser).
  - 202 karena RapidOCR dan Tesseract yang membaca ulang sama-sama
    membaca satu angka berformat harga yang sama, tidak ada bacaan ulang yang membaca harga tersimpan, dan bacaan ulang
    tidak sekadar kehilangan digit depan harga tersimpan (15.000 yang terbaca ulang 5.000 tidak diubah).
- Harga tersimpan yang terbaca lagi oleh RapidOCR saat dibaca ulang (bacaan_ulang_sepakat):
  266 baris. Tesseract yang membaca ulang dirinya sendiri tidak dihitung
  sebagai bukti, karena bisa mengulang salah baca yang sama ("laparoskopi" 60.000 terbaca 60.002 dua kali).
- Nama dibetulkan: 1,659 baris.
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
- konfirmasi_harga, baris siap_pakai: ya 6,430, tak_terbaca 609, konflik 61, - 22, beda 8.
  - ya: harga tersimpan terbaca lagi.
  - beda: baris berharga tunggal; bacaan ketiga membaca satu angka lain, padahal RapidOCR 200 dpi dulu membaca harga
    tersimpan (dua bacaan lawan satu).
  - konflik: seperti beda, tetapi RapidOCR tidak pernah membaca harga tersimpan; baris masuk perlu_dicek.
- konfirmasi_nama (mesin lain dari sumber nama tersimpan): ya 4,165, tak_terbaca 4,033, mirip 3,126, - 623.
  "ya" = kata-katanya sama persis, "mirip" = kemiripan >= 0,75. Nama yang tidak dikenal kosakata tarif tetap boleh siap
  pakai bila konfirmasi_nama "ya".

## Putaran kedua: garis tabel dan sel (pilot/src/garis_tabel.py, pilot/src/sel_tabel.py)
Garis tabel dideteksi di gambar scan (PDF asli). Dua kotak ada di baris yang sama bila tidak ada garis horizontal yang
memotong segmen di antara keduanya; garis yang miring diikuti kemiringannya.
- Kesejajaran nama-harga (sel_tabel): satu_sel 9,559, tanpa_garis 1,204, tanpa_kata_nama 684, tanpa_pita 486, beda_sel 14.
  "beda_sel" = kata nama dan kata harga di baris Tesseract yang sama ternyata dipisah garis tabel; baris masuk perlu_dicek.
- Baca sel harga (baca_sel): sel dipotong tepat di dalam garis tabel dari PDF asli 400 dpi, dibaca Tesseract dan RapidOCR.
  sepakat 6,898, - 3,145, tak_sepakat 1,290, dibetulkan 545, lain 69.
  - sepakat: dua mesin membaca harga tersimpan lagi (konfirmasi keempat).
  - dibetulkan: dua mesin sepakat pada angka lain; harga diganti angka sel (545 baris,
    30 di antaranya tadinya dianggap terverifikasi).
  - lain: dua mesin sepakat pada angka lain, tetapi harga tidak diganti (harga hasil penjumlahan komponen, atau bacaan sel
    hanya kehilangan digit depan); angkanya di harga_sel.
  - tak_sepakat: dua mesin tidak sepakat di sel; tidak dipakai.
- Nama dari isi sel (hanya nama yang tidak terbaca): 496 dibetulkan
  (didukung bacaan RapidOCR 300 dpi); 160 lainnya hanya disimpan di saran_nama_sel.
- Audit ke gambar (sampel acak, 12 per jenis): harga sel untuk baris belum terverifikasi 12/12 benar; sel yang dibaca lain
  dari harga tersimpan 12/12 bacaan sel yang benar (mis. "LENGKONG" tersimpan 850.000, di scan 250.000; "Kanula" tersimpan
  21.000 yang ternyata harga baris "Kantong Plastik", harga Kanula 27.000; "Operasi Priapismus" sempat dibetulkan ke 5.250,
  di scan 5.250.000); perbaikan harga dari sel 12/12 benar; nama dari sel 12/12 benar ("Corte" -> "Cortisol").
- Sampel akhir putaran kedua, 24 baris siap_pakai satu per dokumen (12 acak, 12 dari baris yang TIDAK terkonfirmasi sel):
  24/24 harga cocok dengan scan. Nama: sebagian masih tanpa konteks judul tabel ("MINGGU", "Pada Keracunan") atau berisi
  sisa angka; satu nama berisi judul tabel, bukan layanannya.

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
- Koreksi (31 Desember 2026): putaran pertama mencatat "PROSEDUR LUTUT DAN TUNGKAI BAWAH SELAIN KAKI (SEDANG)" mendapat
  angka baris (BERAT). Itu keliru: garis tabel halaman itu miring turun ke kanan, dan bila garisnya diikuti, angka
  20.143.400 memang di sel baris (SEDANG); urutan RINGAN < SEDANG < BERAT juga cocok. Pemeriksaan baris miring yang
  mengandaikan baris datar (dicoba di putaran pertama) memang salah tandai; putaran kedua memakai garis tabel.

## Per peraturan
| dokumen_id                              | nama_rs                                                    |   tahun | jenis_scan   |   baris |   siap_pakai |   persen_siap | dokumen_sudah_ada   |
|:----------------------------------------|:-----------------------------------------------------------|--------:|:-------------|--------:|-------------:|--------------:|:--------------------|
| PERBUP-LUWU-UTARA-67-2019               | RSUD Andi Djemma Masamba                                   |    2019 | scan         |       8 |            8 |           100 | False               |
| PERDA-TANJUNG-JABUNG-TIMUR-15-2002      | RSU Kabupaten Tanjung Jabung Timur                         |    2002 | teks_rusak   |      18 |           16 |            89 | False               |
| PERBUP-SEKADAU-74-2024                  | RSUD Sekadau                                               |    2024 | scan         |     593 |          518 |            87 | False               |
| PERBUP-NABIRE-24-2025                   | RSUD Kabupaten Nabire                                      |    2025 | scan         |     331 |          285 |            86 | False               |
| PERBUP-PINRANG-29-2020                  | RSU Lasinrang Kabupaten Pinrang                            |    2020 | scan         |     226 |          188 |            83 | False               |
| PERWALI-PALEMBANG-83-2022               | RSUD Gandus                                                |    2022 | campuran     |     388 |          323 |            83 | False               |
| PERDA-LUWU-UTARA-4-2003                 | RSUD Kabupaten Luwu Utara                                  |    2003 | scan         |     166 |          134 |            81 | False               |
| PERBUP-MAROS-70-2021                    | RSUD dr. LA Palaloi Kabupaten Maros                        |    2021 | scan         |     764 |          622 |            81 | False               |
| PERBUP-LAMANDAU-10-2022                 | RSUD Lamandau                                              |    2022 | scan         |     392 |          297 |            76 | False               |
| PERBUP-PANGKAJENE-DAN-KEPULAUAN-31-2017 | RSUD Kabupaten Pangkajenen DAN Kepulauan                   |    2017 | scan         |     588 |          449 |            76 | False               |
| PERWALI-PALOPO-03-2016                  | RSUD Sawerigading Kota Palopo                              |    2016 | campuran     |    1075 |          819 |            76 | False               |
| PERDA-MUARO-JAMBI-33-2009               | RSUD Kabupaten Muaro Jambi                                 |    2009 | teks_rusak   |      29 |           22 |            76 | False               |
| PERDA-DEPOK-3-2020                      | RSUD Kota Depok                                            |    2020 | scan         |     411 |          301 |            73 | False               |
| PERBUP-LUWU-UTARA-32-2021               | RSUD Andi Djemma Masamba                                   |    2021 | scan         |     186 |          134 |            72 | False               |
| PERWALI-SIBOLGA-3-2025                  | RSU Dr. Ferdinand Lumbantobing Sibolga                     |    2025 | teks_rusak   |     260 |          180 |            69 | False               |
| PERBUP-BENGKULU-UTARA-29-2024           | RSUD Arga Makmur                                           |    2024 | scan         |     195 |          130 |            67 | False               |
| PERBUP-PURWOREJO-4-2015                 | RSUD Saras Husada Purworejo                                |    2015 | scan         |     167 |          109 |            65 | False               |
| PERBUP-MOJOKERTO-77-2013                | RSUD Raden Achmad Basoeni                                  |    2013 | scan         |      72 |           41 |            57 | False               |
| PERBUP-KUTAI-KARTANEGARA-22-2018        | RSUD Dayaku Raja                                           |    2018 | teks_rusak   |     165 |           92 |            56 | False               |
| PERBUP-GRESIK-36-2020                   | RSUD Ibnu Sina Kabupaten Gresik                            |    2020 | scan         |    1298 |          711 |            55 | False               |
| PERBUP-LUWU-UTARA-16-2015               | RSUD Andi Djemma Masamba                                   |    2015 | scan         |       2 |            1 |            50 | False               |
| PERBUP-REJANG-LEBONG-3-2025             | RSUD Kabupaten Rejang Lebong                               |    2025 | scan         |     470 |          235 |            50 | False               |
| PERGUB-JAWA-BARAT-98-2016               | RSUD Al Ihsan Provinsi Jawa Barat                          |    2016 | scan         |    1479 |          699 |            47 | False               |
| PERBUP-PINRANG-40-2021                  | RSUD Madising Kabupaten Pinrang                            |    2021 | scan         |     184 |           86 |            47 | False               |
| PERBUP-GIANYAR-9-2020                   | RSU Payangan                                               |    2020 | teks_rusak   |     439 |          196 |            45 | False               |
| PERBUP-PURWOREJO-168-2021               | RSUD Dr. Tjitrowardojo Purworejo                           |    2021 | teks_rusak   |     171 |           75 |            44 | False               |
| PERDA-MAGELANG-14-2000                  | RSUD Kabupaten Magelang                                    |    2000 | teks_rusak   |     374 |          148 |            40 | False               |
| PERBUP-JOMBANG-40-2019                  | RSUD Kabupaten Jombang                                     |    2019 | scan         |     747 |          246 |            33 | False               |
| PERBUP-REJANG-LEBONG-1-2019             | RSUD Curup Kabupaten Rejang Lebong                         |    2019 | teks_rusak   |      19 |            6 |            32 | False               |
| PERBUP-SUMBA-TENGAH-15-2019             | RSUD Waibakul                                              |    2019 | teks_rusak   |      59 |           18 |            31 | False               |
| PERDA-KALIMANTAN-TENGAH-1-2001          | RSUD Dr.Doris Sylvanus Palangkaraya Kelas B Non Pendidikan |    2001 | teks_rusak   |      78 |           16 |            21 | False               |
| PERDA-SUMATERA-SELATAN-13-2008          | RS Ernaldi Bahar                                           |    2008 | teks_rusak   |     116 |           18 |            16 | False               |
| PERDA-BANYUMAS-2-2006                   | RSUD Ajibarang Kabupaten Banyumas                          |    2006 | teks_rusak   |     162 |            7 |             4 | False               |
| PERBUP-BOMBANA-9-2021                   | RSU Kabupaten Bombana                                      |    2021 | teks_rusak   |      63 |            0 |             0 | False               |
| PERBUP-TAPIN-9-2013                     | RSUD Datu Sanggul Rantau                                   |    2013 | teks_rusak   |     219 |            0 |             0 | True                |
| PERWALI-SALATIGA-3-2025                 | RSUD Kota Salatiga                                         |    2025 | teks_rusak   |      33 |            0 |             0 | False               |
