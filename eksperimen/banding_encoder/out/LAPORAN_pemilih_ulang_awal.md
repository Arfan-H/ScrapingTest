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
| tfidf                         |   5 | sesudah pemilih ulang |                83.8 |                    83.8 |        0.851 |              78.4 |            70.4 |                        84.7 |                     14   |                116 |                  0 |
| tfidf                         |  10 | sesudah pemilih ulang |                84   |                    83.7 |        0.85  |              78.1 |            70.7 |                        84.5 |                     12.8 |                120 |                  0 |
| e5small                       |   5 | sebelum               |                70.4 |                    66.2 |        0.768 |              60.3 |            71.6 |                        68.2 |                      0   |                nan |                nan |
| e5small                       |   5 | sesudah pemilih ulang |                74.1 |                    71   |        0.796 |              64.9 |            72   |                        71.8 |                     10.5 |                 55 |                  0 |
| e5small                       |  10 | sesudah pemilih ulang |                74.4 |                    71.1 |        0.795 |              64.9 |            72.2 |                        71.7 |                      9   |                 59 |                  0 |
| hibrida e5small+tfidf (w=0.8) |   5 | sebelum               |                80.5 |                    78.1 |        0.814 |              71.7 |            72.8 |                        76.8 |                      0   |                nan |                nan |
| hibrida e5small+tfidf (w=0.8) |   5 | sesudah pemilih ulang |                85.8 |                    84.8 |        0.863 |              80.3 |            69.2 |                        86.7 |                     12   |                 79 |                  0 |
| hibrida e5small+tfidf (w=0.8) |  10 | sesudah pemilih ulang |                85.8 |                    84.8 |        0.862 |              80.1 |            69.4 |                        86.4 |                     10.6 |                 79 |                  0 |

`salah_jadi_benar` / `benar_jadi_salah` = jumlah kueri bisa-dijawab (separuh uji) yang berubah status peringkat 1.
Alasan coret pada kueri yang menjadi benar (hibrida, K=5): {'kata kontras': 46, 'angka berbeda': 15, 'kata satu sisi': 14, 'analit/spesimen satu sisi': 4}

## Contoh perubahan (hibrida, K=5; hanya nama dari dokumen pengembangan)
| arah             | kueri                               | sebelum                               | sesudah                                  | alasan_coret   |
|:-----------------|:------------------------------------|:--------------------------------------|:-----------------------------------------|:---------------|
| salah jadi benar | v.lumbosacral ap lateral            | v.lumbosacral ap lat                  | v. lumbosacral ap lateral                | kata kontras   |
| salah jadi benar | jahit luka 5 10 cm                  | jahit luka > 10 cm                    | jahit luka 5 10                          | angka berbeda  |
| salah jadi benar | miringotomi aspirasi telinga tengah | miringotomi i aspirasi telinga tengah | miringotomi aspirasi telinga             | kata kontras   |
| salah jadi benar | cranium lat                         | cranium ap lat                        | cranium                                  | kata kontras   |
| salah jadi benar | depigmentasi gingiva                | depigmentasi gingiva i regio          | ablasi depigmentasi gingiva per tindakan | kata kontras   |
| salah jadi benar | tromol kassa sedang                 | kassa tromol                          | tromol kassa sedang buah                 | kata kontras   |
| salah jadi benar | lumbal simpatektomi unilateral      | lumbal simpatektomi unilateral kh ii  | ilumbal simpatektomi unilateral          | kata kontras   |
| salah jadi benar | s1 kasus mahasiswa                  | mahasiswa iv s1                       | mahasiswa s1 div                         | kata kontras   |
