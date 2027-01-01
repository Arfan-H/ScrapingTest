# Lapisan OCR untuk graf v3 (pilot/src/bangun_graf_v3_ocr.py)

Baris siap_pakai dataset tambahan OCR dimasukkan ke graf sebagai lapisan TAMBAHAN; graf v3 tidak diubah. Gabungkan dengan
`muat_graf_v3_ocr()` di pilot/src/bangun_graf_v3_ocr.py. Semua node dan relasi lapisan ini ber-props sumber = "ocr_penuh".

- Baris masuk graf: 7,124 (siap_pakai) dari 11,947 baris OCR; 4,823 baris perlu_dicek TIDAK masuk.
- Peraturan: 32; RS: 30 (22 RS baru di graf).
- Node baru: Layanan 4,024, Konsep 3,030, Dokumen 32, RS 22, KabKota 10.
- Relasi baru: MENETAPKAN_TARIF 7,124, KATEGORI 7,054, MENARIFKAN 5,767, ANGGOTA_KONSEP 4,042, DI_BAGIAN 2,215, BERLAKU_UNTUK 32, DI_WILAYAH 19, BAGIAN_DARI 10.
- Layanan: 5,809 layanan_kunci; 2,300 baris jatuh ke layanan yang
  sudah ada di graf v3 (nama sama dengan PDF teks).
- Konsep: konsep baru OCR 3,694 baris, kunci sama 2,795 baris, pasangan ejaan v1.2 635 baris.
  - "kunci sama": kunci konsep nama baku v1.2 yang sama persis dengan dataset utama (bisa dibandingkan dengan RS di PDF
    teks).
  - "pasangan ejaan v1.2": sama persis setelah sisa OCR dibuang dari kunci (rp, angka lepas, huruf berulang, satu huruf
    penanda daftar di awal), atau beda ejaan/spasi/vokal menurut aturan gabung_ejaan.sama (dengan penjaga); satu-satunya
    konsep kandidat, dan tidak bentrok di halaman yang sama.
  - "konsep baru OCR": kunci yang belum ada di nama baku; digabung antar-dokumen OCR bila kuncinya sama atau sepasang
    ejaan (KOCR*, otomatis, belum divalidasi).
- Konsep yang kini punya harga dari RS OCR DAN RS PDF teks: 2,222. Terbanyak: Fistulografi (10 RS OCR + 96 RS PDF teks), EKG (9 RS OCR + 193 RS PDF teks), Nebulizer (7 RS OCR + 143 RS PDF teks), Analisa Sperma (6 RS OCR + 127 RS PDF teks), Vena Seksi (6 RS OCR + 127 RS PDF teks), Insisi Abses (6 RS OCR + 118 RS PDF teks).
- MENARIFKAN dari OCR dipisah dari MENARIFKAN graf v3 (peraturan berbeda); bedakan dengan props sumber.
- Catatan: props ringkasan node lama (n_rs, n_baris pada Konsep/Layanan graf v3) tidak dihitung ulang.
