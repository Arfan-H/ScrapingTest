# Lapisan OCR untuk graf v3 (pilot/src/bangun_graf_v3_ocr.py)

Baris siap_pakai dataset tambahan OCR dimasukkan ke graf sebagai lapisan TAMBAHAN; graf v3 tidak diubah. Gabungkan dengan
`muat_graf_v3_ocr()` di pilot/src/bangun_graf_v3_ocr.py. Semua node dan relasi lapisan ini ber-props sumber = "ocr_penuh".

- Baris masuk graf: 43,168 (siap_pakai) dari 43,465 baris OCR; 297 baris perlu_dicek TIDAK masuk.
- Peraturan: 35; RS: 33 (23 RS baru di graf).
- Node baru: Layanan 13,232, Konsep 10,086, Dokumen 35, RS 23, KabKota 11, Paket 6.
- Relasi baru: MENETAPKAN_TARIF 43,168, MENARIFKAN 25,844, KATEGORI 23,318, ANGGOTA_KONSEP 13,273, DI_BAGIAN 11,531, HARGA_PAKET 629, BERLAKU_UNTUK 35, DI_WILAYAH 20, TERDIRI_DARI 15, BAGIAN_DARI 11, ADALAH_PAKET 6.
- Layanan: 22,839 layanan_kunci; 19,933 baris jatuh ke layanan yang
  sudah ada di graf v3 (nama sama dengan PDF teks).
- Konsep: kunci sama 22,496 baris, konsep baru OCR 17,672 baris, pasangan ejaan v1.2 3,000 baris.
  - "kunci sama": kunci konsep nama baku v1.2 yang sama persis dengan dataset utama (bisa dibandingkan dengan RS di PDF
    teks).
  - "pasangan ejaan v1.2": beda ejaan/spasi/vokal menurut aturan gabung_ejaan.sama (dengan penjaga). Angka, angka Romawi,
    tanda < dan >, serta kata "tidak/tanpa" harus sama ("1 posisi" tidak disatukan dengan "2 posisi"); hanya satu konsep
    kandidat, dan tidak bentrok di halaman yang sama. Pengecualian tangan: `pilot/config/pasangan_konsep_ocr.csv`.
  - "konsep baru OCR": kunci yang belum ada di nama baku; digabung antar-dokumen OCR bila kuncinya sama atau sepasang
    ejaan (KOCR*, otomatis, belum divalidasi).
- Paket lab (aturan `pilot/src/paket.py`): 629 harga gabungan, 22 RS scan;
  6 susunan paket baru dari buku scan (GAS DARAH + Elektrolit; Cholesterol Total + Trigliserida; Hemoglobin + Leukosit + LED + Diff Count; Hemoglobin + Hematokrit + Trombosit; Glukosa Puasa + Glukosa 2 Jam PP; Bleeding time (BT) + Clotting time (CT)).
- Konsep yang kini punya harga dari RS OCR DAN RS PDF teks: 9,550. Terbanyak: EKG (27 RS OCR + 193 RS PDF teks), Protein Total (21 RS OCR + 193 RS PDF teks), SGOT (20 RS OCR + 201 RS PDF teks), Albumin (20 RS OCR + 178 RS PDF teks), SGPT (19 RS OCR + 196 RS PDF teks), Insisi Abses (19 RS OCR + 118 RS PDF teks).
- MENARIFKAN dari OCR dipisah dari MENARIFKAN graf v3 (peraturan berbeda); bedakan dengan props sumber.
- Catatan: props ringkasan node lama (n_rs, n_baris pada Konsep/Layanan graf v3) tidak dihitung ulang.
