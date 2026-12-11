# Baseline pemetaan kode (v1)

Disimpan sebelum kamus alias dan metode pemetaan diubah, supaya perbandingan sebelum/sesudah bisa dilakukan.

| file | isi | SHA-256 |
|---|---|---|
| `pemetaan_kode_v1_cd71555.csv.gz` | metode v1 tanpa perubahan, dijalankan pada dataset final | `c7c20e517c23d7b46986266473eb8c2b3726c3f9f33aee6d1402aade193c78b3` |
| `../../dataset/pemetaan_kode.csv.gz` | file historis, dibuat 2026-11-20 dari dataset putaran 8 (nama sebagian berbeda) | `92c2cf2b26a02d5984fc4b4e51e9d06fe803725431671f87f3b8da33620c5d21` |

- Metode v1: `pilot/src/petakan_kode_bpk.py` + kamus `pilot/src/medterm_id_en.py` (v2), commit
  `33984dc`.
  Satu usulan per `nama_norm`, tanpa konteks judul tabel; skor = 0,7 x kosinus e5-small + 0,3 x kosinus TF-IDF.
- Dataset: `pilot/out/dataset/tarif.csv.gz` @ `cd71555`, SHA-256 `febb4601665beee661aefe0070b5b7b4ea861a7a72e86aa4a71aafb543e6ddfa`.
- Kesalahan yang sudah diketahui pada baseline (dibiarkan, sebagai titik awal): kata tunggal "sectio"/"seksio" dan
  singkatan "sc" dipetakan ke seksio sesarea, sehingga "vena sectio" dan "sectio alta" mendapat 74.0.
- Status semua usulan: belum divalidasi PMIK. Evaluasi baseline vs versi baru menunggu gold set kode.
