# Mutu hasil parser dan nama layanan ganda (2026-12-30)

Dihitung dari `pilot/out/dataset_v2/tarif_v2.csv.gz` (479.733 baris, parser beku `cb968f4`). **Ini indikator, bukan
akurasi**: akurasi resmi (dicocokkan dengan gambar PDF) menunggu penilaian gold set ekstraksi v3 yang sudah
dipra-registrasi.

## 1. Apakah hasil parser sudah benar?

| Kolom | Yang sudah terukur | Masalah yang diketahui |
|---|---|---|
| Harga | 99,9% harga cocok dengan teks baris PDF (456.533 langsung + 22.662 gabungan); 451 tidak cocok, ditandai | Cek visual 40 baris (v10): 3 sampai 4 salah tanpa tanda (bias optimistis, tidak untuk dikutip). Rincian komponen (jasa sarana/pelayanan) tidak disimpan untuk 153 ribu baris; kini diturunkan di `pilot/out/komponen_turunan/` |
| Nama layanan | 98% nama tanpa sisa kode/angka | 3,0% nama membawa kode atau angka sisa parser (dibersihkan di lapis nama baku v1.2); 48.583 nama digabung dari beberapa baris, 31.033 nama diambil dari baris atas; sebagian bersisa OCR ("Prostatektoml") |
| Kelas kamar | 20,6% kelas standar (III, II, I, VIP, VVIP, Utama); 65,8% Non-kelas (tabel tanpa kolom kelas) | 7,1% judul kolom kelas tak terbaca ("kolom 1/3"); 6,6% label lain, termasuk "RS kelas B/C" (12.406 baris) yang sebenarnya kelas RUMAH SAKIT, bukan kelas kamar; kelas yang ditulis sebagai judul bagian ("KELAS 2") tidak tertangkap |
| Tarif per kamar | 3.509 baris tarif kamar; 41,4% berkelas standar | 46,7% Non-kelas (kelas sering ada di nama, mis. "Kamar VIP"); dari 229 nama kamar yang punya >= 2 kelas di satu dokumen, 6 (2,6%) urutan harganya tidak naik dari III ke VIP (kemungkinan kolom tertukar) |
| Kategori | 98,5% baris punya judul tabel/bagian asli | `kategori_std` 55,3% jatuh ke "Tindakan Lain" (pemetaan kategori masih kasar) |

## 2. Nama yang sama dengan harga berbeda di satu dokumen

57.701 pasangan dokumen x nama (49,9% baris) muncul dengan lebih dari satu harga. Pembeda pertama yang tersimpan:

| Pembeda | Porsi |
|---|---|
| Kelas kamar | 58,7% |
| Halaman lain (tabel lain dengan judul sama) | 13,7% |
| Judul tabel/bagian (mis. rawat jalan vs rawat inap, MCU) | 12,7% |
| Varian (cito, eksekutif, luar jam) | 6,4% |
| Jenis rawat | 3,1% |
| Komponen | 0,7% |
| Satuan | 0,3% |
| **Tidak ada pembeda tersimpan** | **4,4%** (`nama_ganda_tanpa_pembeda.csv`) |

Contoh pembeda yang hilang (dokumen pengembangan): kelas ditulis sebagai judul bagian ("KELAS 2", Boyolali 60/2021
hlm. 17), sub-kelompok layanan di bawah judul yang sama (Jawa Tengah 34/2024 hlm. 30, "Ahli Gizi" Rp 25.000 dan
Rp 50.000), dan kolom harga yang judulnya tak terbaca (Boyolali 12/2018, "Tumpatan composit/sinar" tiga harga). Ini
bahan perbaikan parser setelah gold set dinilai: tangkap judul bagian berisi kelas/kategori harga sebagai kelas atau
varian.
