# IHK kesehatan BPS (belum tersedia)

`eksperimen/variasi_konsep/hitung_variasi.py` menyesuaikan harga ke tahun dasar bila file berikut ada:

`pilot/ref/ihk/ihk_kesehatan_tahunan.csv` dengan kolom `tahun,indeks` (satu deret yang sudah disambung ke satu basis,
mis. 2022=100), satu baris per tahun 2001-2026, plus `SUMBER.md` (URL tabel BPS, tanggal unduh, basis asli tiap
periode, cara penyambungan).

Catatan: BPS mengganti basis IHK beberapa kali (2002, 2007, 2012, 2018, 2022) dan kelompok "kesehatan" berubah
definisinya saat IHK 2018=100 (7 -> 11 kelompok). Deret harus disambung dengan faktor penghubung pada tahun tumpang
tindih. Situs bps.go.id diblokir jaringan sesi Claude Code; data perlu diunduh manual dan di-push ke folder ini.

## Status pencarian (2026-12-24)
Seri IHK kesehatan BPS 2001-2026 **belum didapat**; file `ihk_kesehatan_tahunan.csv` sengaja tidak dibuat.
- `www.bps.go.id` diblokir jaringan sesi Claude Code; pembacaan halaman lewat agen web-fetch ditolak pemeriksa izin
  otomatis.
- Pencarian web (dibatasi domain bps.go.id) hanya menampilkan RINGKASAN mesin pencari atas siaran pers BPS, belum
  diverifikasi ke tabel aslinya. Inflasi tahun kalender kelompok kesehatan nasional yang disebut ringkasan itu:
  2022: 2,87%; 2023: 1,94%; 2024: 1,93%. (Angka 2019 "0,29%" tampaknya inflasi BULANAN Desember, bukan tahunan.)
  Sumber: siaran pers BPS 2 Januari 2023, 2 Januari 2024, 2 Januari 2025.
- Tahun yang kosong: 2001-2021, 2025, 2026 (dan 2022-2024 belum terverifikasi).
- Yang dibutuhkan: tabel BPS "Inflasi Tahun Kalender (Y-to-D) Menurut Kelompok Pengeluaran" untuk tiap basis IHK
  (2002=100, 2007=100, 2012=100, 2018=100, 2022=100), diunduh manual.
