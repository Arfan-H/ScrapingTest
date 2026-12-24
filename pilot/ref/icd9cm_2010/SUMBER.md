# ICD-9-CM edisi 2010 (CMS v27)

File deskripsi resmi kode ICD-9-CM versi 27 (FY2010, berlaku 1 Oktober 2009 - 30 September 2010).
Diunduh 2026-12-24 dari:
https://www.cms.gov/Medicare/Coding/ICD9ProviderDiagnosticCodes/Downloads/v27_icd9.zip

| file | isi | SHA-256 |
|---|---|---|
| `v27_icd9.zip` | arsip asli CMS | `a9725a3ed544c97239cca3d3f32374a09ad57ccee76126704146b2b2ed923079` |
| `CMS27_DESC_SHORT_SG.txt` | 3.838 kode prosedur (Volume 3), deskripsi pendek | `5e601afea3926d529220178351d7d3bac2439549a9341d2ca3aa936c5ce03134` |
| `CMS27_DESC_SHORT_DX.txt` | kode diagnosis, deskripsi pendek (tidak dipakai) | `ccc8a58d8e532608eacc8913faf752dc4dc635aca64b240c4eefa1d0809bc49c` |

- Arsip v27 dari CMS hanya memuat deskripsi pendek. Deskripsi panjang di `tabel_icd9cm_2010_prosedur.csv` diambil dari
  v32 (`../icd9cm/`) untuk kode yang sama.
- SATUSEHAT menyebut memakai "ICD-9 CM versi 2010"; v27 adalah edisi yang berlaku sepanjang 2010. Versi v28 (FY2011,
  dirilis Oktober 2010) tidak ditemukan dengan nama file CMS yang dicoba, dan ftp.cdc.gov diblokir jaringan sesi ini.
- Perbandingan dan dampaknya: `LAPORAN.md`, `perbandingan_v27_v32.csv` (dibuat oleh `bandingkan_v27_v32.py`).
- Kode baru terbanyak di tautan: 38.97 (CV catheter placement with guidance, sejak FY2013); padanan edisi 2010:
  38.93 (Venous catheterization NEC).
