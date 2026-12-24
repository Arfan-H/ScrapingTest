# IHK kesehatan BPS (belum tersedia)

`eksperimen/variasi_konsep/hitung_variasi.py` menyesuaikan harga ke tahun dasar bila file berikut ada:

`pilot/ref/ihk/ihk_kesehatan_tahunan.csv` dengan kolom `tahun,indeks` (satu deret yang sudah disambung ke satu basis,
mis. 2022=100), satu baris per tahun 2001-2026, plus `SUMBER.md` (URL tabel BPS, tanggal unduh, basis asli tiap
periode, cara penyambungan).

Catatan: BPS mengganti basis IHK beberapa kali (2002, 2007, 2012, 2018, 2022) dan kelompok "kesehatan" berubah
definisinya saat IHK 2018=100 (7 -> 11 kelompok). Deret harus disambung dengan faktor penghubung pada tahun tumpang
tindih. Situs bps.go.id diblokir jaringan sesi Claude Code; data perlu diunduh manual dan di-push ke folder ini.
