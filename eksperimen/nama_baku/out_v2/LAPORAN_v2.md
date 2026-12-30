# Nama baku v1.2: lepas anggota yang ditolak penjaga + gabung konsep yang terpecah (HASIL AWAL)

Versi v1 (`out/`) tidak diubah; `gold_pasangan_v1.xlsx` tetap merujuk v1. Ketepatan penggabungan belum diukur:
`sampel_tinjau_gabung_ejaan.csv` (60 pasangan dari dokumen pengembangan) perlu dinilai manusia.

- Pasangan kandidat yang diperiksa: 19,117; digabung: 17,309; ditolak: {'muncul di halaman yang sama dengan harga berbeda': 1673, 'kata kontras': 73, 'kata satu sisi': 34, 'analit/spesimen satu sisi': 28}.
- Penggabungan per aturan (satu pasangan dihitung pada aturan pertama yang berlaku): {'pengisi/awalan/singkatan dibuang': 5628, 'muncul bersama di dokumen yang sama (harga sama atau tabel lain)': 5051, 'ejaan sama': 3188, 'tanpa spasi': 2107, 'ejaan mirip (vokal)': 1335}.
- Langkah 0: 134 anggota (349 baris, 116 konsep v1) dilepas karena ditolak
  penjaga terbaru terhadap pusatnya: {'kata kontras': 108, 'kata satu sisi': 26}. Daftar: `lepas_penjaga.csv`.
- Konsep: v1 161,016 -> setelah lepas 161,150 -> v1.2 143,841; konsep terbesar v1.2: 28 konsep v1.

## Ukuran (semua baris)
| acuan                                           |   baris_lingkup |   baris_tertaut |   id_unik |   cakupan_baris |   median_per_rs |   tabrakan_2nama |   tabrakan_3nama |   tabrakan_dgn_harga |   pct_beda_harga |
|:------------------------------------------------|----------------:|----------------:|----------:|----------------:|----------------:|-----------------:|-----------------:|---------------------:|-----------------:|
| nama baku v1                                    |          479733 |          479672 |    161016 |            49.9 |            52.7 |              0.2 |              0   |                  579 |             88.8 |
| v1 + lepas anggota yang ditolak penjaga terbaru |          479733 |          479672 |    161150 |            49.9 |            52.6 |              0.2 |              0   |                  579 |             88.8 |
| nama baku v1.2 (lepas + gabung)                 |          479733 |          479672 |    143841 |            55.5 |            58.9 |              1.8 |              0.2 |                 4607 |             77.3 |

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
| sgot ast | lb.lak.007 sgot ast                              |

**pengisi/awalan/singkatan dibuang**

| nama_a   | nama_b             |
|:---------|:-------------------|
| sgot ast | lab.71 sgot ast    |
| sgot ast | sgot ast lab-20    |
| sgot ast | sgot ast lab-42    |
| sgpt alt | 4- sgpt alt 26-500 |
| sgpt alt | lab.72 sgpt alt    |
| sgpt alt | sgpt alt lab-21    |
| sgpt alt | sgpt alt lab-43    |
| albumin  | pelayanan albumin  |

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
