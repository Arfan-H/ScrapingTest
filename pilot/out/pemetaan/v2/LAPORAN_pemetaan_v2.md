# Laporan pemetaan kode v2 (kandidat -> re-ranking -> keputusan)

Dibuat oleh `pilot/src/petakan_kode_v2.py`. **Semua hasil masih USULAN**: belum ada gold set kode, jadi tidak ada
angka akurasi. Bobot re-ranking (0.04/0.04) dan ambang keputusan (0.82/0.72, selisih 0.02)
ditetapkan di depan dan akan diganti/dikalibrasi dengan bagian dev gold set kode.

## Ringkasan
- Layanan_kunci: 199,939 (v1 per nama_norm; 100.0% kunci v2 punya pasangan nama di baseline v1).
- Sistem kode: {'ICD-9-CM': 142149, 'Lokal': 33887, 'LOINC': 23903}.
- Keputusan: {'tanpa_padanan_memadai': 89899, 'usulan_lemah': 59350, 'lokal': 33887, 'usulan_kuat': 16803}.
- Dari kunci berkode di kedua versi (164,657), usulan top-1 berubah pada 14.7%
  (berbobot baris: 13.6%).
- Kunci yang memakai kamus v3: 28.4%.

## Kasus yang sudah diketahui (contoh hanya dari kunci yang muncul di dokumen pengembangan)
| layanan_kunci | usulan v1 (baseline) | usulan v2 | keputusan v2 |
|---|---|---|---|
| sectio caesaria \| kebidanan | 74.0 \| Classical cesarean section | 74.0 \| Classical cesarean section | usulan_lemah |
| sectio caesaria \| operasi | 74.0 \| Classical cesarean section | 74.0 \| Classical cesarean section | usulan_lemah |
| sectio caesaria \| rawat jalan | 74.0 \| Classical cesarean section | 74.0 \| Classical cesarean section | usulan_lemah |
| seksio sesaria \| kebidanan | 74.0 \| Classical cesarean section | 74.0 \| Classical cesarean section | usulan_lemah |
| seksio sesaria \| operasi | 74.0 \| Classical cesarean section | 74.0 \| Classical cesarean section | usulan_lemah |
| sectio caesarea \| kebidanan | 74.0 \| Classical cesarean section | 74.0 \| Classical cesarean section | usulan_lemah |
| vena sectio \| kebidanan | 74.0 \| Classical cesarean section | 38.94 \| Venous cutdown | usulan_lemah |
| vena sectio \| operasi | 74.0 \| Classical cesarean section | 38.94 \| Venous cutdown | usulan_lemah |
| vena sectio \| kesehatan jiwa | 74.0 \| Classical cesarean section | 38.94 \| Venous cutdown | usulan_lemah |
| sectio alta \| operasi | 74.0 \| Classical cesarean section | 57.18 \| Other suprapubic cystostomy | usulan_lemah |
| sectio alta \| kebidanan | 74.0 \| Classical cesarean section | 57.18 \| Other suprapubic cystostomy | usulan_lemah |
| sectio alta \| rawat jalan | 74.0 \| Classical cesarean section | 57.18 \| Other suprapubic cystostomy | usulan_lemah |
| frozen section \| patologi anatomi | 74.0 \| Classical cesarean section | 11529-5 \| Surgical pathology study | usulan_lemah |
| frozen section \| laboratorium | 74.0 \| Classical cesarean section | 11529-5 \| Surgical pathology study | tanpa_padanan_memadai |
| thorax \| ct scan | 87.49 \| Other chest x-ray | 87.41 \| Computerized axial tomography of thorax | usulan_kuat |
| thorax \| radiologi | 87.49 \| Other chest x-ray | 87.49 \| Other chest x-ray | usulan_lemah |
| pelvis \| radiologi | 88.26 \| Other skeletal x-ray of pelvis and hip | 88.26 \| Other skeletal x-ray of pelvis and hip | usulan_kuat |

## Keterbatasan
- Perubahan ini dibuat dengan melihat contoh kesalahan baseline (sectio, sc, thorax). Saat gold set kode dibuat,
  nama-nama kelompok itu dicatat sebagai data pengembangan atau dikeluarkan dari bagian test.
- Konteks diambil dari `judul_bagian`/`bagian_kanonik` turunan heuristik (pilot/out/dataset_v2/KAMUS_DATA_v2.md).
- Fitur graf (harga relatif di dalam RS, pola muncul bersama) belum dipakai di sini; tersedia di
  `kandidat_padanan_layanan.csv.gz` untuk pencocokan antar-layanan.
