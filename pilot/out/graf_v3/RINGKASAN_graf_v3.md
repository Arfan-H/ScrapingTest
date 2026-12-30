# Knowledge graph v3 (semua peraturan + lapisan konsep nama baku)

Dibuat oleh `pilot/src/bangun_graf_v3.py`: graf v2 (`pilot/out/graf_v2/`, tidak diubah) ditambah lapisan **Konsep**
dari nama baku v1.2 (`eksperimen/nama_baku/out_v2/`). **Label: AWAL** -- konsep dan tautan kode belum divalidasi
(menunggu `gold_pasangan_v1.xlsx` dan gold set kode).

| | jumlah |
|---|---|
| node | 349,282 |
| relasi | 2,004,272 |
| komponen terhubung lemah | 1 (terbesar: 349,282 node) |

Node per label: {'Layanan': 199939, 'Konsep': 143841, 'Kode': 4372, 'Dokumen': 505, 'RS': 343, 'KabKota': 209, 'Provinsi': 34, 'Bagian': 30, 'KategoriStd': 9}

Relasi per jenis: {'MENETAPKAN_TARIF': 479708, 'KANDIDAT_PADANAN': 404558, 'KATEGORI': 343780, 'MENARIFKAN': 239539, 'ANGGOTA_KONSEP': 200318, 'USULAN_KODE': 166052, 'DI_BAGIAN': 114665, 'TAUTAN_KODE': 54528, 'BERLAKU_UNTUK': 505, 'DI_WILAYAH': 331, 'BAGIAN_DARI': 209, 'DIUBAH_OLEH': 58, 'DICABUT_OLEH': 21}

## Lapisan konsep
- Konsep: 143,841; konsep yang ditarifkan di >= 2 RS: 25,073; di >= 10 RS: 2,150.
- Node Layanan yang terhubung ke konsep: 199,927 dari 199,939; baris tarif yang masuk konsep:
  479,672 dari 479,708 relasi MENETAPKAN_TARIF.
- `MENARIFKAN` (RS -> Konsep): 239,539 pasangan RS-konsep; harga min/median/maks hanya dari komponen total tanpa
  penanda varian (kelas dicampur -- untuk perbandingan per kelas pakai relasi MENETAPKAN_TARIF).
- `TAUTAN_KODE`: {'related': 30276, 'broader': 17559, 'exact': 6693}. Konsep yang dilepas penjaga (id berakhiran -L<n>) belum punya tautan kode.

| kode_sistem   |   broader |   exact |   related |
|:--------------|----------:|--------:|----------:|
| ICD-9-CM      |     17559 |    5732 |     23665 |
| LOINC         |         0 |     961 |      6611 |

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
