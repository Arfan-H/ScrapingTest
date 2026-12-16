# Eksperimen: acuan normalisasi dari data sendiri + tautan kode standar

**Terpisah dari proyek utama.** Folder ini hanya MEMBACA keluaran `pilot/` (dataset v2, pemetaan v2, kandidat
padanan) dan menulis ke `eksperimen/acuan_normalisasi/out/`. Pipeline, keluaran utama, gold set ekstraksi v3, dan
pra-registrasinya tidak diubah.

## Gagasan
- **Identitas layanan** = nama layanan + kategori standar (kelas, komponen, varian tetap atribut baris).
- **Sinonim** hanya dari pasangan **saling-terbaik** di `kandidat_padanan_layanan.csv.gz`, tanpa rantai
  (bila semua pasangan dirangkai, satu komponen menelan 92.856 entri). Ada penjaga: tidak muncul bersama di satu
  dokumen, tidak berbeda angka, tidak berbeda di kelompok kata kontras (HDL/LDL, forceps/vakum, kanan/kiri, ...),
  dan tidak ada kata tindakan/penyulit yang hanya di satu sisi (aff, pasang, kesulitan, skingrafting, ...).
- **Kode standar sebagai tautan bertipe, bukan kunci identitas**: LOINC (lab) dan ICD-9-CM sebagai node konsep
  yang lebih luas, relasi `exact` / `broader` / `related` dengan skor dan modifier (ukuran, urgensi, sisi, kontras,
  golongan, usia).
- **KPTL** (Lampiran II Kepdirjen HK.02.02/D/45193/2024) tidak dicoba: `jdih.kemkes.go.id` diblokir jaringan sesi ini.

## File
| file | isi |
|---|---|
| `bangun_acuan.py` | membangun acuan E0/E1, tautan, dan mengukur semua acuan dengan ukuran yang sama |
| `buat_lembar_validasi.py` | salinan lembar validasi PMIK (300 ICD + 300 LOINC) + usulan v2 + kolom jenis relasi |
| `out/HASIL.md`, `out/pengukuran.csv` | angka cakupan, median per RS, tabrakan, % beda harga |
| `out/acuan_entri.csv.gz` | entri acuan E1 dan anggotanya |
| `out/sinonim_saling_terbaik.csv.gz` | semua pasangan saling-terbaik + alasan diterima/ditolak |
| `out/tautan_standar.csv.gz` | tautan layanan -> kode, jenis relasi, skor, modifier |
| `out/sampel_tinjau_sinonim.csv` | 60 pasangan diterima (dari dokumen pengembangan) untuk dinilai manusia |
| `out/lembar_validasi_kode_eksperimen.xlsx` | titik awal gold set kode (bukan gold set final) |

## Menjalankan
```
python -I eksperimen/acuan_normalisasi/bangun_acuan.py
python -I eksperimen/acuan_normalisasi/buat_lembar_validasi.py
```

## Batasan
- Ketepatan sinonim dan kode belum diukur. Dari pengamatan sepintas pada sampel, masih ada pasangan keliru yang lolos
  penjaga (lihat `sampel_tinjau_sinonim.csv`); angka cakupan E1 adalah batas atas sampai dinilai manusia.
- Acuan E1 bersifat sirkular (dibangun dari data yang sama yang diukur); wajib divalidasi gold set.
- Tabrakan E0/E1 bernilai 0 menurut konstruksi (satu id = satu nama; pasangan yang muncul bersama ditolak).
