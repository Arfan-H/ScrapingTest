# Penjelajah graf tarif (graf v3)

Tampilan untuk memeriksa apakah knowledge graph v3 sudah benar. Isinya:

- daftar konsep nama baku, dengan antrean cek yang mengurutkan konsep paling mencurigakan di atas;
- kartu konsep berisi nama anggota beserta asal penggabungannya;
- **graf lingkungan** (node dan relasi): konsep di tengah, nama anggota (node Layanan) di cincin dalam, RS yang
  menarifkan di cincin luar menurut nama yang dipakai, kode di kiri, konsep mirip yang tidak digabung di kanan. Node bisa
  diklik untuk menyaring baris tarif atau membuka konsep lain;
- **sidik harga**, yaitu harga tiap RS per nama anggota pada satu sumbu logaritmik;
- tabel RS dan harga, baris tarif dengan teks baris PDF dan tautan ke halaman PDF BPK, tautan kode ICD-9-CM/LOINC, dan pasangan mirip yang tidak digabung;
- kolom **Rincian komponen** di Baris tarif (jasa sarana, jasa pelayanan, BHP, ...). Diturunkan dari teks baris PDF
  bila jumlahnya persis sama dengan harga total (`pilot/out/komponen_turunan/`);
- tab **Paket**, dari lapisan paket graf v3. Muncul pada konsep paket ("SGOT, SGPT") dan pada tes penyusunnya. Isinya
  harga gabungan per RS: harga paket di PDF apa adanya, atau jumlah harga item terpisah lengkap dengan rinciannya.
  - Baris "mirip harga satu item" diberi tafsiran kedua (harga x jumlah tes), karena bisa berarti harga per tes.
  - Di graf lingkungan, isi paket atau paket yang memuat tes itu tampil sebagai node belah ketupat di kiri.
- **filter tahun dokumen**: dropdown berisi kotak centang per tahun (Pilih semua / Hapus semua, jumlah RS per tahun
  untuk konsep yang dibuka). Berlaku untuk angka ringkasan, graf lingkungan, sidik harga, RS dan harga (dengan kolom
  Tahun), baris tarif, dan paket. Pilihan tahun tetap saat pindah konsep. Daftar konsep di kiri tetap menghitung semua
  tahun;
- label kelas/kolom turunan: baris yang di dataset berlabel "kolom k/n (judul tak terbaca)" memakai label dari
  `pilot/out/label_kolom_turunan/` bila judul kolomnya terbaca di PDF. Asal labelnya ditulis di kolom "Rincian dan
  catatan".
- penilaian **benar / salah gabung / ragu** per konsep dan per anggota.

## Cakupan (sengaja dibatasi)
- Hanya **dokumen pengembangan** (`pilot/eval/gold/dokumen_dikecualikan.csv`): 185 dokumen, 149 RS, 321.953 baris.
  Dokumen gold set ekstraksi v3 dan pool cadangan tidak ditampilkan, supaya evaluasi berikutnya tetap bersih.
- 408 nama yang muncul di `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx` disembunyikan, supaya penilaian pasangan
  tetap buta.
- Teks baris PDF disertakan untuk konsep di 2 RS atau lebih dan untuk baris bertanda.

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
- dilepas penjaga.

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
python -I pilot/src/buat_data_penjelajah.py        # menulis pilot/penjelajah/data/ (sekitar 55 MB, tidak di-commit)
cd pilot/penjelajah && python -m http.server 8000  # lalu buka http://localhost:8000/
```
Data dibaca dengan `fetch`, jadi halaman harus dibuka lewat server, bukan langsung sebagai berkas.

Tampilan dibuat dengan Hallmark (tema Console, layar aplikasi). Pemeriksaan sloplint `--scope app --render`:
0 FAIL, 0 WARN, 1 temuan dismissed dengan alasan tercatat di `app.css`.
