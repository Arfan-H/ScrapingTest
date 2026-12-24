# Nama baku v1.1: lepas anggota yang ditolak penjaga terbaru + gabung varian ejaan (HASIL AWAL)

Versi v1 (`out/`) tidak diubah; `gold_pasangan_v1.xlsx` tetap merujuk v1. Ketepatan penggabungan belum diukur:
`sampel_tinjau_gabung_ejaan.csv` (60 pasangan dari dokumen pengembangan) perlu dinilai manusia.

- Pasangan konsep dengan kunci ejaan sama yang diperiksa: 13,445; digabung: 6,092;
  ditolak: {'muncul bersama di dokumen yang sama': 3772, 'kata kontras': 2306, 'kata satu sisi': 516, 'analit/spesimen satu sisi': 468, 'angka berbeda': 291}.
- Langkah 0: 108 anggota (297 baris, 91 konsep v1) dilepas karena ditolak
  penjaga terbaru terhadap pusatnya: {'kata kontras': 108}. Daftar: `lepas_penjaga.csv`.
- Konsep: v1 161,016 -> setelah lepas 161,124 -> v1.1 155,032; konsep terbesar v1.1: 14 konsep v1.

## Ukuran (semua baris)
| acuan                                           |   baris_lingkup |   baris_tertaut |   id_unik |   cakupan_baris |   median_per_rs |   tabrakan_2nama |   tabrakan_3nama |   tabrakan_dgn_harga |   pct_beda_harga |
|:------------------------------------------------|----------------:|----------------:|----------:|----------------:|----------------:|-----------------:|-----------------:|---------------------:|-----------------:|
| nama baku v1                                    |          479733 |          479672 |    161016 |            49.9 |            52.7 |              0.2 |                0 |                  579 |             88.8 |
| v1 + lepas anggota yang ditolak penjaga terbaru |          479733 |          479672 |    161124 |            49.9 |            52.6 |              0.2 |                0 |                  579 |             88.8 |
| nama baku v1.1 (lepas + gabung ejaan)           |          479733 |          479672 |    155032 |            52.2 |            56.5 |              0.2 |                0 |                  579 |             88.8 |

## Contoh penggabungan (dokumen pengembangan)
| nama_a             | nama_b                                  | jenis_kunci   |
|:-------------------|:----------------------------------------|:--------------|
| albumin            | albumin tindakan                        | kunci_ejaan   |
| elektrokardiografi | pemeriksaan elektrokardiografi tindakan | kunci_ejaan   |
| ureum              | ureum tindakan                          | kunci_ejaan   |
| bilirubin total    | biliirubin total                        | kunci_ejaan   |
| widal              | widal tindakan                          | kunci_ejaan   |
| protein total      | protein total tindakan                  | kunci_ejaan   |
| protein total      | protein total pemeriksaan               | kunci_ejaan   |
| globulin           | globulin tindakan                       | kunci_ejaan   |
| globulin           | globulin pemeriksaan                    | kunci_ejaan   |
| vdrl               | vdrl pemeriksaan                        | kunci_ejaan   |
| vdrl               | vdrl tindakan                           | kunci_ejaan   |
| gamma gt           | gamma gt pemeriksaan                    | kunci_ejaan   |
| analisa sperma     | analysa sperma                          | kunci_ejaan   |
| asto               | pemeriksaan asto                        | kunci_ejaan   |
| retikulosit        | reticulosit                             | kunci_ejaan   |
| retikulosit        | reticulocyt                             | kunci_ejaan   |
| retikulosit        | pemeriksaan retikulosit                 | kunci_ejaan   |
| ldh                | ldh pemeriksaan                         | kunci_ejaan   |
| spirometri         | pemeriksaan spirometry tindakan         | kunci_ejaan   |
| hbs ag             | hbs-ag                                  | kunci_ejaan   |
| hbs ag             | hbs. ag                                 | kunci_ejaan   |
| hbs ag             | pemeriksaan hbs ag pemeriksaan          | kunci_ejaan   |
| tpha               | pemeriksaan tpha                        | kunci_ejaan   |
| ultrasonografi     | pemeriksaan ultrasonografi pemeriksaan  | kunci_ejaan   |
| aptt               | pemeriksaan aptt                        | kunci_ejaan   |

Catatan: menjalankan ulang uji banding encoder dengan label v1.1 tidak bisa dipakai sebagai bukti perbaikan, karena
labelnya sendiri yang berubah. Bukti yang sah datang dari penilaian manusia.
