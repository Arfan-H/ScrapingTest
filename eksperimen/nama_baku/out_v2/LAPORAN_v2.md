# Nama baku v1.4: lepas anggota yang ditolak penjaga, lepas kode item, pisahkan batas ukuran, gabung konsep yang terpecah (HASIL AWAL)

Versi v1 (`out/`) tidak diubah; `gold_pasangan_v1.xlsx` tetap merujuk v1. Ketepatan penggabungan belum diukur:
`sampel_tinjau_gabung_ejaan.csv` (60 pasangan dari dokumen pengembangan) perlu dinilai manusia.

- Pasangan kandidat yang diperiksa: 15,211; digabung: 13,914; ditolak: {'muncul di halaman yang sama dengan harga berbeda': 1165, 'kata kontras': 71, 'kata satu sisi': 34, 'analit/spesimen satu sisi': 27}.
- Penggabungan per aturan (satu pasangan dihitung pada aturan pertama yang berlaku): {'muncul bersama di dokumen yang sama (harga sama atau tabel lain)': 3739, 'ejaan sama': 3401, 'pengisi/awalan/singkatan dibuang': 3029, 'tanpa spasi': 2334, 'ejaan mirip (vokal)': 1411}.
- Langkah 0: 134 anggota (349 baris, 116 konsep v1) dilepas karena ditolak
  penjaga terbaru terhadap pusatnya: {'kata kontras': 108, 'kata satu sisi': 26}. Daftar: `lepas_penjaga.csv`.
- Konsep: v1 161,016 -> tanpa pemisahan batas 143,151 -> v1.4 143,321; konsep terbesar: 23 konsep v1.

## Kode item (baru di v1.4)
- 16,906 baris namanya membawa kode item atau penomoran; kuncinya kini tanpa kode ("ppmpk90 kreatinin" -> "kreatinin").
- 216 baris isinya kode saja dan tidak masuk graf (`kode_item_dibuang.csv`).

## Batas ukuran (v1.3)
"Angkat jahitan < 10" dan "Angkat jahitan > 10" adalah dua layanan. Sampai v1.2 tandanya dibuang saat nama dibandingkan.
- 398 baris yang tandanya sudah hilang di kuncinya (≤ ≥ ˂ ˃, atau « » hasil OCR) diberi kunci baru dengan < atau >.
- 201 konsep (1,973 baris) dipecah karena batasnya. 92 di antaranya berisi batas yang berlawanan; sisanya mencampur
  nama bertanda dengan nama tanpa tanda ("Amputasi > 1 jari" dan "Amputasi 1 jari") atau "> 10 cm" dengan "> 10 jahitan".
- Konsep lain tidak pecah. 23 konsep (45 baris) berganti id karena kini bersatu dengan pecahan yang batasnya sama.
- Daftar lengkap: `pisah_batas.csv`. Contoh (dokumen pengembangan):

- Angkat jahitan > 10 jahitan (17 RS) | Angkat Jahitan >10 Cm (2 RS) | Angkat Jahitan < 10 Jahitan (2 RS)
- Angkat Jahitan < 5 (14 RS) | Angkat Jahitan <5 cm (2 RS) | Angkat jahitan > 5 (1 RS)
- Eksisi Keloid < 5 cm (11 RS) | Eksisi Keloid > 5 cm (1 RS)
- Perawatan Luka Bakar > 50 % (10 RS) | Perawatan Luka Bakar < 50 % (1 RS)
- Insisi Abses < 5 Cm (7 RS) | Incisi Abses > 5 cm (2 RS)
- Eksisi FAM < 5 cm (5 RS) | Eksisi FAM > 5 cm (4 RS)
- Jahit luka >10 (5 RS) | Jahit luka < 10 (1 RS)
- AFF HECTING ˂ 5 (4 RS) | AFF HECTING ≥ 5 (1 RS)
- Jahit Luka > 10 Jahitan (4 RS) | Jahit luka < 10 (2 RS)
- Ekstirpasi Tumor Jinak Kulit > 3 cm (lipoma atheroma dll) (4 RS) | Ekstirpasi tumor Jinak kulit < 3 cm (lipoma, atheroma, dli) (1 RS)
- Perawatan luka bakar >20%/hari (3 RS) | Perawatan luka bakar <20%/hari (1 RS)
- Ekstirpasi Tumor Jinak Lain > 5 Cm (3 RS) | Eks-tirpasi tumor jinak lain 5 cm (1 RS)
- Angkat Jahitan >10 Cm (3 RS) | Angkat Jahitan <10 cm (1 RS)
- Hecting >5 (3 RS) | Tindakan Hecting <=5 OK (1 RS)
- Ektirpasi Kista Ateroma/Lipoma/Ganglion>2 cm (3 RS) | Ektirpasi kista ateroma/lipoma/ganglion < 2 cm (1 RS)

## Ukuran (semua baris)
| acuan                                      |   baris_lingkup |   baris_tertaut |   id_unik |   cakupan_baris |   median_per_rs |   tabrakan_2nama |   tabrakan_3nama |   tabrakan_dgn_harga |   pct_beda_harga |
|:-------------------------------------------|----------------:|----------------:|----------:|----------------:|----------------:|-----------------:|-----------------:|---------------------:|-----------------:|
| nama baku v1                               |          479733 |          479672 |    161016 |            49.9 |            52.7 |              0.2 |              0   |                  585 |             89.1 |
| tanpa pemisahan batas ukuran               |          479733 |          479446 |    143151 |            55.8 |            59   |              1.7 |              0.1 |                 4334 |             76.9 |
| nama baku v1.4 (+ batas ukuran, kode item) |          479733 |          479446 |    143321 |            55.7 |            59   |              1.7 |              0.1 |                 4293 |             76.9 |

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
| retikulosit    | retikuloset    |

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
