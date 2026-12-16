# Hasil eksperimen nama baku (model bintang, dua lapis)

Bobot dan ambang SEMENTARA (ambang 0.9; e5 0.6, TF-IDF 0.4; penalti kategori 0.05, harga 0.03;
bonus LOINC 0.03). Ketepatan belum diukur: menunggu gold set pasangan (`gold_pasangan_v1.xlsx`).

## 1. Normalisasi berkonteks
{'baris_berubah': 748, 'rs_berubah': 162, 'kategori_berubah': 215, 'alasan': {'dc shock dibiarkan (defibrilasi)': 355, 'sc->subkutan (konteks injeksi)': 173, 'sc dibiarkan (tanpa konteks)': 126, 'dc dibiarkan (tanpa konteks)': 94}}

## 2-5. Konsep
- Kunci unik: 180,056; konsep: 161,016; kunci yang ditempel ke pusat lain: 19,040.
- Ukuran konsep (jumlah kunci): median 1, maks 13; konsep >= 2 kunci: 13,070.
- Penempelan ditolak penjaga (kandidat di sekitar ambang): {'angka berbeda': 38386, 'kata kontras': 30045, 'muncul bersama di dokumen yang sama': 25638, 'kata satu sisi': 13013, 'analit/spesimen satu sisi': 4501}.
- Nama generik digabung bagian: daftar untuk ditinjau di `daftar_generik_untuk_ditinjau.csv`.

Konsep terbesar:
| nama_baku                           | nama_tampil             |   n_kunci |   n_rs |   n_baris |
|:------------------------------------|:------------------------|----------:|-------:|----------:|
| pembersihan karang gigi             | Pembersihan Karang Gigi |        13 |     20 |        26 |
| ultrasonografi                      | USG                     |        13 |     85 |       203 |
| gula darah sewaktu                  | Gula darah sewaktu      |        13 |     52 |       137 |
| glukosa toleransi test              | Glukosa Toleransi Test  |        13 |     25 |        40 |
| konsultasi gizi                     | Konsultasi Gizi         |        13 |     91 |       240 |
| pasang alat kontrasepsi dalam rahim | Pasang IUD              |        12 |     51 |        94 |
| urine lengkap                       | Urine Lengkap           |        12 |     81 |       196 |
| ultrasonografi mammae               | USG Mammae              |        12 |     60 |       117 |
| ultrasonografi thyroid              | USG Thyroid             |        12 |     61 |       124 |
| laju endap darah                    | Laju Endap Darah        |        11 |     42 |        68 |

## Pengukuran (semua baris, 479,733)
| acuan                                      |   baris_lingkup |   baris_tertaut |   id_unik |   cakupan_baris |   median_per_rs |   tabrakan_2nama |   tabrakan_3nama |   tabrakan_dgn_harga |   pct_beda_harga |
|:-------------------------------------------|----------------:|----------------:|----------:|----------------:|----------------:|-----------------:|-----------------:|---------------------:|-----------------:|
| nama_norm_v2 saja                          |          479733 |          479672 |    180343 |            41.6 |            42.2 |              0   |                0 |                    0 |            nan   |
| kunci (lepas varian + generik)             |          479733 |          479672 |    180056 |            41.7 |            43.3 |              0.2 |                0 |                  579 |             88.8 |
| KONSEP model bintang                       |          479733 |          479672 |    161016 |            49.9 |            52.7 |              0.2 |                0 |                  579 |             88.8 |
| konsep + kelas + komponen + penanda varian |          479733 |          479672 |    258810 |            37.6 |            43.6 |              0.1 |                0 |                  460 |             85.2 |

Catatan: tabrakan konsep = satu konsep tertaut ke >= 2 nama berbeda di satu dokumen. Model bintang menolak anggota
yang muncul bersama di dokumen yang sama, jadi tabrakan berasal dari kunci generik/lepas-varian yang sama.
