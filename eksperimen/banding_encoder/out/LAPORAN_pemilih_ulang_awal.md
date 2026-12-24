# Pemilih ulang berbasis penjaga (HASIL AWAL, label silver)

Data dan sampel sama dengan `LAPORAN_banding_encoder_awal.md` (separuh uji: kueri bisa-dijawab dan tanpa padanan).
K kandidat teratas -> kandidat yang ditolak penjaga dicoret -> kandidat tersisa terbaik, atau "konsep baru" bila
semua dicoret. Token modalitas (ct/mri/usg/rontgen/foto) hanya dihitung kontras bila kedua nama memuat modalitas
yang berbeda. Ambang "belum ada padanan" dikalibrasi ulang di separuh kalibrasi.

**Catatan penting:** label silver dibangun dengan penjaga yang sama, jadi sebagian kenaikan mengikuti cara label
dibuat. Angka yang bisa dikutip menunggu penilaian `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.

## Hasil
| pengurut                      |   K | tahap                 |   hit1_bisa_dijawab |   akurasi_dengan_ambang |   auroc_skor |   presisi_jawaban |   porsi_dijawab |   tolak_benar_tanpa_padanan |   semua_kandidat_dicoret |   salah_jadi_benar |   benar_jadi_salah |
|:------------------------------|----:|:----------------------|--------------------:|------------------------:|-------------:|------------------:|----------------:|----------------------------:|-------------------------:|-------------------:|-------------------:|
| tfidf                         |   5 | sebelum               |                76.1 |                    74.3 |        0.77  |              66.7 |            74.5 |                        73   |                      0   |                nan |                nan |
| tfidf                         |   5 | sesudah pemilih ulang |                83.2 |                    83.3 |        0.851 |              78   |            70.3 |                        84.6 |                     14.2 |                110 |                  4 |
| tfidf                         |  10 | sesudah pemilih ulang |                83.3 |                    83.3 |        0.85  |              77.8 |            70.5 |                        84.3 |                     12.9 |                114 |                  4 |
| e5small                       |   5 | sebelum               |                70.4 |                    66.2 |        0.768 |              60.3 |            71.6 |                        68.2 |                      0   |                nan |                nan |
| e5small                       |   5 | sesudah pemilih ulang |                73.6 |                    70.8 |        0.799 |              64.9 |            71.8 |                        71.9 |                     10.6 |                 51 |                  3 |
| e5small                       |  10 | sesudah pemilih ulang |                73.9 |                    70.9 |        0.797 |              64.8 |            72   |                        71.8 |                      9.1 |                 55 |                  3 |
| hibrida e5small+tfidf (w=0.8) |   5 | sebelum               |                80.5 |                    78.1 |        0.814 |              71.7 |            72.8 |                        76.8 |                      0   |                nan |                nan |
| hibrida e5small+tfidf (w=0.8) |   5 | sesudah pemilih ulang |                85.2 |                    84.5 |        0.864 |              80.1 |            68.9 |                        86.8 |                     12.3 |                 75 |                  5 |
| hibrida e5small+tfidf (w=0.8) |  10 | sesudah pemilih ulang |                85.2 |                    84.4 |        0.863 |              79.9 |            69.1 |                        86.6 |                     10.6 |                 75 |                  5 |

`salah_jadi_benar` / `benar_jadi_salah` = jumlah kueri bisa-dijawab (separuh uji) yang berubah status peringkat 1.
Alasan coret pada kueri yang menjadi benar (hibrida, K=5): {'kata kontras': 42, 'angka berbeda': 15, 'kata satu sisi': 14, 'analit/spesimen satu sisi': 4}

## Contoh perubahan (hibrida, K=5; hanya nama dari dokumen pengembangan)
| arah             | kueri                               | sebelum                               | sesudah                                  | alasan_coret   |
|:-----------------|:------------------------------------|:--------------------------------------|:-----------------------------------------|:---------------|
| salah jadi benar | jahit luka 5 10 cm                  | jahit luka > 10 cm                    | jahit luka 5 10                          | angka berbeda  |
| salah jadi benar | miringotomi aspirasi telinga tengah | miringotomi i aspirasi telinga tengah | miringotomi aspirasi telinga             | kata kontras   |
| salah jadi benar | depigmentasi gingiva                | depigmentasi gingiva i regio          | ablasi depigmentasi gingiva per tindakan | kata kontras   |
| salah jadi benar | tromol kassa sedang                 | kassa tromol                          | tromol kassa sedang buah                 | kata kontras   |
| salah jadi benar | lumbal simpatektomi unilateral      | lumbal simpatektomi unilateral kh ii  | ilumbal simpatektomi unilateral          | kata kontras   |
| salah jadi benar | s1 kasus mahasiswa                  | mahasiswa iv s1                       | mahasiswa s1 div                         | kata kontras   |
| salah jadi benar | tarif paket rawat inap              | tarif rawat inap                      | paket rawat inap                         | kata satu sisi |
| salah jadi benar | colostomy per laparatomy            | colostomy dengan laparatomy la        | colostomy dangan laparatomy              | kata satu sisi |
| benar jadi salah | sacrum cocygeus lat                 | sacrum cocygeus                       | sacrum lat                               | kata kontras   |
