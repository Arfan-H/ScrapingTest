# Knowledge graph v2 (semua peraturan)

Dibuat oleh `pilot/src/bangun_graf_v2.py` dari `pilot/out/dataset_v2/tarif_v2.csv.gz` dan pemetaan v2.
Graf pilot (9 dokumen) tetap ada di `pilot/out/graf_pilot.graphml`.

| | jumlah |
|---|---|
| node | 205,441 |
| relasi | 1,366,046 |
| komponen terhubung lemah | 1 (terbesar: 205,441 node) |

Node per label: {'Layanan': 199939, 'Kode': 4372, 'Dokumen': 505, 'RS': 343, 'KabKota': 209, 'Provinsi': 34, 'Bagian': 30, 'KategoriStd': 9}

Relasi per jenis: {'MENETAPKAN_TARIF': 479708, 'KANDIDAT_PADANAN': 404558, 'KATEGORI': 199939, 'USULAN_KODE': 166052, 'DI_BAGIAN': 114665, 'BERLAKU_UNTUK': 505, 'DI_WILAYAH': 331, 'BAGIAN_DARI': 209, 'DIUBAH_OLEH': 58, 'DICABUT_OLEH': 21}

Catatan:
- Relasi `USULAN_KODE` dan `KANDIDAT_PADANAN` adalah keluaran otomatis yang **belum divalidasi**; jangan dipakai
  sebagai fakta. Relasi lain berasal dari dataset (dengan jejak halaman PDF di `MENETAPKAN_TARIF`).
- `Layanan` = layanan_kunci (nama, atau nama | bagian untuk nama pendek); hasil heuristik, lihat
  `pilot/out/dataset_v2/KAMUS_DATA_v2.md`.
- 25 baris tarif yang nama layanannya < 3 huruf (sisa OCR) tidak masuk graf; selebihnya 479.708 relasi `MENETAPKAN_TARIF`.
- Memuat graf: `from bangun_graf_v2 import muat_graf; G = muat_graf("pilot/out/graf_v2")` (NetworkX MultiDiGraph).
