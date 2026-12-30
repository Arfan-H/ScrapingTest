# Knowledge graph v3 (semua peraturan + lapisan konsep nama baku)

Dibuat oleh `pilot/src/bangun_graf_v3.py`: graf v2 (`pilot/out/graf_v2/`, tidak diubah) ditambah lapisan **Konsep**
dari nama baku v1.1 (`eksperimen/nama_baku/out_v2/`). **Label: AWAL** -- konsep dan tautan kode belum divalidasi
(menunggu `gold_pasangan_v1.xlsx` dan gold set kode).

| | jumlah |
|---|---|
| node | 360,473 |
| relasi | 2,025,549 |
| komponen terhubung lemah | 1 (terbesar: 360,473 node) |

Node per label: {'Layanan': 199939, 'Konsep': 155032, 'Kode': 4372, 'Dokumen': 505, 'RS': 343, 'KabKota': 209, 'Provinsi': 34, 'Bagian': 30, 'KategoriStd': 9}

Relasi per jenis: {'MENETAPKAN_TARIF': 479708, 'KANDIDAT_PADANAN': 404558, 'KATEGORI': 354971, 'MENARIFKAN': 245796, 'ANGGOTA_KONSEP': 200318, 'USULAN_KODE': 166052, 'DI_BAGIAN': 114665, 'TAUTAN_KODE': 58357, 'BERLAKU_UNTUK': 505, 'DI_WILAYAH': 331, 'BAGIAN_DARI': 209, 'DIUBAH_OLEH': 58, 'DICABUT_OLEH': 21}

## Lapisan konsep
- Konsep: 155,032; konsep yang ditarifkan di >= 2 RS: 25,122; di >= 10 RS: 2,066.
- Node Layanan yang terhubung ke konsep: 199,927 dari 199,939; baris tarif yang masuk konsep:
  479,672 dari 479,708 relasi MENETAPKAN_TARIF.
- `MENARIFKAN` (RS -> Konsep): 245,796 pasangan RS-konsep; harga min/median/maks hanya dari komponen total tanpa
  penanda varian (kelas dicampur -- untuk perbandingan per kelas pakai relasi MENETAPKAN_TARIF).
- `TAUTAN_KODE`: {'related': 32545, 'broader': 18505, 'exact': 7307}. Konsep yang dilepas penjaga (id berakhiran -L<n>) belum punya tautan kode.

| kode_sistem   |   broader |   exact |   related |
|:--------------|----------:|--------:|----------:|
| ICD-9-CM      |     18505 |    6198 |     25343 |
| LOINC         |         0 |    1109 |      7202 |

## 10 konsep dengan RS terbanyak
| konsep_id_v2   | nama_tampil     | kategori      |   n_rs |   n_kunci |
|:---------------|:----------------|:--------------|-------:|----------:|
| K000000        | SGOT            | Laboratorium  |    177 |         5 |
| K000002        | SGPT            | Laboratorium  |    170 |         7 |
| K000001        | Albumin         | Laboratorium  |    168 |         6 |
| K000003        | EKG             | Tindakan Lain |    162 |         6 |
| K000004        | Asam Urat       | Laboratorium  |    160 |         5 |
| K000005        | Ureum           | Laboratorium  |    156 |         6 |
| K000007        | Bilirubin Total | Laboratorium  |    145 |        11 |
| K000006        | Trigliserida    | Laboratorium  |    143 |         7 |
| K000008        | Widal           | Laboratorium  |    139 |         7 |
| K000009        | Nebulizer       | Tindakan Lain |    131 |         4 |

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
