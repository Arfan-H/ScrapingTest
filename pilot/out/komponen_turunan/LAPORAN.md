# Rincian komponen tarif dari teks baris PDF (lapisan turunan)

Dataset v2 dan parser tidak diubah. Berkas ini melengkapi baris yang hanya menyimpan harga total, padahal tabelnya
memuat kolom komponen (mis. jasa sarana + jasa pelayanan = jumlah).

- Baris komponen = total dengan >= 2 kolom harga: 315,860.
- Rincian diterima (angka komponen berjumlah PERSIS = harga total tersimpan): **180,297 baris** di 329 dokumen.
- Nama komponen terbaca dari judul kolom PDF: 26,537 baris (14.7%); sisanya berlabel "komponen 1..k".

Susunan komponen terbanyak (judul kolom terbaca):

| susunan                                                  |   baris |
|:---------------------------------------------------------|--------:|
| jasa sarana + jasa pelayanan                             |   21437 |
| jasa sarana + jasa layanan                               |    2104 |
| bahan dan alat (BHP) + jasa sarana + jasa pelayanan      |    1662 |
| jasa sarana + jasa peiayanan                             |     228 |
| jasa sarana + jasa pelavanan                             |     217 |
| jasa pelayanan + jasa sarana                             |     207 |
| bahan dan alat (BHP) + jasa rumah sakit + jasa pelaksana |     145 |
| bahan dan alat (BHP) + jasa sarana                       |     106 |
| jasa sarana + jasa pela                                  |      89 |
| jasa rumah sakit + jasa medis                            |      66 |

Batasan: judul kolom dibaca dari teks PDF dengan pdftotext; halaman hasil OCR ulang bisa tidak punya teks judul
sehingga berlabel "komponen 1..k". Pembulatan ("33.138 363.786 396.924 400.000") tidak dirinci karena jumlahnya tidak
sama persis dengan harga tersimpan.
