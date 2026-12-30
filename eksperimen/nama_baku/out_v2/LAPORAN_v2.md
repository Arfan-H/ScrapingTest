# Nama baku v1.2: lepas anggota yang ditolak penjaga + gabung konsep yang terpecah (HASIL AWAL)

Versi v1 (`out/`) tidak diubah; `gold_pasangan_v1.xlsx` tetap merujuk v1. Ketepatan penggabungan belum diukur:
`sampel_tinjau_gabung_ejaan.csv` (60 pasangan dari dokumen pengembangan) perlu dinilai manusia.

- Pasangan kandidat yang diperiksa: 13,959; digabung: 12,666; ditolak: {'muncul di halaman yang sama dengan harga berbeda': 1164, 'kata kontras': 66, 'kata satu sisi': 30, 'analit/spesimen satu sisi': 26, 'angka berbeda': 7}.
- Penggabungan per aturan (satu pasangan dihitung pada aturan pertama yang berlaku): {'ejaan sama': 3246, 'muncul bersama di dokumen yang sama (harga sama atau tabel lain)': 3155, 'pengisi/awalan/singkatan dibuang': 2536, 'tanpa spasi': 2384, 'ejaan mirip (vokal)': 1345}.
- Langkah 0: 134 anggota (349 baris, 116 konsep v1) dilepas karena ditolak
  penjaga terbaru terhadap pusatnya: {'kata kontras': 108, 'kata satu sisi': 26}. Daftar: `lepas_penjaga.csv`.
- Konsep: v1 161,016 -> setelah lepas 161,150 -> v1.2 148,484; konsep terbesar v1.2: 22 konsep v1.

## Ukuran (semua baris)
| acuan                                           |   baris_lingkup |   baris_tertaut |   id_unik |   cakupan_baris |   median_per_rs |   tabrakan_2nama |   tabrakan_3nama |   tabrakan_dgn_harga |   pct_beda_harga |
|:------------------------------------------------|----------------:|----------------:|----------:|----------------:|----------------:|-----------------:|-----------------:|---------------------:|-----------------:|
| nama baku v1                                    |          479733 |          479672 |    161016 |            49.9 |            52.7 |              0.2 |              0   |                  579 |             88.8 |
| v1 + lepas anggota yang ditolak penjaga terbaru |          479733 |          479672 |    161150 |            49.9 |            52.6 |              0.2 |              0   |                  579 |             88.8 |
| nama baku v1.2 (lepas + gabung)                 |          479733 |          479672 |    148484 |            54.1 |            58   |              1.6 |              0.1 |                 3924 |             74.8 |

## Contoh penggabungan per aturan (dokumen pengembangan)
**ejaan mirip (vokal)**

| nama_a         | nama_b         |
|:---------------|:---------------|
| trigliserida   | triglyceride   |
| trigliserida   | trigliceride   |
| trigliserida   | trigleserida   |
| trigliserida   | triglicerid    |
| trigliserida   | triglyserid    |
| nebulizer      | nebuleizer     |
| analisa sperma | analise.sperma |
| audiometri     | audimetri      |

**ejaan sama**

| nama_a          | nama_b           |
|:----------------|:-----------------|
| trigliserida    | triglyserida     |
| bilirubin total | biliirubin total |
| gamma gt        | gama gt          |
| analisa sperma  | analysa sperma   |
| retikulosit     | reticulosit      |
| retikulosit     | reticulocyt      |
| spirometer      | spyrometer       |
| hbs ag          | hbs-ag           |

**muncul bersama di dokumen yang sama (harga sama atau tabel lain)**

| nama_a   | nama_b                                           |
|:---------|:-------------------------------------------------|
| sgot ast | ast sgot ast                                     |
| sgot ast | laboratorium sgot ast                            |
| sgot ast | kimia klinik sgot ast                            |
| sgot ast | sgot ast serum glutamic oxaloacetic transaminase |
| sgot ast | pemeriksaan sgot ast                             |
| sgot ast | pelayanan sgot ast                               |
| sgot ast | faal hati sgot ast                               |
| sgpt alt | alt sgpt alt                                     |

**pengisi/awalan/singkatan dibuang**

| nama_a          | nama_b                    |
|:----------------|:--------------------------|
| albumin         | pelayanan albumin         |
| albumin         | albumin tindakan          |
| albumin         | fungsi hati albumin       |
| ureum           | ureum tindakan            |
| trigliserida    | kimia klinik trigliserida |
| trigliserida    | triglyserida pelayanan    |
| bilirubin total | pelayanan bilirubin total |
| widal           | widal tindakan            |

**tanpa spasi**

| nama_a            | nama_b           |
|:------------------|:-----------------|
| asam urat         | asamurat         |
| ureum             | ureu m           |
| trigliserida      | trigli serida    |
| bilirubin total   | bilirub in total |
| widal             | w i d a l        |
| golongan darah    | golongand arah   |
| globulin          | globul.in        |
| analisa gas darah | analisagasdarah  |

Catatan: menjalankan ulang uji banding encoder dengan label v1.2 tidak bisa dipakai sebagai bukti perbaikan, karena
labelnya sendiri yang berubah. Bukti yang sah datang dari penilaian manusia.
