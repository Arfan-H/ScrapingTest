# Lapisan OCR untuk graf v3 (pilot/src/bangun_graf_v3_ocr.py)

Baris siap_pakai dataset tambahan OCR dan nama pemeriksaan pendek dari PDF teks (`pilot/out/nama_pendek/`) dimasukkan ke graf sebagai
lapisan TAMBAHAN. Gabungkan dengan `muat_graf_v3_ocr()` di pilot/src/bangun_graf_v3_ocr.py. Props sumber: "ocr_penuh" atau "nama_pendek".

- Nama pendek: 1,204 baris, 201 peraturan, 167 RS, 39 konsep.
- Baris masuk graf: 44,372 (siap_pakai) dari 44,794 baris kedua sumber; 422 baris perlu_dicek TIDAK masuk.
- Peraturan: 236; RS: 196 (23 RS baru di graf).
- Node baru: Layanan 13,093, Konsep 10,056, Dokumen 35, RS 23, KabKota 11, Paket 6.
- Relasi baru: MENETAPKAN_TARIF 44,372, MENARIFKAN 26,586, KATEGORI 23,149, ANGGOTA_KONSEP 13,129, DI_BAGIAN 11,460, HARGA_PAKET 632, BERLAKU_UNTUK 35, DI_WILAYAH 20, TERDIRI_DARI 15, BAGIAN_DARI 11, ADALAH_PAKET 6.
- Layanan: 22,894 layanan_kunci; 21,030 baris jatuh ke layanan yang
  sudah ada di graf v3 (nama sama dengan PDF teks).
- Konsep: kunci sama 24,501 baris, konsep baru OCR 17,578 baris, pasangan ejaan 2,293 baris.
  - "kunci sama": kunci konsep nama baku v1.4 yang sama persis dengan dataset utama (bisa dibandingkan dengan RS di PDF
    teks).
  - "pasangan ejaan": beda ejaan/spasi/vokal menurut aturan gabung_ejaan.sama (dengan penjaga). Angka, angka Romawi,
    batas ukuran (< dan >), serta kata "tidak/tanpa" harus sama ("1 posisi" tidak disatukan dengan "2 posisi"); hanya satu konsep
    kandidat, dan tidak bentrok di halaman yang sama. Pengecualian tangan: `pilot/config/pasangan_konsep_ocr.csv`.
  - "konsep baru OCR": kunci yang belum ada di nama baku; digabung antar-dokumen OCR bila kuncinya sama atau sepasang
    ejaan (KOCR*, otomatis, belum divalidasi).
- Paket lab (aturan `pilot/src/paket.py`): 632 harga gabungan, 119 RS scan;
  6 susunan paket baru dari buku scan (GAS DARAH + Elektrolit; Cholesterol Total + Trigliserida; Hemoglobin + Leukosit + LED + Diff Count; Hemoglobin + Hematokrit + Trombosit; Glukosa Puasa + Glukosa 2 Jam PP; Bleeding time (BT) + Clotting time (CT)).
- Konsep yang punya harga dari lapisan ini DAN dari graf v3: 9,590. Terbanyak: T3 (96 RS lapisan ini + 4 RS graf v3), T4 (95 RS lapisan ini + 6 RS graf v3), FT4 (73 RS lapisan ini + 7 RS graf v3), CD4 (58 RS lapisan ini + 6 RS graf v3), CA 125 (57 RS lapisan ini + 5 RS graf v3), CA 15-3 (55 RS lapisan ini + 4 RS graf v3).
- MENARIFKAN dari OCR dipisah dari MENARIFKAN graf v3 (peraturan berbeda); bedakan dengan props sumber.
- Catatan: props ringkasan node lama (n_rs, n_baris pada Konsep/Layanan graf v3) tidak dihitung ulang.
