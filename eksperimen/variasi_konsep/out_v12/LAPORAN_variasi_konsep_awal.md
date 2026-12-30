# Variasi tarif antar-RSUD per konsep nama baku v1.2 (HASIL AWAL)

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
| konsep nama baku (awal) |   1296 |                   16 |             4.4  | 3.06-7.16 |           77.2 |        0.65 |                   15.6 |

Kolom: `pct_baris_dalam_grup` = porsi baris tersaring yang masuk grup ber->= 10 RS.

## Apakah penggabungan menaikkan variasi?
Untuk 689 grup konsep hasil gabungan (>= 2 nama), dibandingkan dengan nama anggota yang paling banyak RS-nya
(kelas sama): median p90/p10 konsep 4.72 vs nama 4.38; konsep lebih lebar > 10% pada
29.9% grup; median tambahan RS per grup 6.0.

## Sensitivitas
| skenario                           | pengelompokan   |   grup |   median_rs_per_grup |   median_p90_p10 | kuartil   |   pct_grup_ge3 |   median_cv |   pct_baris_dalam_grup |
|:-----------------------------------|:----------------|-------:|---------------------:|-----------------:|:----------|---------------:|------------:|-----------------------:|
| MIN_RS = 5                         | nama persis     |   2509 |                    7 |             3.43 | 2.40-5.60 |           58.7 |        0.57 |                   14.6 |
| MIN_RS = 5                         | konsep          |   3766 |                    7 |             3.57 | 2.49-5.95 |           61.7 |        0.59 |                   23.7 |
| MIN_RS = 20                        | nama persis     |    275 |                   30 |             5    | 3.30-7.34 |           84.7 |        0.67 |                    5.4 |
| MIN_RS = 20                        | konsep          |    477 |                   31 |             5    | 3.44-7.37 |           85.1 |        0.7  |                    9.9 |
| tahun dokumen >= 2018              | nama persis     |    590 |                   15 |             3.69 | 2.70-5.66 |           66.1 |        0.59 |                    7.9 |
| tahun dokumen >= 2018              | konsep          |    982 |                   15 |             3.88 | 2.80-6.22 |           69.6 |        0.61 |                   14   |
| tahun dokumen >= 2021              | nama persis     |    387 |                   14 |             3.67 | 2.61-5.63 |           64.9 |        0.61 |                    6   |
| tahun dokumen >= 2021              | konsep          |    713 |                   15 |             3.88 | 2.79-6.28 |           69.6 |        0.62 |                   11.5 |
| konsep >= 2 kunci (hasil gabungan) | konsep          |   1260 |                   16 |             4.4  | 3.06-7.18 |           77   |        0.65 |                  nan   |
| konsep 1 kunci                     | konsep          |     36 |                   13 |             4.66 | 3.20-6.06 |           83.3 |        0.66 |                  nan   |

## 20 konsep dengan RS terbanyak
| nama_tampil       | kelas     |   n_rs |   n_kunci |       p10 |     median |        p90 |   rasio_p90_p10 |
|:------------------|:----------|-------:|----------:|----------:|-----------:|-----------:|----------------:|
| EKG               | Non-kelas |    158 |     39.00 | 30,000.00 |  60,000.00 | 120,000.00 |            4.00 |
| SGOT              | Non-kelas |    148 |     28.00 | 16,350.00 |  32,250.00 |  50,000.00 |            3.06 |
| Protein Total     | Non-kelas |    144 |     17.00 | 16,100.00 |  30,000.00 |  53,490.00 |            3.32 |
| SGPT              | Non-kelas |    143 |     30.00 | 16,700.00 |  35,000.00 |  50,000.00 |            2.99 |
| Kreatinin         | Non-kelas |    140 |     25.00 | 17,000.00 |  32,000.00 |  50,000.00 |            2.94 |
| Trigliserida      | Non-kelas |    133 |     35.00 | 23,100.00 |  36,800.00 |  59,400.00 |            2.57 |
| Bilirubin Total   | Non-kelas |    128 |     33.00 | 15,000.00 |  32,000.00 |  51,650.00 |            3.44 |
| Albumin           | Non-kelas |    126 |     12.00 | 15,250.00 |  31,100.00 |  49,200.00 |            3.23 |
| Ureum             | Non-kelas |    124 |     20.00 | 15,150.00 |  31,648.50 |  46,760.00 |            3.09 |
| Asam Urat         | Non-kelas |    123 |     13.00 | 19,200.00 |  32,500.00 |  50,000.00 |            2.60 |
| Nebulizer         | Non-kelas |    113 |     23.00 | 25,000.00 |  45,000.00 |  98,800.00 |            3.95 |
| Gamma GT          | Non-kelas |    104 |     14.00 | 23,300.00 |  41,475.00 |  87,100.00 |            3.74 |
| Golongan Darah    | Non-kelas |    102 |     17.00 |  9,000.00 |  20,000.00 |  35,000.00 |            3.89 |
| Vena Seksi        | Non-kelas |     99 |     17.00 | 85,000.00 | 225,000.00 | 484,000.00 |            5.69 |
| Pap Smear         | Non-kelas |     98 |     24.00 | 55,575.00 | 141,000.00 | 271,106.20 |            4.88 |
| Cholesterol Total | Non-kelas |     98 |     24.00 | 21,851.50 |  36,900.00 |  55,000.00 |            2.52 |
| Widal             | Non-kelas |     97 |     12.00 | 22,600.00 |  45,000.00 |  77,700.00 |            3.44 |
| CKMB              | Non-kelas |     97 |     14.00 | 50,000.00 | 115,000.00 | 284,600.00 |            5.69 |
| Insisi Abses      | Non-kelas |     97 |     31.00 | 31,740.00 | 100,000.00 | 361,500.00 |           11.39 |
| HDL Cholesterol   | Non-kelas |     92 |     28.00 | 25,100.00 |  50,000.00 |  71,800.00 |            2.86 |

## Batasan
- Harga nominal sampai seri IHK kesehatan BPS tersedia (lihat bagian penyesuaian IHK); beda tahun dokumen 2002-2026
  ikut terhitung sebagai variasi. Sensitivitas tahun >= 2018 / >= 2021 memperkecil efek ini.
- Konsep bisa menggabungkan nama yang sebenarnya berbeda (atau gagal menggabungkan sinonim); ketepatan menunggu
  `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.
- Belum ada kovariat RS (kelas RS, BLUD, kepemilikan) dan belum ada model campuran.
