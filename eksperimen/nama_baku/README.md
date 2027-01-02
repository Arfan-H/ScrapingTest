# Eksperimen: nama baku per layanan + tautan antar-RS (model bintang, dua lapis)

Rencana yang disetujui Arfan (2026-12-16): satu nama baku per layanan yang menyambung nama-nama layanan di semua RS.
**Terpisah dari proyek utama**: hanya membaca `pilot/out/dataset_v2/` dan `pilot/out/pemetaan/v2/`; parser beku,
`tarif.csv.gz`, dan gold set ekstraksi v3 tidak diubah.

## Cara kerja
1. **Normalisasi berkonteks** (`normalisasi.py`). Parser lama (`pilot/src/normalize.py`, tabel `ABBR`) mengekspansi
   singkatan tanpa konteks. Di sini: SC di baris injeksi -> subkutan (173 baris; dulu "sectio caesarea"), "DC shock"
   tidak lagi jadi "dower kateter shock" (355 baris). Total 748 baris / 162 RS berubah, 215 berganti kategori.
2. **Lapis konsep vs lapis varian.** Penanda cito/elektif/luar jam/WNA/eksekutif dilepas dari nama konsep dan disimpan
   sebagai atribut; kata berulang dirapatkan; nama radiologi tanpa modalitas di bagian CT/MRI/USG diberi modalitasnya;
   1.162 nama generik (kecil/sedang/besar, dokter umum, visite, ...) digabung bagiannya dan tidak ditempel lintas bagian.
3. **Kandidat**: 10 tetangga embedding e5 (nama + kamus v3), semua kategori (blok lunak).
4. **Skor** = 0,6 x e5 + 0,4 x TF-IDF huruf; penalti kategori beda / harga relatif sangat beda; bonus LOINC kuat sama.
   **Penjaga** (tolak): angka beda, kata kontras (HDL/LDL, GTT/Gamma GT, Sedang/Sederhana, ...), kata satu sisi
   (aff/pasang, kesulitan, kanan/kiri, ...), analit/spesimen satu sisi (IgG/IgM, Na/K/Cl/Ca/Mg, urine/serum), dan
   muncul bersama di dokumen yang sama dengan pusat atau anggota konsep.
5. **Model bintang**: kunci diproses dari yang dipakai paling banyak RS; menempel ke pusat terbaik bila skor >= 0,90;
   tidak pernah ke anggota (tanpa rantai); selain itu menjadi konsep sendiri ("tidak ada padanan").
6. **Nama baku** = anggota dengan RS terbanyak dan kata paling bersih; `nama_tampil` = bentuk asli tersering.
7. **Tautan kode** bertipe per konsep: LOINC exact/related, ICD-9-CM broader/exact/related + modifier. Tidak dipakai
   untuk menggabungkan nama.

Bobot dan ambang **sementara**; dikalibrasi dengan `out/gold_pasangan_v1.xlsx`.

## Hasil (semua 479.733 baris)
| acuan | cakupan baris (id di >= 2 RS) | median per RS | tabrakan >= 2 nama dalam dokumen |
|---|---|---|---|
| nama_norm_v2 saja | 41,6% | 42,2% | 0 |
| **konsep model bintang** | **49,9%** | **52,7%** | 0,2% (dari penanda varian yang dilepas; 89% beda harga) |
| konsep + kelas + komponen + penanda varian | 37,6% | 43,6% | 0,1% |

161.016 konsep dari 180.056 kunci; 25.149 konsep dipakai >= 2 RS; konsep terbesar 13 kunci (bandingkan: rantai
sinonim menelan 92.856 entri). Angka cakupan adalah batas atas sampai ketepatan diukur dengan gold set pasangan.

## File
| file | isi |
|---|---|
| `normalisasi.py`, `bangun_nama_baku.py` | langkah 1-7 dan ukuran |
| `uji_penjaga.py` | 39 uji unit penjaga, lapis varian, normalisasi |
| `buat_gold_pasangan.py` | lembar gold pasangan v1 |
| `out/konsep.csv.gz` | konsep: nama baku, nama tampil, kategori, generik, n_rs, alias |
| `out/anggota.csv.gz` | kunci -> konsep, pusat, skor tempel |
| `out/varian.csv.gz` | baris tarif -> konsep + atribut varian (kelas, komponen, penanda, jenis rawat, satuan, BHP, harga) |
| `out/tautan_kode.csv.gz` | konsep -> LOINC/ICD-9-CM, relasi, skor, modifier |
| `out/ditolak_penjaga.csv.gz`, `out/di_bawah_ambang.csv.gz` | kandidat yang ditolak / di bawah ambang |
| `out/daftar_generik_untuk_ditinjau.csv` | 1.162 nama generik (perlu ditinjau Arfan) |
| `out/gold_pasangan_v1.xlsx` | 200 pasangan untuk dinilai (buta); manifest terpisah jangan dibuka penilai |
| `out/LAPORAN.md`, `out/pengukuran.csv` | laporan dan angka |

## Menjalankan
```
E5_DIR=<folder model e5-small> python -I eksperimen/nama_baku/bangun_nama_baku.py <folder cache embedding>
python -I eksperimen/nama_baku/buat_gold_pasangan.py
python -I eksperimen/nama_baku/uji_penjaga.py
```

## Menunggu
- Penilaian `gold_pasangan_v1.xlsx` (presisi per pita skor, recall dari strata di bawah ambang, ketepatan penjaga).
  Pasangan diambil dari dokumen pengembangan, jadi set ini untuk kalibrasi (dev); set uji terpisah perlu sumber lain.
- Tinjauan daftar nama generik.
- KPTL lengkap dan lampiran terminologi SATUSEHAT (sumber nama Indonesia dan bukti pendukung).
- Langkah 9 rencana: parser menyimpan konteks tabel (RS dalam peraturan multi-RS, kelas RS, periode, jam) dan butir
  induk - setelah gold set ekstraksi dinilai.

## v1.1: gabung varian ejaan (`gabung_ejaan.py` -> `out_v2/`)
Konsep v1 yang terpecah hanya karena ejaan (electro/elektro, ct-scan/ct scan, reticulosit/retikulosit, "albumin" vs
"albumin tindakan") digabung lewat kunci ejaan (normalisasi fonetik per kata + urutan kata diabaikan, atau tanpa spasi).
Penggabungan tetap lewat penjaga (angka, kata kontras, kata satu sisi, analit) dan aturan "tidak muncul bersama di satu
dokumen". `out/` (v1) tidak diubah karena gold_pasangan_v1 merujuk v1. Sebelum digabung, anggota v1 yang ditolak penjaga
terbaru terhadap pusatnya dilepas (`out_v2/lepas_penjaga.csv`; setelah 'lat' diseragamkan menjadi 'lateral': 108 anggota,
mis. "femur ap" kini terpisah dari "femur ap lat"). Hasil awal: 161.016 -> 155.032 konsep; cakupan 49,9% -> 52,2%
(median per RS 52,7% -> 56,5%); tabrakan tetap 0,2%. Ketepatan belum diukur: nilai
`out_v2/sampel_tinjau_gabung_ejaan.csv` (60 pasangan, dokumen pengembangan).

## Penjaga: 'lat' -> 'lateral' (2026-12-24)
`seragam()` kini mengubah 'lat' menjadi 'lateral' kecuali dalam konteks lain yang ditemukan di data (latihan di rehab
medik, latissimus pada flap, 'alat' terpotong OCR). Nama baku v1 dibangun SEBELUM perubahan ini (tidak dibangun ulang).
Uji unit: 46 kasus, semua lolos.

## v1.2: gabung konsep yang terpecah (`gabung_ejaan.py` -> `out_v2/`, 2026-12-30)
Aturan tambahan (uji: `uji_gabung.py`, 64 kasus; penjaga: `uji_penjaga.py`):
- **Daftar ganda**: dua nama yang muncul di dokumen yang sama tidak lagi otomatis ditolak. Penolakan hanya bila keduanya
  di halaman yang sama tanpa harga yang sama, di >= 30% dokumen bersama. Contoh: "SGPT" hlm. 34 dan "Pemeriksaan SGPT"
  hlm. 25, keduanya Rp 42.000.
- **Ejaan**: -cti/-ctie/-ctio/-ction -> -ksi (sectie = sectio = section = seksio), -gram -> -grafi, tio -> sio;
  satu huruf vokal beda pada kata >= 7 huruf (caesaria = caesarea). keloid != koloid dan ilium != ileum tetap terpisah.
- **Kata pengisi dan awalan kategori** dibuang: operasi, pelayanan, laboratorium, lab, kimia klinik, kimia darah,
  fungsi/faal hati, dan lainnya.
- **Kepanjangan singkatan** dibuang: "SGPT (Serum Glutamic Pyruvic Transaminase)" -> SGPT.
- **Penjaga**: tindakan tambahan (MOW, tubektomi, sterilisasi, histerektomi, miomektomi, kistektomi, apendektomi) di satu
  sisi berarti layanan gabungan lain. Akibatnya "SC + MOW" dilepas dari konsep SC.
- **Angka Romawi** tidak lagi dirapatkan (iii tidak menjadi i).

- **Kode dan angka sisa parser** dibuang dari nama inti (`buang_kode`), dan juga dari nama tampil dan nama baku:
  - penomoran di awal ("1 4 .1 4 2 40 prosedur ...", "a.", "iv.");
  - kode bertitik ("lb.lak.008", "gm.68");
  - kode kasus ("j-4-16-iii");
  - kode huruf+angka di tepi ("notht15");
  - kode akhir ("lab-46", "fis-11");
  - harga di akhir ("215 000", "26-500", "247.00 0 r p").

  Angka yang bermakna tetap: 2 jam, 5 cm, 64 slice, B12, NS1, HbA1c. Data asli tidak diubah. Aturan "tanpa spasi" tidak
  berlaku bila angkanya beda ("aff hecting 1-5" bukan ">15"), dan awalan kategori tidak dibuang bila sisanya kata umum
  ("hematologi rutin" tetap utuh).

Hasil: 143.841 konsep; cakupan antar-RS 55,5% (v1: 49,9%), median per RS 58,9%. Contoh: SGPT 194 RS (37 nama), EKG
193 RS, Sectio Caesaria 40 RS, Vena Seksi 124 RS.

Catatan: "tabrakan" (dua nama berbeda dalam satu konsep di satu dokumen) naik ke 1,5%, karena daftar ganda di tabel lain
kini sengaja digabung. `sampel_tinjau_gabung_ejaan.csv` dibuat ulang: 60 pasangan, 12 per aturan.

## v1.3: batas ukuran dipisah (`batas_ukuran.py`, `gabung_ejaan.py` -> `out_v2/`, 2027-01-02)
Sampai v1.2, "Angkat jahitan < 10" dan "Angkat jahitan > 10" bisa berada dalam satu konsep, padahal layanan dan tarifnya
berbeda. Penyebabnya dua: tanda < dan > dibuang saat nama dibandingkan, dan ≤ ≥ sudah hilang sejak nama dinormalkan.

- **Batas dibaca dari nama asli** (`batas_ukuran.py`; uji: `uji_batas.py`, 83 kasus): <, >, ≤, ≥, "kurang dari", "lebih dari",
  "di atas", "di bawah", "maksimal", "minimal", "s/d 5", "atau lebih", dan bacaan OCR « ».
  - Rentang ("> 5 - 10") bukan batas. Tanda tanpa angka di tengah kata ("An<>kat") dianggap derau.
  - "<" dan "≤" dianggap searah, karena RS menulis tingkat yang sama dengan dua cara.
  - Untuk layanan jahitan, "> 10 cm" bukan "> 10 jahitan".
- **Tanda yang hilang dipulihkan**: 398 baris diberi kunci baru dengan < atau >.
- **Konsep dengan batas berbeda tidak pernah digabung.** Nama tanpa tanda juga berdiri sendiri: "Amputasi 1 jari" bukan
  "Amputasi > 1 jari", dan tanda yang hilang di PDF tidak ditebak.
- Pecahan dengan RS terbanyak memakai id lama; yang lain mendapat id `<konsep>-T<n>`. Daftarnya `out_v2/pisah_batas.csv`, dan
  kolom `batas` ada di `anggota_v2.csv.gz`.

Hasil: 205 konsep (1.977 baris) dipisah menjadi 421; 97 di antaranya berisi batas yang berlawanan. Konsep menjadi 144.011, dan
cakupan antar-RS tetap 55,5%. Skrip menghitung ulang v1.2 sebagai pembanding dan berhenti bila ada konsep berbatas seragam
yang ikut pecah, atau bila masih ada konsep yang mencampur batas.

Pemeriksaan harga: di dokumen, RS, dan kelas yang sama (158 perbandingan), ukuran di atas batas lebih mahal pada 143, sama pada
13, dan lebih murah pada 2. Keduanya memang tercetak begitu di PDF.

## v1.4: kode item dibuang, pemeriksaan bernama pendek disatukan (2027-01-02)
- **Kode item dilepas dari nama.** Beberapa buku tarif menulis nomor item di kolom nama ("PPMPK90 Kreatinin", "LAB 12 G6PD", "OKl.06
  APPENDECTOMI"). Awalannya didaftar di `pilot/config/awalan_kode_item.txt`: dipakai >= 5 nomor di satu dokumen dan bukan bagian nama
  layanan ("Paket 1", "Zona 2", "CD 4", dan "Level 1" bukan kode). Kode dan penomoran dilepas dari kunci, jadi barisnya masuk ke konsep
  layanannya. Satu angka atau huruf di depan ("2 sisi", "H. Pylori") dan rentang ("1-30 kuisioner") dibiarkan.
- **Baris yang isinya kode saja tidak punya konsep** (216 baris: "NOJW04 200.000", "P-8-07-II"). Di PDF-nya memang tidak ada nama.
  Daftarnya `out_v2/kode_item_dibuang.csv`.
- Bila dua nama berkode di satu halaman menjadi sama padahal harganya berbeda, kodenya dipertahankan (309 baris).
- **Pemeriksaan bernama pendek satu kunci**: "T4 Tindakan", "LAB 97 T4", dan "Pemeriksaan T4" menjadi "t4 | laboratorium", sama dengan "T4"
  dari `pilot/out/nama_pendek/` dan dari buku scan.
- nama_asli, harga, dan dataset v2 tidak diubah.
