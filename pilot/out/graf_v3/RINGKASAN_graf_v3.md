# Knowledge graph v3 (semua peraturan + lapisan konsep nama baku)

Dibuat oleh `pilot/src/bangun_graf_v3.py`: graf v2 (`pilot/out/graf_v2/`, tidak diubah) ditambah lapisan **Konsep**
dari nama baku v1.2 (`eksperimen/nama_baku/out_v2/`). **Label: AWAL** -- konsep dan tautan kode belum divalidasi
(menunggu `gold_pasangan_v1.xlsx` dan gold set kode).

| | jumlah |
|---|---|
| node | 349,330 |
| relasi | 2,007,084 |
| komponen terhubung lemah | 1 (terbesar: 349,330 node) |

Node per label: {'Layanan': 199939, 'Konsep': 143841, 'Kode': 4372, 'Dokumen': 505, 'RS': 343, 'KabKota': 209, 'Paket': 48, 'Provinsi': 34, 'Bagian': 30, 'KategoriStd': 9}

Relasi per jenis: {'MENETAPKAN_TARIF': 479708, 'KANDIDAT_PADANAN': 404558, 'KATEGORI': 343780, 'MENARIFKAN': 239295, 'ANGGOTA_KONSEP': 200500, 'USULAN_KODE': 166052, 'DI_BAGIAN': 114665, 'TAUTAN_KODE': 54528, 'HARGA_PAKET': 2694, 'BERLAKU_UNTUK': 505, 'DI_WILAYAH': 331, 'BAGIAN_DARI': 209, 'TERDIRI_DARI': 115, 'ADALAH_PAKET': 65, 'DIUBAH_OLEH': 58, 'DICABUT_OLEH': 21}

## Lapisan konsep
- Konsep: 143,841; konsep yang ditarifkan di >= 2 RS: 25,011; di >= 10 RS: 2,154.
- Node Layanan yang terhubung ke konsep: 199,927 dari 199,939; baris tarif yang masuk konsep:
  479,672 dari 479,708 relasi MENETAPKAN_TARIF.
- `MENARIFKAN` (RS -> Konsep): 239,295 pasangan RS-konsep; harga min/median/maks hanya dari komponen total tanpa
  penanda varian (kelas dicampur -- untuk perbandingan per kelas pakai relasi MENETAPKAN_TARIF).
- `TAUTAN_KODE`: {'related': 30276, 'broader': 17559, 'exact': 6693}. Konsep yang dilepas penjaga (id berakhiran -L<n>) belum punya tautan kode.

| kode_sistem   |   broader |   exact |   related |
|:--------------|----------:|--------:|----------:|
| ICD-9-CM      |     17559 |    5732 |     23665 |
| LOINC         |         0 |     961 |      6611 |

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
