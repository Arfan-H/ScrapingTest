# ICD-9-CM edisi 2010 (CMS v27) vs v32

Sumber: CMS, `v27_icd9.zip` (https://www.cms.gov/Medicare/Coding/ICD9ProviderDiagnosticCodes/Downloads/v27_icd9.zip),
diunduh 2026-12-24. v27 berlaku 1 Oktober 2009 - 30 September 2010 (FY2010), yaitu edisi yang berlaku sepanjang 2010.
SATUSEHAT menyebut memakai "ICD-9 CM versi 2010". Arsip v27 hanya memuat **deskripsi pendek** (prosedur dan diagnosis);
deskripsi panjang di tabel diambil dari v32 untuk kode yang sama.

| | v27 (2010) | v32 (FY2015) |
|---|---|---|
| kode prosedur | 3,838 | 3,882 |

- Hanya di v32 (kode baru FY2011-FY2015): **46** kode; per 2 digit pertama: {'39': 11, '17': 6, '35': 6, '00': 3, '14': 3, '01': 2, '02': 2, '38': 2}.
- Hanya di v27 (dihapus/diganti setelah 2010): **2** kode; per 2 digit pertama: {'02': 1, '39': 1}.
- Kode sama dengan deskripsi pendek berubah: 42.

## Dampak ke tautan kode yang sudah ada
Tautan yang menunjuk kode yang **tidak ada di edisi 2010** perlu diganti kode induk/pengganti bila mengikuti edisi Indonesia.

| keluaran | tautan ICD-9-CM | menunjuk kode baru (bukan edisi 2010) | baris tarif total | baris terdampak | kode terdampak terbanyak |
|---|---|---|---|---|---|
| pemetaan v2 (usulan ICD-9-CM kuat+lemah) | 64,500 | 240 (0.4%) | 170,772 | 607 | 38.97 (206), 17.55 (6), 86.87 (5), 39.89 (4), 35.05 (4), 35.97 (3), 00.96 (3), 02.21 (3) |
| eksperimen nama baku (tautan konsep -> ICD-9-CM) | 51,546 | 184 (0.4%) |  |  | 38.97 (156), 86.87 (5), 39.89 (4), 35.05 (3), 17.55 (3), 35.97 (3), 00.96 (2), 12.67 (2) |

Catatan: semua tautan masih usulan (belum divalidasi PMIK). Daftar lengkap ada di `perbandingan_v27_v32.csv`.
