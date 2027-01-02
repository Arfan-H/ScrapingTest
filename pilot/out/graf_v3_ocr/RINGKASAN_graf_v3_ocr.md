# Lapisan OCR untuk graf v3 (pilot/src/bangun_graf_v3_ocr.py)

Baris siap_pakai dataset tambahan OCR dimasukkan ke graf sebagai lapisan TAMBAHAN; graf v3 tidak diubah. Gabungkan dengan
`muat_graf_v3_ocr()` di pilot/src/bangun_graf_v3_ocr.py. Semua node dan relasi lapisan ini ber-props sumber = "ocr_penuh".

- Baris masuk graf: 43,168 (siap_pakai) dari 43,465 baris OCR; 297 baris perlu_dicek TIDAK masuk.
- Peraturan: 35; RS: 33 (23 RS baru di graf).
- Node baru: Layanan 13,264, Konsep 9,862, Dokumen 35, RS 23, KabKota 11.
- Relasi baru: MENETAPKAN_TARIF 43,168, MENARIFKAN 25,527, KATEGORI 23,126, ANGGOTA_KONSEP 13,242, DI_BAGIAN 11,555, BERLAKU_UNTUK 35, DI_WILAYAH 20, BAGIAN_DARI 11.
- Layanan: 22,864 layanan_kunci; 19,911 baris jatuh ke layanan yang
  sudah ada di graf v3 (nama sama dengan PDF teks).
- Konsep: kunci sama 22,494 baris, konsep baru OCR 17,479 baris, pasangan ejaan v1.2 2,985 baris, tanpa konsep 210 baris.
  - "kunci sama": kunci konsep nama baku v1.2 yang sama persis dengan dataset utama (bisa dibandingkan dengan RS di PDF
    teks).
  - "pasangan ejaan v1.2": sama persis setelah sisa OCR dibuang dari kunci (rp, angka lepas, huruf berulang, satu huruf
    penanda daftar di awal), atau beda ejaan/spasi/vokal menurut aturan gabung_ejaan.sama (dengan penjaga); satu-satunya
    konsep kandidat, dan tidak bentrok di halaman yang sama.
  - "konsep baru OCR": kunci yang belum ada di nama baku; digabung antar-dokumen OCR bila kuncinya sama atau sepasang
    ejaan (KOCR*, otomatis, belum divalidasi).
- Konsep yang kini punya harga dari RS OCR DAN RS PDF teks: 9,544. Terbanyak: EKG (27 RS OCR + 193 RS PDF teks), Protein Total (21 RS OCR + 193 RS PDF teks), SGOT (20 RS OCR + 201 RS PDF teks), Albumin (20 RS OCR + 178 RS PDF teks), SGPT (19 RS OCR + 196 RS PDF teks), Insisi Abses (19 RS OCR + 118 RS PDF teks).
- MENARIFKAN dari OCR dipisah dari MENARIFKAN graf v3 (peraturan berbeda); bedakan dengan props sumber.
- Catatan: props ringkasan node lama (n_rs, n_baris pada Konsep/Layanan graf v3) tidak dihitung ulang.
