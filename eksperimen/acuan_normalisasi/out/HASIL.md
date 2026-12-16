# Hasil eksperimen acuan normalisasi

Terpisah dari pipeline utama; tidak ada file di `pilot/` yang diubah. Semua tautan kode masih USULAN.

## Sinonim
- Pasangan kandidat (bukan 'kemungkinan_berbeda'), tingkat entri: 370,110.
- Bila semua digabung berantai, komponen terbesar berisi **92,856 entri** (alasan memakai saling-terbaik).
- Pasangan saling-terbaik: 35,859; keputusan: {'diterima': 24638, 'angka berbeda': 5200, 'kata kontras': 3207, 'kata satu sisi': 2379, 'muncul bersama di dokumen yang sama': 435}.
- Entri: E0 196,554 -> E1 172,856.

## Pengukuran (semua baris tarif_v2, 479,733)
| acuan | baris lingkup | tertaut | id unik | cakupan baris (id di >= 2 RS) | median per RS | tabrakan >= 2 nama | >= 3 nama | tabrakan berharga | % beda harga |
|---|---|---|---|---|---|---|---|---|---|
| E0 data sendiri: nama + kategori | 479,733 | 479,708 | 196,554 | 36.4% | 36.8% | 0.0% | 0.0% | 0 | nan% |
| E1 data sendiri + sinonim saling-terbaik | 479,733 | 479,708 | 172,856 | 49.6% | 53.1% | 0.0% | 0.0% | 0 | nan% |
| LOINC usulan_kuat (lingkup baris lab) | 62,664 | 7,864 | 165 | 12.5% | 12.0% | 6.8% | 1.1% | 304 | 78.9% |
| LOINC kuat+lemah (lingkup baris lab) | 62,664 | 36,873 | 613 | 58.5% | 60.9% | 20.2% | 5.4% | 3,631 | 78.9% |
| ICD-9-CM usulan_kuat | 479,733 | 44,848 | 1,345 | 9.1% | 7.4% | 27.8% | 12.8% | 4,015 | 85.7% |
| ICD-9-CM relasi exact saja | 479,733 | 26,364 | 985 | 5.3% | 3.9% | 23.1% | 8.9% | 2,264 | 84.1% |
| ICD-9-CM kuat+lemah | 479,733 | 170,772 | 2,396 | 35.3% | 28.7% | 35.4% | 17.6% | 16,356 | 87.8% |

Relasi tautan ICD-9-CM/LOINC: {('ICD-9-CM', 'broader'): 23602, ('ICD-9-CM', 'exact'): 8537, ('ICD-9-CM', 'related'): 32361, ('LOINC', 'exact'): 1785, ('LOINC', 'related'): 9868}

## Catatan
- E0 tidak bisa bertabrakan menurut definisi (satu id = satu nama); tabrakan E1 hanya muncul dari pasangan sinonim.
- KPTL tidak diuji: host jdih.kemkes.go.id diblokir jaringan sesi ini.
- Ketepatan sinonim dan kode belum diukur: `sampel_tinjau_sinonim.csv` (60 pasangan dari dokumen pengembangan) dan
  lembar validasi kode menunggu penilai manusia.
