# Knowledge graph v3 (semua peraturan + lapisan konsep nama baku)

Dibuat oleh `pilot/src/bangun_graf_v3.py`: graf v2 (`pilot/out/graf_v2/`, tidak diubah) ditambah lapisan **Konsep**
dari nama baku v1.3 (`eksperimen/nama_baku/out_v2/`). **Label: AWAL** -- konsep dan tautan kode belum divalidasi
(menunggu `gold_pasangan_v1.xlsx` dan gold set kode).

| | jumlah |
|---|---|
| node | 349,485 |
| relasi | 2,006,608 |
| komponen terhubung lemah | 1 (terbesar: 349,485 node) |

Node per label: {'Layanan': 199924, 'Konsep': 144011, 'Kode': 4372, 'Dokumen': 505, 'RS': 343, 'KabKota': 209, 'Paket': 48, 'Provinsi': 34, 'Bagian': 30, 'KategoriStd': 9}

Relasi per jenis: {'MENETAPKAN_TARIF': 479708, 'KANDIDAT_PADANAN': 403820, 'KATEGORI': 343935, 'MENARIFKAN': 239366, 'ANGGOTA_KONSEP': 200485, 'USULAN_KODE': 166035, 'DI_BAGIAN': 114661, 'TAUTAN_KODE': 54600, 'HARGA_PAKET': 2694, 'BERLAKU_UNTUK': 505, 'DI_WILAYAH': 331, 'BAGIAN_DARI': 209, 'TERDIRI_DARI': 115, 'ADALAH_PAKET': 65, 'DIUBAH_OLEH': 58, 'DICABUT_OLEH': 21}

## Lapisan konsep
- Konsep: 144,011; konsep yang ditarifkan di >= 2 RS: 24,972; di >= 10 RS: 2,153.
- Node Layanan yang terhubung ke konsep: 199,912 dari 199,924; baris tarif yang masuk konsep:
  479,672 dari 479,708 relasi MENETAPKAN_TARIF.
- `MENARIFKAN` (RS -> Konsep): 239,366 pasangan RS-konsep; harga min/median/maks hanya dari komponen total tanpa
  penanda varian (kelas dicampur -- untuk perbandingan per kelas pakai relasi MENETAPKAN_TARIF).
- `TAUTAN_KODE`: {'related': 30324, 'broader': 17582, 'exact': 6694}. Konsep yang dilepas penjaga (id berakhiran -L<n>) belum punya tautan kode; konsep yang dipisah karena
  batas ukurannya mewarisi tautan konsep asalnya (63 relasi, `diwarisi` = true).
- Batas ukuran: 3,321 konsep namanya memuat batas (props `batas`, misalnya "<10"). 205 konsep yang dulu mencampur
  batas dipisah menjadi 421 konsep, jadi "Angkat jahitan < 10" tidak lagi bersama "> 10".
- Node Layanan yang tandanya (≤ ≥ ˂ ˃) hilang di parser: 398 baris dari 221 node dipindah ke node dengan tandanya
  (195 node baru, 210 node lama yang kosong dibuang).

| kode_sistem   |   broader |   exact |   related |
|:--------------|----------:|--------:|----------:|
| ICD-9-CM      |     17582 |    5733 |     23710 |
| LOINC         |         0 |     961 |      6614 |

## Lapisan turunan yang diterapkan
- Baris dengan kelas/kolom dari judul kolom PDF atau dari nama layanan: 12,097.
- Baris yang dipindah ke konsep layanannya karena kelasnya ada di nama layanan: 1,062.

## Lapisan paket (hanya di graf)
Nama layanan yang menggabungkan >= 2 tes laboratorium tunggal, misalnya "SGOT, SGPT" atau "Fungsi Ginjal (Ureum,
Kreatinin, Asam Urat)". Dibuat oleh `pilot/src/paket.py`. Data tabular tidak diubah dan tidak diberi baris jumlahan.
- Node `Paket`: 48 susunan tes. Relasi `TERDIRI_DARI` (Paket -> Konsep tes): 115.
  `ADALAH_PAKET` (Konsep paket -> Paket): 65.
- `HARGA_PAKET` (RS -> Paket): 2,694 relasi.
  - Harga paket di PDF: 223 relasi dari 278 baris. 79 di antaranya
    ditandai "harga hampir sama dengan satu item" dan diberi tafsiran kedua `harga_bila_per_item` (harga x jumlah tes).
    Contoh nyata: PMK 94/2024 hlm. 83 menulis "SGOT, SGPT | per pemeriksaan | 40.000", yaitu harga per tes.
  - Jumlah item terpisah: 2,471 relasi, masing-masing dengan rincian per item (harga, halaman, tarif_id).
    179 kombinasi dokumen-kelas dilewati karena satu tes punya lebih dari satu harga.
- Aturan: nama >= 2 tes laboratorium tunggal dipisah koma/+/&/dan atau daftar dalam kurung; '/' bukan pemisah paket; harga gabungan RS lain = jumlah harga item terpisah per dokumen dan kelas.

| paket_id   | nama                                      |   RS harga paket di PDF |   RS dijumlahkan dari item terpisah |
|:-----------|:------------------------------------------|------------------------:|------------------------------------:|
| P0001      | Golongan Darah + Rhesus                   |                      31 |                                  20 |
| P0002      | Dengue IgG + Dengue IgM                   |                      14 |                                   6 |
| P0003      | SGOT + SGPT                               |                      12 |                                 172 |
| P0004      | Golongan Darah ABO + Rhesus               |                       7 |                                   4 |
| P0005      | Analisa Gas Darah + Elektrolit            |                       5 |                                  13 |
| P0006      | Gol darah + Rhesus                        |                       5 |                                   2 |
| P0007      | MCH + MCV + MCHC                          |                       5 |                                  17 |
| P0008      | Anti Dengue IgG + Anti Dengue IgM         |                       4 |                                   4 |
| P0009      | Ureum + Kreatinin + Asam Urat             |                       3 |                                 116 |
| P0010      | Gula Darah Puasa + Gula darah 2 jam PP    |                       3 |                                  17 |
| P0011      | Anti Toxoplasma IgG + Anti Toxoplasma IgM |                       3 |                                  45 |
| P0012      | AGD + Laktat                              |                       3 |                                   4 |
| P0013      | Dengue Blot IgG + Dengue Blot IgM         |                       3 |                                   8 |
| P0014      | Ureum + Kreatinin                         |                       2 |                                 146 |
| P0015      | HBsAg + Anti HBs                          |                       2 |                                  52 |

## 10 konsep dengan RS terbanyak
| konsep_id_v2   | nama_tampil     | kategori      |   n_rs |   n_kunci |
|:---------------|:----------------|:--------------|-------:|----------:|
| K000000        | SGOT            | Laboratorium  |    200 |        33 |
| K000002        | SGPT            | Laboratorium  |    194 |        37 |
| K000003        | EKG             | Tindakan Lain |    193 |        43 |
| K000011        | Protein Total   | Laboratorium  |    191 |        24 |
| K000025        | Kreatinin       | Laboratorium  |    187 |        31 |
| K000006        | Trigliserida    | Laboratorium  |    187 |        41 |
| K000007        | Bilirubin Total | Laboratorium  |    177 |        38 |
| K000001        | Albumin         | Laboratorium  |    176 |        19 |
| K000005        | Ureum           | Laboratorium  |    174 |        25 |
| K000004        | Asam Urat       | Laboratorium  |    167 |        20 |

## Contoh penelusuran
```python
import sys; sys.path.insert(0, "pilot/src")
from bangun_graf_v2 import muat_graf
G = muat_graf("pilot/out/graf_v3")
k = "konsep:K000003"                                   # EKG
rs = [(u, d) for u, _, d in G.in_edges(k, data=True) if d.get("relasi") == "MENARIFKAN"]   # semua RS + ringkasan harga
nama = [u for u, _, d in G.in_edges(k, data=True) if d.get("relasi") == "ANGGOTA_KONSEP"]   # nama layanan anggota
kode = [(v, d["tipe"], d["skor"]) for _, v, d in G.out_edges(k, data=True) if d.get("relasi") == "TAUTAN_KODE"]
```
(jenis relasi ada di atribut `relasi`; tipe tautan kode exact/broader/related di atribut `tipe`.)

Catatan: `USULAN_KODE` (per Layanan) dan `KANDIDAT_PADANAN` dari v2 tetap ada; untuk menghubungkan layanan antar-RS
pakai `ANGGOTA_KONSEP` (konsep nama baku) -- tetap keluaran otomatis sampai gold pasangan dinilai.
