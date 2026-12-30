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
| konsep nama baku (awal) |   1324 |                   15 |             4.4  | 3.08-7.16 |           77.4 |        0.64 |                   16   |

Kolom: `pct_baris_dalam_grup` = porsi baris tersaring yang masuk grup ber->= 10 RS.

## Apakah penggabungan menaikkan variasi?
Untuk 699 grup konsep hasil gabungan (>= 2 nama), dibandingkan dengan nama anggota yang paling banyak RS-nya
(kelas sama): median p90/p10 konsep 4.68 vs nama 4.36; konsep lebih lebar > 10% pada
32.8% grup; median tambahan RS per grup 6.0.

## Sensitivitas
| skenario                           | pengelompokan   |   grup |   median_rs_per_grup |   median_p90_p10 | kuartil   |   pct_grup_ge3 |   median_cv |   pct_baris_dalam_grup |
|:-----------------------------------|:----------------|-------:|---------------------:|-----------------:|:----------|---------------:|------------:|-----------------------:|
| MIN_RS = 5                         | nama persis     |   2509 |                    7 |             3.43 | 2.40-5.60 |           58.7 |        0.57 |                   14.6 |
| MIN_RS = 5                         | konsep          |   3835 |                    7 |             3.57 | 2.48-6.00 |           61.6 |        0.59 |                   24.3 |
| MIN_RS = 20                        | nama persis     |    275 |                   30 |             5    | 3.30-7.34 |           84.7 |        0.67 |                    5.4 |
| MIN_RS = 20                        | konsep          |    488 |                   31 |             5.11 | 3.43-7.42 |           85.7 |        0.7  |                   10.1 |
| tahun dokumen >= 2018              | nama persis     |    590 |                   15 |             3.69 | 2.70-5.66 |           66.1 |        0.59 |                    7.9 |
| tahun dokumen >= 2018              | konsep          |   1006 |                   15 |             3.92 | 2.82-6.09 |           70.3 |        0.61 |                   14.4 |
| tahun dokumen >= 2021              | nama persis     |    387 |                   14 |             3.67 | 2.61-5.63 |           64.9 |        0.61 |                    6   |
| tahun dokumen >= 2021              | konsep          |    727 |                   15 |             3.97 | 2.83-6.22 |           70.7 |        0.62 |                   11.9 |
| konsep >= 2 kunci (hasil gabungan) | konsep          |   1298 |                   16 |             4.39 | 3.08-7.17 |           77.3 |        0.64 |                  nan   |
| konsep 1 kunci                     | konsep          |     26 |                   13 |             4.68 | 3.50-5.93 |           84.6 |        0.67 |                  nan   |

## 20 konsep dengan RS terbanyak
| nama_tampil       | kelas     |   n_rs |   n_kunci |       p10 |     median |        p90 |   rasio_p90_p10 |
|:------------------|:----------|-------:|----------:|----------:|-----------:|-----------:|----------------:|
| EKG               | Non-kelas |    158 |     43.00 | 30,000.00 |  60,000.00 | 120,000.00 |            4.00 |
| SGOT              | Non-kelas |    150 |     33.00 | 15,950.00 |  32,250.00 |  50,000.00 |            3.13 |
| Protein Total     | Non-kelas |    147 |     24.00 | 16,700.00 |  30,000.00 |  53,840.40 |            3.22 |
| SGPT              | Non-kelas |    145 |     37.00 | 16,200.00 |  35,000.00 |  50,000.00 |            3.09 |
| Kreatinin         | Non-kelas |    142 |     31.00 | 17,050.00 |  32,250.00 |  50,000.00 |            2.93 |
| Trigliserida      | Non-kelas |    136 |     41.00 | 23,250.00 |  36,900.00 |  58,500.00 |            2.52 |
| Bilirubin Total   | Non-kelas |    130 |     38.00 | 15,000.00 |  32,000.00 |  51,550.00 |            3.44 |
| Albumin           | Non-kelas |    129 |     19.00 | 15,000.00 |  31,200.00 |  50,000.00 |            3.33 |
| Ureum             | Non-kelas |    126 |     25.00 | 15,250.00 |  31,648.50 |  46,600.00 |            3.06 |
| Asam Urat         | Non-kelas |    126 |     20.00 | 19,000.00 |  32,750.00 |  50,000.00 |            2.63 |
| Nebulizer         | Non-kelas |    115 |     28.00 | 25,000.00 |  47,000.00 | 100,000.00 |            4.00 |
| Gamma GT          | Non-kelas |    105 |     18.00 | 23,400.00 |  40,950.00 |  86,800.00 |            3.71 |
| Golongan Darah    | Non-kelas |    103 |     19.00 |  9,000.00 |  20,000.00 |  35,000.00 |            3.89 |
| Vena Seksi        | Non-kelas |    102 |     24.00 | 76,250.00 | 225,000.00 | 479,250.00 |            6.29 |
| Pap Smear         | Non-kelas |    100 |     26.00 | 56,025.00 | 141,000.00 | 267,035.40 |            4.77 |
| Insisi Abses      | Non-kelas |    100 |     38.00 | 32,610.00 | 104,000.00 | 377,500.00 |           11.58 |
| Widal             | Non-kelas |     99 |     17.00 | 22,800.00 |  47,750.00 |  77,600.00 |            3.40 |
| Cholesterol Total | Non-kelas |     98 |     27.00 | 21,851.50 |  36,900.00 |  55,000.00 |            2.52 |
| CKMB              | Non-kelas |     97 |     14.00 | 50,000.00 | 115,000.00 | 284,600.00 |            5.69 |
| HDL Cholesterol   | Non-kelas |     94 |     34.00 | 25,300.00 |  50,000.00 |  73,400.00 |            2.90 |

## Batasan
- Harga nominal sampai seri IHK kesehatan BPS tersedia (lihat bagian penyesuaian IHK); beda tahun dokumen 2002-2026
  ikut terhitung sebagai variasi. Sensitivitas tahun >= 2018 / >= 2021 memperkecil efek ini.
- Konsep bisa menggabungkan nama yang sebenarnya berbeda (atau gagal menggabungkan sinonim); ketepatan menunggu
  `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.
- Belum ada kovariat RS (kelas RS, BLUD, kepemilikan) dan belum ada model campuran.
