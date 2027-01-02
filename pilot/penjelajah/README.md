# Penjelajah graf tarif (graf v3)

Tampilan untuk memeriksa apakah knowledge graph v3 sudah benar. Isinya:

- daftar konsep nama baku, dengan antrean cek yang mengurutkan konsep paling mencurigakan di atas;
- kartu konsep berisi nama anggota beserta asal penggabungannya;
- **graf lingkungan** (node dan relasi): konsep di tengah, nama anggota (node Layanan) di cincin dalam, RS yang
  menarifkan di cincin luar menurut nama yang dipakai, kode di kiri. Di kanan ada **Batas lain** (layanan yang sama dengan
  batas ukuran lain) dan konsep mirip yang tidak digabung. Node bisa diklik untuk menyaring baris tarif atau membuka konsep lain;
- **batas ukuran dipisah**: di halaman ringkasan ada tabel pasangan "di bawah batas" dan "di atas batas" yang sampai nama baku
  v1.2 tercampur dalam satu konsep, dengan jumlah RS dan median harganya. Di kartu konsep, pasangannya tertulis di bawah nama;
- **sidik harga**, yaitu harga tiap RS per nama anggota pada satu sumbu logaritmik;
- tabel RS dan harga, baris tarif dengan teks baris PDF dan tautan ke halaman PDF BPK, tautan kode ICD-9-CM/LOINC, dan pasangan mirip yang tidak digabung;
- kolom **Rincian** di Baris tarif (jasa sarana, jasa pelayanan, BHP, ...). Diturunkan dari teks baris PDF
  bila jumlahnya persis sama dengan harga total (`pilot/out/komponen_turunan/`);
- tab **Paket**, dari lapisan paket graf v3. Muncul pada konsep paket ("SGOT, SGPT") dan pada tes penyusunnya. Isinya
  harga gabungan per RS: harga paket di PDF apa adanya, atau jumlah harga item terpisah lengkap dengan rinciannya.
  - Baris "mirip harga satu item" diberi tafsiran kedua (harga x jumlah tes), karena bisa berarti harga per tes.
  - Di graf lingkungan, isi paket atau paket yang memuat tes itu tampil sebagai node belah ketupat di kiri.
- **filter tahun dokumen**: dropdown berisi kotak centang per tahun (Pilih semua / Hapus semua, jumlah RS per tahun
  untuk konsep yang dibuka). Berlaku untuk angka ringkasan, graf lingkungan, sidik harga, RS dan harga (dengan kolom
  Tahun), baris tarif, dan paket. Pilihan tahun tetap saat pindah konsep. Daftar konsep di kiri tetap menghitung semua
  tahun;
- **filter sumber**: Semua sumber, PDF teks, atau PDF scan, dengan jumlah RS tiap sumber untuk konsep yang dibuka;
- label kelas/kolom turunan: baris yang di dataset berlabel "kolom k/n (judul tak terbaca)" memakai label dari
  `pilot/out/label_kolom_turunan/` bila judul kolomnya terbaca di PDF. Asal labelnya ditulis di kolom Rincian;
- penilaian **benar / salah gabung / ragu** per konsep dan per anggota.

## RS dan harga dari PDF scan
Buku tarif yang berupa scan (dataset tambahan OCR, `pilot/out/dataset_tambahan_ocr/`) ikut tampil lewat lapisan
`pilot/out/graf_v3_ocr/`.

- **Hanya baris yang yakin.** Yang dimuat hanya kelompok `siap_pakai`, yaitu baris yang angkanya punya bukti kedua (dibaca
  sama oleh mesin lain, komponennya berjumlah sama dengan total, atau dibaca langsung dari gambar). 297 baris `perlu_dicek`
  tidak dimuat. Skrip berhenti bila ada baris tanpa bukti yang dikenal.
- Isinya 42.940 baris dari 35 peraturan dan 33 RS; 29 RS di antaranya belum ada di penjelajah sebelumnya. Daftarnya ada di
  halaman ringkasan ("35 buku tarif scan yang dimuat").
- 228 baris scan tidak tampil karena namanya ada di lembar gold pasangan.
- Tandanya: titik berongga di graf lingkungan dan sidik harga, label "scan" di tabel, dan bukti angkanya di bawah teks baris.
  Kotak centang "Ada harga dari PDF scan" menyaring daftar konsep.
- Harga scan yang jauh dari RS lain (pencilan) sudah dicocokkan satu per satu dengan gambar dan diberi label "sesuai
  gambar". Daftarnya `pilot/config/pencilan_scan_dicek.csv`. Pencilan baru yang belum ada di daftar itu dicetak saat data dibuat.
- Nama scan yang belum ada di nama baku menjadi konsep baru (id `KOCR...`), otomatis dan belum divalidasi.

## Nama pemeriksaan pendek dan kode item
- Parser PDF teks membuang nama yang hurufnya kurang dari tiga, jadi T3, T4, FT4, CD4, CA 125, LH, dan sejenisnya dulu hilang. Sekarang
  diambil kembali (`pilot/src/ambil_nama_pendek.py` -> `pilot/out/nama_pendek/`) dengan daftar putih dan syarat tabel. Hanya harga yang
  pasti yang dimuat. Jenjang pendidikan (S1-S3, D3) dan singkatan yang artinya tidak pasti tidak ikut.
- Kode item buku tarif dilepas dari nama, dan baris yang isinya kode saja tidak dimuat (`eksperimen/nama_baku/README.md`, v1.4).

## Cakupan (sengaja dibatasi)
- Dari PDF teks hanya **dokumen pengembangan** (`pilot/eval/gold/dokumen_dikecualikan.csv`): 185 dokumen, 149 RS, 321.953
  baris. Dokumen gold set ekstraksi v3 dan pool cadangan tidak ditampilkan, supaya evaluasi berikutnya tetap bersih. Buku
  scan berada di luar pembagian itu.
- 408 nama yang muncul di `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx` disembunyikan, supaya penilaian pasangan
  tetap buta.
- Teks baris PDF disertakan untuk konsep di 2 RS atau lebih, untuk baris bertanda, dan untuk semua baris scan.

## Tanda galat otomatis
Tanda dihitung skrip, bukan orang, dan hanya menunjukkan tempat yang perlu dicek:
- harga pencilan: lebih dari 10 kali, atau kurang dari sepersepuluh, median RS lain di kelas yang sama;
- harga tak cocok teks;
- kata pembeda: bahan, sewa, baca, jasa, alat, pemakaian, dan sejenisnya;
- ejaan jauh: kemiripan huruf di bawah 0,5;
- harga sangat lebar: p90/p10 lebih dari 10;
- kode ganda;
- kode bukan edisi 2010;
- gabung ejaan;
- dilepas penjaga;
- batas ukuran dipisah (informasi).

Tanda "tabrakan" (dua nama dari satu dokumen dalam satu konsep) tidak dipakai, karena model bintang sudah
melarangnya, sehingga nilainya selalu nol.

## Penilaian
- Di halaman artefak claude.ai, penilaian tersimpan di database artefak (koleksi `tinjauan`), sehingga Claude bisa
  membacanya.
- Bila database tidak tersedia, penilaian tersimpan di peramban saja.
- Tombol **Salin penilaian (CSV)** menyalin semuanya. Kolomnya: jenis, konsep_id, nama_konsep, kunci, nilai, catatan,
  waktu.

## Membuat ulang dan membuka secara lokal
```bash
python -I eksperimen/nama_baku/gabung_ejaan.py     # konsep nama baku, bila aturannya berubah (lalu dua baris berikut)
python -I pilot/src/turunkan_kelas_dari_nama.py && python -I pilot/src/bangun_graf_v3.py
python -I pilot/src/ambil_nama_pendek.py            # nama pendek (tambah --ekstrak untuk membaca ulang 514 PDF, sekitar 15 menit)
python -I pilot/src/bangun_graf_v3_ocr.py          # lapisan scan dan nama pendek, bila datasetnya atau graf v3 berubah
python -I pilot/src/buat_data_penjelajah.py        # menulis pilot/penjelajah/data/ (sekitar 67 MB, tidak di-commit)
cd pilot/penjelajah && python -m http.server 8000  # lalu buka http://localhost:8000/
```
Data dibaca dengan `fetch`, jadi halaman harus dibuka lewat server, bukan langsung sebagai berkas. Untuk menulis ke folder
lain atau membuktikan bahwa data PDF teks tidak berubah: `--keluar FOLDER` dan `--tanpa-scan`.

Tampilan dibuat dengan Hallmark (tema Console, layar aplikasi). Pemeriksaan sloplint `--scope app --render`:
0 FAIL, 0 WARN, 1 temuan dismissed dengan alasan tercatat di `app.css`.
