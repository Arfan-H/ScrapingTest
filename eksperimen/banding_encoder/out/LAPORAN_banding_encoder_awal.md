# Uji banding encoder: nama layanan -> konsep nama baku (HASIL AWAL)

**Label: AWAL, label silver.** Konsep acuan berasal dari eksperimen nama baku yang dibangun dengan e5-small + TF-IDF,
sehingga label condong menguntungkan kedua metode itu. Angka ini bukan ketepatan sebenarnya; itu menunggu penilaian
`eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.

## Desain
|                      |   nilai |
|:---------------------|--------:|
| rs_total             |     342 |
| rs_uji               |      68 |
| kunci_indeks         |  150936 |
| konsep_indeks        |  135851 |
| kueri_kandidat_bisa  |    3331 |
| kueri_kandidat_tidak |   25381 |
| kueri_sampel         |    4500 |
| kunci_keluar_gold    |     408 |

- RS uji (20%) tidak dipakai membangun indeks; kueri = nama yang hanya muncul di RS uji. Nama di lembar gold pasangan
  dikeluarkan. Sampel bertingkat: <= 3000 kueri bisa-dijawab + <= 1500 kueri tanpa padanan, dibagi dua
  (kalibrasi ambang / uji). Angka di bawah dari separuh UJI.

## Hasil
| encoder           |   hit1_bisa_dijawab |   akurasi_dengan_ambang |   porsi_dijawab |   hit5_bisa_dijawab |   ambang |   presisi_jawaban |   tolak_benar_tanpa_padanan |   auroc_skor |   detik |
|:------------------|--------------------:|------------------------:|----------------:|--------------------:|---------:|------------------:|----------------------------:|-------------:|--------:|
| cocok persis teks |                 0   |                    33.6 |             0.1 |               nan   | nan      |             nan   |                       nan   |      nan     |     nan |
| tfidf             |                76.1 |                    74.3 |            74.5 |                96.1 |   0.7922 |              66.7 |                        73   |        0.77  |      35 |
| e5small           |                70.4 |                    66.2 |            71.6 |                95.7 |   0.9553 |              60.3 |                        68.2 |        0.768 |     829 |
| e5base            |                69.8 |                    64.7 |            73.8 |                94   |   0.9488 |              58.3 |                        64.3 |        0.764 |    2823 |
| sapbert           |                59.6 |                    57.8 |            58.9 |                85.2 |   0.8754 |              53.8 |                        77.3 |        0.743 |    2041 |

Kolom: hit1/hit5 = konsep benar di peringkat 1 / 5 pada kueri yang bisa dijawab; akurasi_dengan_ambang = jawaban benar
atau menolak dengan benar ("belum ada padanannya") memakai ambang skor top-1 dari separuh kalibrasi; presisi_jawaban =
porsi jawaban yang benar; tolak_benar_tanpa_padanan = porsi kueri tanpa padanan yang ditolak; auroc_skor = kemampuan
skor top-1 memisahkan jawaban benar dari lainnya.
