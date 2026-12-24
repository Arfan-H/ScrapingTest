# Variasi tarif antar-RSUD per konsep nama baku v1 (HASIL AWAL)

**Label: AWAL.** Konsep nama baku (eksperimen/nama_baku) belum diukur ketepatannya dengan gold set pasangan; harga
NOMINAL. Jangan dikutip sebagai temuan akhir.

- Penyesuaian IHK kesehatan BPS: TIDAK dipakai: file seri IHK kesehatan belum ada (bps.go.id diblokir jaringan sesi ini); harga nominal.
- Grup = id x kelas dengan >= 10 RS; satu harga per RS (median bila ganda). Penyaring sama dengan baseline
  `pilot/out/analisis/LAPORAN_variasi_awal.md`, ditambah: tanpa penanda cito/elektif/luar jam/WNA, tanpa konsep generik.

## Penyaringan
| langkah                                 |   baris |
|:----------------------------------------|--------:|
| semua baris                             |  479733 |
| tanpa PMK                               |  462153 |
| dokumen versi terbaru per RS            |  340188 |
| tanpa tanda masalah                     |  288365 |
| total, tanpa varian, kelas standar      |  267411 |
| tanpa penanda cito/elektif/luar jam/WNA |  263444 |
| tanpa nama generik                      |  258682 |

## Perbandingan pengelompokan
| pengelompokan           |   grup |   median_rs_per_grup |   median_p90_p10 | kuartil   |   pct_grup_ge3 |   median_cv |   pct_baris_dalam_grup |
|:------------------------|-------:|---------------------:|-----------------:|:----------|---------------:|------------:|-----------------------:|
| nama persis (baseline)  |    804 |                   15 |             4.32 | 3.03-6.64 |           76.1 |        0.64 |                    9.1 |
| layanan_kunci           |    549 |                   14 |             3.92 | 2.95-6.00 |           71.9 |        0.6  |                    5.2 |
| konsep nama baku (awal) |   1067 |                   16 |             4.35 | 3.03-6.71 |           76.3 |        0.65 |                   11.8 |

Kolom: `pct_baris_dalam_grup` = porsi baris tersaring yang masuk grup ber->= 10 RS.

## Apakah penggabungan menaikkan variasi?
Untuk 617 grup konsep hasil gabungan (>= 2 nama), dibandingkan dengan nama anggota yang paling banyak RS-nya
(kelas sama): median p90/p10 konsep 4.55 vs nama 4.34; konsep lebih lebar > 10% pada
22.9% grup; median tambahan RS per grup 2.0.

## Sensitivitas
| skenario                           | pengelompokan   |   grup |   median_rs_per_grup |   median_p90_p10 | kuartil   |   pct_grup_ge3 |   median_cv |   pct_baris_dalam_grup |
|:-----------------------------------|:----------------|-------:|---------------------:|-----------------:|:----------|---------------:|------------:|-----------------------:|
| MIN_RS = 5                         | nama persis     |   2509 |                    7 |             3.43 | 2.40-5.60 |           58.7 |        0.57 |                   14.6 |
| MIN_RS = 5                         | konsep          |   3363 |                    7 |             3.45 | 2.42-5.57 |           59.6 |        0.58 |                   19.2 |
| MIN_RS = 20                        | nama persis     |    275 |                   30 |             5    | 3.30-7.34 |           84.7 |        0.67 |                    5.4 |
| MIN_RS = 20                        | konsep          |    365 |                   29 |             4.76 | 3.25-6.90 |           81.9 |        0.66 |                    6.9 |
| tahun dokumen >= 2018              | nama persis     |    590 |                   15 |             3.69 | 2.70-5.66 |           66.1 |        0.59 |                    7.9 |
| tahun dokumen >= 2018              | konsep          |    819 |                   15 |             3.75 | 2.75-5.69 |           67.5 |        0.6  |                   10.4 |
| tahun dokumen >= 2021              | nama persis     |    387 |                   14 |             3.67 | 2.61-5.63 |           64.9 |        0.61 |                    6   |
| tahun dokumen >= 2021              | konsep          |    559 |                   14 |             3.7  | 2.70-5.52 |           66.9 |        0.6  |                    8.1 |
| konsep >= 2 kunci (hasil gabungan) | konsep          |    902 |                   16 |             4.35 | 3.02-6.79 |           76.1 |        0.64 |                  nan   |
| konsep 1 kunci                     | konsep          |    165 |                   13 |             4.43 | 3.10-6.28 |           77.6 |        0.66 |                  nan   |

## 20 konsep dengan RS terbanyak
| nama_tampil       | kelas     |   n_rs |   n_kunci |       p10 |     median |        p90 |   rasio_p90_p10 |
|:------------------|:----------|-------:|----------:|----------:|-----------:|-----------:|----------------:|
| EKG               | Non-kelas |    131 |      5.00 | 30,000.00 |  60,000.00 | 107,500.00 |            3.58 |
| SGOT              | Non-kelas |    124 |      5.00 | 16,150.00 |  30,791.50 |  47,980.00 |            2.97 |
| SGPT              | Non-kelas |    119 |      7.00 | 15,900.00 |  33,000.00 |  50,000.00 |            3.14 |
| Albumin           | Non-kelas |    119 |      3.00 | 15,400.00 |  30,000.00 |  50,000.00 |            3.25 |
| Asam Urat         | Non-kelas |    118 |      4.00 | 19,000.00 |  32,250.00 |  50,000.00 |            2.63 |
| Ureum             | Non-kelas |    111 |      4.00 | 15,000.00 |  30,000.00 |  47,300.00 |            3.15 |
| Nebulizer         | Non-kelas |    107 |      2.00 | 25,000.00 |  45,000.00 |  98,200.00 |            3.93 |
| Trigliserida      | Non-kelas |    107 |      7.00 | 24,775.20 |  37,200.00 |  60,000.00 |            2.42 |
| Bilirubin Total   | Non-kelas |    104 |      8.00 | 15,750.00 |  32,750.00 |  52,400.00 |            3.33 |
| Golongan Darah    | Non-kelas |     94 |      7.00 |  8,510.00 |  20,000.00 |  35,000.00 |            4.11 |
| Widal             | Non-kelas |     89 |      5.00 | 22,800.00 |  45,000.00 |  77,500.00 |            3.40 |
| Protein Total     | Non-kelas |     87 |      2.00 | 15,000.00 |  32,000.00 |  52,400.00 |            3.49 |
| Globulin          | Non-kelas |     83 |      1.00 | 18,500.00 |  30,000.00 |  50,000.00 |            2.70 |
| VDRL              | Non-kelas |     78 |      3.00 | 22,500.00 |  48,150.00 |  86,200.00 |            3.83 |
| EEG               | Non-kelas |     77 |      9.00 | 82,500.00 | 250,000.00 | 500,000.00 |            6.06 |
| Biopsi            | Non-kelas |     76 |      1.00 | 45,000.00 | 150,000.00 | 900,250.00 |           20.01 |
| Gamma GT          | Non-kelas |     76 |      2.00 | 26,000.00 |  45,000.00 |  82,500.00 |            3.17 |
| Analisa Gas Darah | Non-kelas |     74 |     10.00 | 82,250.00 | 227,500.00 | 443,122.50 |            5.39 |
| Analisa Sperma    | Non-kelas |     73 |      9.00 | 35,580.00 | 100,000.00 | 217,350.00 |            6.11 |
| Retikulosit       | Non-kelas |     72 |      4.00 |  8,000.00 |  30,000.00 |  78,500.00 |            9.81 |

## Batasan
- Harga nominal sampai seri IHK kesehatan BPS tersedia (lihat bagian penyesuaian IHK); beda tahun dokumen 2002-2026
  ikut terhitung sebagai variasi. Sensitivitas tahun >= 2018 / >= 2021 memperkecil efek ini.
- Konsep bisa menggabungkan nama yang sebenarnya berbeda (atau gagal menggabungkan sinonim); ketepatan menunggu
  `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.
- Belum ada kovariat RS (kelas RS, BLUD, kepemilikan) dan belum ada model campuran.
