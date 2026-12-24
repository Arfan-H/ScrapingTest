# Variasi tarif antar-RSUD per konsep nama baku v1.1 (HASIL AWAL)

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
| konsep nama baku (awal) |   1237 |                   16 |             4.36 | 3.05-6.89 |           77   |        0.65 |                   13.5 |

Kolom: `pct_baris_dalam_grup` = porsi baris tersaring yang masuk grup ber->= 10 RS.

## Apakah penggabungan menaikkan variasi?
Untuk 698 grup konsep hasil gabungan (>= 2 nama), dibandingkan dengan nama anggota yang paling banyak RS-nya
(kelas sama): median p90/p10 konsep 4.66 vs nama 4.33; konsep lebih lebar > 10% pada
28.2% grup; median tambahan RS per grup 4.0.

## Sensitivitas
| skenario                           | pengelompokan   |   grup |   median_rs_per_grup |   median_p90_p10 | kuartil   |   pct_grup_ge3 |   median_cv |   pct_baris_dalam_grup |
|:-----------------------------------|:----------------|-------:|---------------------:|-----------------:|:----------|---------------:|------------:|-----------------------:|
| MIN_RS = 5                         | nama persis     |   2509 |                    7 |             3.43 | 2.40-5.60 |           58.7 |        0.57 |                   14.6 |
| MIN_RS = 5                         | konsep          |   3699 |                    7 |             3.49 | 2.46-5.76 |           60.9 |        0.58 |                   21.5 |
| MIN_RS = 20                        | nama persis     |    275 |                   30 |             5    | 3.30-7.34 |           84.7 |        0.67 |                    5.4 |
| MIN_RS = 20                        | konsep          |    423 |                   30 |             4.92 | 3.37-7.18 |           83.5 |        0.68 |                    8   |
| tahun dokumen >= 2018              | nama persis     |    590 |                   15 |             3.69 | 2.70-5.66 |           66.1 |        0.59 |                    7.9 |
| tahun dokumen >= 2018              | konsep          |    940 |                   15 |             3.78 | 2.74-5.78 |           67.9 |        0.6  |                   12   |
| tahun dokumen >= 2021              | nama persis     |    387 |                   14 |             3.67 | 2.61-5.63 |           64.9 |        0.61 |                    6   |
| tahun dokumen >= 2021              | konsep          |    660 |                   14 |             3.7  | 2.68-5.90 |           67.3 |        0.6  |                    9.6 |
| konsep >= 2 kunci (hasil gabungan) | konsep          |   1163 |                   16 |             4.35 | 3.02-6.90 |           76.6 |        0.64 |                  nan   |
| konsep 1 kunci                     | konsep          |     74 |                   13 |             4.62 | 3.24-6.37 |           82.4 |        0.69 |                  nan   |

## 20 konsep dengan RS terbanyak
| nama_tampil       | kelas     |   n_rs |   n_kunci |       p10 |     median |        p90 |   rasio_p90_p10 |
|:------------------|:----------|-------:|----------:|----------:|-----------:|-----------:|----------------:|
| EKG               | Non-kelas |    132 |      6.00 | 30,000.00 |  60,000.00 | 110,650.00 |            3.69 |
| SGOT              | Non-kelas |    124 |      5.00 | 16,150.00 |  30,791.50 |  47,980.00 |            2.97 |
| Albumin           | Non-kelas |    121 |      6.00 | 15,500.00 |  31,000.00 |  50,000.00 |            3.23 |
| SGPT              | Non-kelas |    119 |      7.00 | 15,900.00 |  33,000.00 |  50,000.00 |            3.14 |
| Asam Urat         | Non-kelas |    119 |      5.00 | 19,000.00 |  32,500.00 |  50,014.80 |            2.63 |
| Ureum             | Non-kelas |    113 |      6.00 | 15,100.00 |  31,000.00 |  47,280.00 |            3.13 |
| Nebulizer         | Non-kelas |    108 |      4.00 | 25,000.00 |  45,000.00 |  97,900.00 |            3.92 |
| Trigliserida      | Non-kelas |    107 |      7.00 | 24,775.20 |  37,200.00 |  60,000.00 |            2.42 |
| Bilirubin Total   | Non-kelas |    107 |     11.00 | 15,000.00 |  32,500.00 |  52,400.00 |            3.49 |
| Golongan Darah    | Non-kelas |     94 |      7.00 |  8,510.00 |  20,000.00 |  35,000.00 |            4.11 |
| Protein Total     | Non-kelas |     93 |      7.00 | 15,500.00 |  34,800.00 |  52,880.00 |            3.41 |
| Widal             | Non-kelas |     92 |      7.00 | 23,100.00 |  46,375.00 |  77,950.00 |            3.37 |
| Globulin          | Non-kelas |     88 |      6.00 | 18,500.00 |  30,000.00 |  51,500.00 |            2.78 |
| VDRL              | Non-kelas |     85 |      8.00 | 23,100.00 |  50,000.00 |  90,600.00 |            3.92 |
| Retikulosit       | Non-kelas |     82 |     12.00 |  8,000.00 |  31,500.00 |  79,500.00 |            9.94 |
| Gamma GT          | Non-kelas |     80 |      6.00 | 26,800.00 |  45,000.00 |  80,500.00 |            3.00 |
| EEG               | Non-kelas |     77 |      9.00 | 82,500.00 | 250,000.00 | 500,000.00 |            6.06 |
| Biopsi            | Non-kelas |     76 |      1.00 | 45,000.00 | 150,000.00 | 900,250.00 |           20.01 |
| Analisa Gas Darah | Non-kelas |     75 |     11.00 | 82,500.00 | 230,000.00 | 440,830.00 |            5.34 |
| Analisa Sperma    | Non-kelas |     74 |     11.00 | 35,870.00 | 100,000.00 | 216,025.00 |            6.02 |

## Batasan
- Harga nominal sampai seri IHK kesehatan BPS tersedia (lihat bagian penyesuaian IHK); beda tahun dokumen 2002-2026
  ikut terhitung sebagai variasi. Sensitivitas tahun >= 2018 / >= 2021 memperkecil efek ini.
- Konsep bisa menggabungkan nama yang sebenarnya berbeda (atau gagal menggabungkan sinonim); ketepatan menunggu
  `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.
- Belum ada kovariat RS (kelas RS, BLUD, kepemilikan) dan belum ada model campuran.
