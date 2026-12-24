# LLM kecil (MiniMind) untuk normalisasi nama layanan RS — HASIL AWAL

**Label: AWAL, label silver.** Acuan "benar" adalah `nama_baku`/`kategori` dari eksperimen `eksperimen/nama_baku`
(model bintang, bobot dan ambang sementara, kategori heuristik). Angka di bawah mengukur seberapa baik model meniru
acuan itu pada RS yang tidak pernah dilihat, **bukan** ketepatan sebenarnya. Ketepatan sebenarnya menunggu penilaian
`eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.

## Ringkasan
- Model MiniMind 6,7 juta parameter dilatih **dari nol** di CPU (4 core, tanpa GPU): tokenizer BPE sendiri, pretrain
  51 menit pada nama layanan + judul bagian, SFT 96 menit untuk tugas normalisasi.
- Pada **34 RS uji** (64 dokumen, 23.523 nama unik), nama baku tepat **84,4%** untuk LLM, dibanding **37,5%** untuk
  baseline TF-IDF nearest neighbour.
  - Sebagian besar selisih itu muncul karena 59% nama uji adalah **konsep baru**. Untuk konsep baru, TF-IDF NN
    tidak mungkin benar (batas atasnya 1%).
  - Pembanding yang adil adalah gabungan tanpa LLM: TF-IDF bila skor ≥ 0,91, selain itu normalisasi aturan.
    Baseline itu mencapai **77,0%**, sehingga keunggulan LLM yang jujur adalah **+7,3 poin** (IK95% bootstrap per
    RS: 4,3–12,4). LLM unggul di 31 dari 34 RS.
- Pada konsep yang **sudah dikenal**, TF-IDF NN justru lebih baik: nama baku 89,5% vs 83,9%, kategori 95,1% vs
  87,7%. LLM kadang salah menyalin teks OCR yang rusak.
- **Perluasan singkatan** berkonteks:
  - Pada baris uji bersingkatan (n=717), medan singkatan benar 96,8% (TF-IDF 84,0%).
  - Pada subset SC/DC (n=40), benar 92,5% (TF-IDF 80,0%).
  - Probe buatan: LLM 18/20 benar, TF-IDF 16/20, aturan regex 19/20.
  - LLM benar untuk `Pemberian obat SC` → subkutan, kasus yang dilewatkan regex `normalisasi.py`.
- **Terhadap nama baku v1.1** (gabung varian ejaan; label berubah pada 3,0% baris uji), tanpa melatih ulang:
  - LLM (dipetakan v1→v1.1) 83,1%, gabungan tanpa LLM 75,8%, TF-IDF NN 38,5%.
  - Keunggulan atas gabungan tanpa LLM tetap **+7,2 poin** (IK95% 4,3–11,7).
  - Pada konsep yang sudah dikenal, TF-IDF makin unggul: 87,7% vs 81,1%.
- **Label awal** untuk 200 pasangan gold: 89 Ya, 18 Tidak, 93 Tidak yakin. File-nya terpisah, dan lembar gold asli
  tidak diubah.

## Desain
| | nilai |
|---|---|
| RS total / latih / validasi / uji | 342 / 291 / 17 / 34 (acak, seed 20261224; `data/split_rs.csv`) |
| dokumen latih / val / uji | 411 / 25 / 64 (dokumen multi-RS ikut uji bila salah satu RS-nya uji) |
| pasangan SFT latih / val / uji | 246.053 (+14.498 ulangan baris bersingkatan) / 13.724 / 23.523 |
| korpus pretrain | 13.919 segmen (2,5 juta token), hanya RS latih |

**Pencegahan kebocoran**
- Pemisahan dilakukan **per RS**. Semua dokumen RS uji/validasi keluar dari tokenizer, pretrain, dan SFT.
- **200 pasangan gold** (`gold_pasangan_v1.xlsx`, 400 nama) dikeluarkan dari semua bagian: pretrain, SFT, val, dan
  uji. Baris dibuang bila nama asli, `nama_norm_v2`, atau kuncinya sama dengan salah satu nama gold. Totalnya
  3.019 baris dibuang.
- **Harga tidak dipakai.** Kolom `harga` dan `baris_mentah` tidak dibaca. Pola mirip harga yang tertempel OCR ke
  nama (mis. `21.510.000`, angka ≥ 5 digit) dihapus dari nama, judul, dan target (±0,4% baris).
- **Tidak dibuka**:
  - `*_manifest.csv`, `*_strata.csv`, `v3_*`;
  - demi kehati-hatian juga `pilot/eval/gold/gold_ekstraksi_v3*` dan `PRAREGISTRASI_gold_v3.md`.
  - Lembar gold hanya dibaca kolom nama/kategorinya.

**Data dan tugas**
- **Pretrain** (LM kausal): per dokumen/halaman, `## judul bagian` lalu daftar nama layanan apa adanya, diambil dari
  `pilot/out/dataset/tarif.csv.gz` dan `judul_bagian` di `pilot/out/dataset_v2/tarif_v2.csv.gz`.
- **SFT** (format ChatML MiniMind; loss hanya pada jawaban):
  ```
  user:      Normalisasi nama layanan RS.\nBagian: <judul_bagian>\nNama: <nama_asli>
  assistant: <nama_baku> | <kategori> | singkatan: <sc=subkutan; usg=ultrasonografi | ->
  ```
  - `nama_baku`/`kategori` diambil dari `eksperimen/nama_baku/out/{varian,konsep}.csv.gz`.
  - Medan `singkatan` dibuat dari tabel `ABBR` parser ditambah aturan konteks `normalisasi.py`:
    - SC di konteks injeksi → subkutan; di konteks kebidanan/operasi → sectio caesarea.
    - DC shock → defibrilasi; DC di konteks kateter → dower kateter.
  - Medan ini perlu karena acuan nama baku membiarkan "dc shock" apa adanya (tidak diperluas ke "defibrilasi").
  - Baris bersingkatan (~3%) diulang 3× di set latih.

**Model** (`model/model_minimind.py` dari repo MiniMind, tanpa diubah)
- Arsitektur: hidden 256, 6 lapis, 8 head (4 KV), vocab 6.400, embedding terikat; **6,66 M parameter**.
- Tokenizer: dilatih dengan `trainer/train_tokenizer.py` MiniMind (BPE byte-level, token khusus sama) pada korpus
  latih.
- Loop latih ditulis ulang ringkas untuk CPU, dengan padding dinamis dan batch per panjang. Trainer bawaan
  mengasumsikan CUDA/DDP dan padding penuh.
- Pretrain: 1.585 langkah (~5 epoch), loss val 8,0 → 2,79.
- SFT: 4.000 langkah (~2,5 epoch, AdamW lr 5e-4 kosinus), loss val 0,204 → 0,119.
- Inferensi greedy.

**Pembanding**
- **TF-IDF NN**: huruf 2–4-gram (`char_wb`) pada nama asli latih. Jawabannya nama baku/kategori/singkatan dari
  tetangga terdekat.
- **Aturan**: `nama_norm_v2` dari `normalisasi.py`. Acuan nama baku sendiri diturunkan dari aturan ini, jadi
  perbandingannya **sirkular**; angka ini hanya rujukan.
- **H-aturan** (tanpa LLM): TF-IDF NN bila skor ≥ τ, selain itu aturan.
- **H-LLM**: TF-IDF NN bila skor ≥ τ, selain itu LLM.
- τ = 0,91 dipilih di 6.000 nama RS validasi, bukan di uji.

## Hasil pada RS uji (nama baku tepat, %; acuan silver)
| metode | semua (n=23.523) | konsep sudah dikenal (9.725) | konsep baru (13.798) | kategori tepat |
|---|---:|---:|---:|---:|
| TF-IDF NN | 37,5 | **89,5** | 0,9 | 74,8 |
| aturan `normalisasi.py` (sirkular) | 74,1 | 73,0 | 74,9 | – |
| H-aturan (TF-IDF ≥ 0,91, selain itu aturan) | 77,0 | 84,1 | 72,0 | – |
| **LLM MiniMind** | **84,4** | 83,9 | **84,8** | **86,0** |
| H-LLM (TF-IDF ≥ 0,91, selain itu LLM) | 83,7 | 87,2 | 81,2 | – |

- Kemiripan huruf rata-rata dengan acuan: LLM 97,5; aturan 97,2; TF-IDF 80,4.
- Nama asli yang persis pernah muncul di latih (7.472): LLM 95,2 vs TF-IDF 96,9.
- Nama asli baru (16.051): LLM 79,4 vs TF-IDF 9,9.
- Kategori pada konsep baru: LLM 84,8 vs TF-IDF 60,5. Pada konsep dikenal: LLM 87,7 vs TF-IDF 95,1.
- Selisih nama baku tepat (poin persen; bootstrap 2.000×, unit = RS):

  | perbandingan | selisih | IK95% |
  |---|---:|---|
  | LLM − TF-IDF | +46,7 | 37,9 – 55,8 |
  | LLM − H-aturan | +7,3 | 4,3 – 12,4 |
  | LLM − H-LLM | +0,7 | −0,4 – 1,8 |

- Per RS: LLM > TF-IDF di 34/34 RS (median 86,7 vs 42,7); LLM > H-aturan di 31/34 RS.
- Hibrida H-LLM sedikit lebih baik di validasi (85,0 vs 84,2), tetapi tidak di uji. Ambang belum stabil.

### Evaluasi ulang terhadap nama baku v1.1 (`eksperimen/nama_baku/out_v2/`, `evaluasi_v11.py`)
v1.1 menggabungkan konsep v1 yang terpecah karena varian ejaan. Setiap konsep v1 dipetakan ke tepat satu konsep
v1.1, jadi baris uji yang sama (34 RS, 23.523 nama) cukup diberi label ulang.
- Nama baku acuan berubah pada **704 baris uji (3,0%)**.
- Porsi konsep uji yang sudah dikenal naik dari 41,3% ke 43,3%.

Varian metode:
- **LLM tidak dilatih ulang**; target latihnya tetap v1.
- **LLM dipetakan**: nama baku v1 hasil LLM diganti nama baku v1.1-nya, memakai kamus yang dibangun dari baris
  latih saja.
- **TF-IDF NN** mengambil label v1.1 dari tetangga latihnya.
- **Ambang hibrida** dipilih ulang di RS validasi; hasilnya tetap 0,91.

| metode | v1 semua | **v1.1 semua** | v1.1 konsep dikenal | v1.1 konsep baru | baris berubah (704): v1 → v1.1 |
|---|---:|---:|---:|---:|---:|
| TF-IDF NN | 37,5 | 38,5 | **87,7** | 0,9 | 39,2 → **65,8** |
| aturan `normalisasi.py` | 74,1 | 71,7 | 68,1 | 74,5 | 80,3 → 0,0 |
| H-aturan (tanpa LLM) | 77,0 | 75,8 | 81,0 | 71,8 | 79,4 → 36,2 |
| LLM (keluaran mentah) | 84,4 | 82,0 | 78,7 | 84,5 | 83,7 → 2,4 |
| **LLM dipetakan v1→v1.1** | – | **83,1** | 81,1 | 84,5 | – → 37,2 |
| H-LLM (TF-IDF ≥ 0,91, selain itu LLM dipetakan) | 83,7 | 82,5 | 84,3 | 81,1 | 83,5 → 41,1 |

- **Kesimpulan tidak berubah.**
  - LLM (dipetakan) − H-aturan = **+7,2 poin** (IK95% bootstrap per RS 4,3–11,7); LLM unggul di 31/34 RS.
  - LLM − TF-IDF NN = +44,5 poin (35,3–53,8).
  - LLM − H-LLM = +0,6 poin (−0,5–1,7): tidak berbeda nyata.
- **Pada konsep yang sudah dikenal, TF-IDF makin unggul** (87,7 vs 81,1).
  - TF-IDF tinggal mengambil label baru tetangganya, sehingga baris yang labelnya berubah justru naik (39 → 66%).
  - LLM menghasilkan bentuk ejaan yang dipelajarinya dari v1. Pemetaan dari kamus latih hanya memulihkan 37% baris
    yang berubah.
  - Aturan murni turun ke 0% di baris itu, karena v1.1 memang memilih ejaan lain sebagai nama baku.
- **Kategori v1.1:** LLM 85,6 vs TF-IDF 75,1. Pada konsep dikenal: 86,4 vs 94,3.
- **Metrik longgar "kunci konsep acuan"**: keluaran dianggap benar bila sama dengan nama baku atau salah satu kunci
  anggota konsep acuan.
  - Hasil v1.1: LLM 90,1 (konsep dikenal 96,1), aturan 80,5, H-aturan 80,3, TF-IDF 38,5 (87,7); hampir sama dengan
    v1.
  - Hati-hati: metrik ini ikut membenarkan keluaran yang sama dengan kunci baris itu sendiri (kunci dibangun dari
    semua RS). Jadi ia mengukur apakah normalisasinya rapi, **bukan** kemampuan menautkan ke konsep lain.
  - Untuk menautkan, angka TF-IDF dan LLM pada "konsep dikenal" di tabel atas lebih tepat dipakai.
- **Penyebab utama turunnya skor LLM di v1.1 adalah target latih v1.** SFT ulang dengan target v1.1 (~1,5 jam CPU)
  kemungkinan menutup sebagian selisih di baris yang berubah. Ini belum dijalankan.

### Singkatan
| subset | n | medan singkatan LLM | TF-IDF | nama baku LLM | TF-IDF |
|---|---:|---:|---:|---:|---:|
| baris bersingkatan | 717 | **96,8** | 84,0 | **80,2** | 50,3 |
| SC/DC berkonteks | 40 | **92,5** | 80,0 | **62,5** | 30,0 |

Probe buatan (20 contoh, `out/probe_singkatan.csv`): LLM 18/20, TF-IDF 16/20, aturan 19/20.
- LLM benar, misalnya:
  - `Injeksi SC` → "injeksi subkutan";
  - `SC Elektif`/KEBIDANAN → "sectio caesarea";
  - `DC Shock` → "dc shock … singkatan: dc=defibrilasi";
  - `Pasang DC`/`Aff DC` → "dower kateter";
  - `Pemberian obat SC` → subkutan, yang dilewatkan regex aturan.
- LLM salah pada dua contoh:
  - `Suntik SC insulin` → "suntik subsulin": token tersalin rusak, singkatan tidak dikenali.
  - `Ganti DC` → "ganti dc": tidak diperluas.

### Jenis galat (contoh dari `out/hasil_uji.csv.gz`)
- **Salah salin teks OCR rusak.** Inilah jenis galat yang paling khas model kecil:
  - `TPHA(trepanoma…` → "tpha tepanoma…"
  - `WanaBakti` → "waa bakti"
  - `ReposisiTPM` → "reposisi ttm"
  - `TAPING DAN STRAPPING` → "taping dan stripping"
- **Konsep dikenal dengan nama baku berbeda dari nama asli.** Contoh: `Latihan Gerak Sendi` → acuan
  "latihan lingkup gerak sendi", LLM "latihan gerak sendi". TF-IDF NN unggul di sini karena langsung mengambil
  label tetangga.
- **Artefak acuan.** Contoh: acuan "ultrasonografi dengan rincian sebagai berikut bahan habis pakai". Modalitas itu
  ditambahkan oleh aturan acuan dari judul bagian, jadi sebagian "galat" LLM adalah ketidakkonsistenan label silver.

## Label awal 200 pasangan gold (`out/label_awal_gold_pasangan_v1.xlsx`)
Nama A dan B dinormalisasi oleh LLM tanpa judul bagian. Nama-nama ini tidak pernah dilatih. Aturan label:

| kondisi | label |
|---|---|
| hasil normalisasi identik | Ya |
| angka berbeda (nomor urut di awal nama diabaikan) | Tidak |
| kemiripan ejaan ≥ 0,90 | Ya |
| selain itu | Tidak yakin |

Hasil: **89 Ya, 18 Tidak, 93 Tidak yakin**. Kolom pembanding TF-IDF juga disertakan: tetangga terdekat A dan B
sama pada 92 pasangan; korelasi kemiripan LLM vs cos TF-IDF 0,42. Catatan:
- Kesamaan persis keluaran LLM saja terlalu ketat: hanya 24 Ya. Pasangan yang jelas hanya beda ejaan
  (`Benzodiazephin`/`Benzodiazephine`) jadi Tidak, sehingga dipakai aturan di atas.
- Ambang 0,90 **belum dikalibrasi**, dan aturan ini tidak mengenali hubungan "A bagian dari B" (paket) maupun kata
  satu sisi. Contoh: `…pada Bibir & Mulut` vs `…pada bibir` dilabel Ya.
- Label ini **bukan gold** dan tidak boleh dipakai untuk menghitung presisi. Sebaiknya lembar asli dinilai secara
  buta dulu, baru dibandingkan, agar penilai tidak terjangkar.

## Keterbatasan
- **Acuan silver dan sirkular.** Nama baku konsep baru pada dasarnya adalah kunci hasil aturan
  `normalisasi.py` + pelepasan penanda varian. Jadi sebagian besar keberhasilan LLM berarti "mempelajari aturan
  normalisasi + penggabungan konsep", bukan pemahaman medis. Kategori acuan juga heuristik dan berisik (mis. ESWL
  berlabel Laboratorium).
- **Konsep acuan dibangun dari semua RS**, termasuk RS uji. Ini bukan kebocoran ke model (model tidak melihat baris
  RS uji), tetapi pembagian "konsep dikenal/baru" bergantung pada pengelompokan itu.
- **Pelatihan memakai nama baku v1** (`eksperimen/nama_baku/out/`). Evaluasi terhadap v1.1 (`out_v2/`) sudah
  dilakukan (bagian di atas) tanpa melatih ulang. Hasilnya, skor LLM turun 1–2 poin, TF-IDF naik 1 poin, dan
  kesimpulan tidak berubah.
- **Lingkup terbatas.** Satu seed, satu ukuran model, anggaran CPU ~2,5 jam. Belum ada uji variasi seed, ukuran,
  atau pretrain vs tanpa pretrain. Kontribusi pretrain belum diukur terpisah.
- **Gold pasangan dari dokumen pengembangan.** Pasangan gold diambil dari dokumen pengembangan, jadi set itu untuk
  kalibrasi, bukan uji terpisah (lihat `eksperimen/nama_baku/README.md`).
- **Desain berbeda dari banding encoder.** Sesi lain (`eksperimen/banding_encoder`, 20% RS uji, kueri pada kunci,
  dengan penolakan "tanpa padanan") melaporkan TF-IDF hit@1 76,1% pada kueri yang bisa dijawab. Desain itu berbeda
  dari sini, jadi angkanya tidak bisa dibandingkan langsung. Arah temuannya konsisten: TF-IDF kuat untuk menautkan
  ke konsep yang sudah ada.

## Langkah lanjut yang disarankan
1. Nilai `gold_pasangan_v1.xlsx` secara buta. Setelah itu ukur:
   - presisi/recall label awal LLM;
   - kemiripan LLM sebagai skor pasangan (mis. AUROC) dibanding skor e5/TF-IDF model bintang.
2. Pakai LLM sebagai **normalisator di depan pencarian** (nama → bentuk baku → TF-IDF/e5 ke konsep), bukan
   pengganti pencarian. Alternatifnya, batasi dekode ke nama baku yang ada (constrained decoding) untuk konsep
   dikenal.
3. Kurangi galat salin dengan model sedikit lebih besar, atau augmentasi derau OCR pada pretrain.
4. Ulangi dengan 3 seed dan ablasi tanpa pretrain.

## File dan cara menjalankan
| file | isi |
|---|---|
| `siapkan_data.py` | pemisahan per RS, pengecualian gold, korpus pretrain dan SFT (`data/`, jsonl tidak di-commit) |
| `latih_tokenizer.py`, `latih.py` | tokenizer MiniMind; pretrain/SFT CPU |
| `evaluasi.py`, `hibrida.py` | uji per RS, baseline, probe singkatan, label awal gold; hibrida dengan ambang dari validasi |
| `model/` | tokenizer, `pretrain.pt`, `sft.pt` (26 MB), log |
| `evaluasi_v11.py` | evaluasi ulang terhadap nama baku v1.1 (berdampingan dengan v1) |
| `out/metrik.json`, `out/metrik_hibrida.json`, `out/metrik_v11.json` | angka laporan ini |
| `out/hasil_uji_v11.csv.gz`, `out/hasil_val_llm.csv.gz` | label v1.1 + prediksi per nama uji; keluaran LLM di 6.000 nama validasi |
| `out/hasil_uji.csv.gz` | prediksi per nama uji (LLM, TF-IDF, aturan) |
| `out/probe_singkatan.csv`, `out/label_awal_gold_pasangan_v1.xlsx` | probe singkatan; label awal gold |

```
git clone https://github.com/jingyaogong/minimind /home/user/minimind     # atau set MINIMIND_DIR
pip install torch transformers tokenizers scikit-learn pandas openpyxl
python eksperimen/llm_minimind/siapkan_data.py
python eksperimen/llm_minimind/latih_tokenizer.py
python eksperimen/llm_minimind/latih.py pretrain --menit 45
python eksperimen/llm_minimind/latih.py sft --menit 100 --dari model/pretrain.pt
python eksperimen/llm_minimind/evaluasi.py && python eksperimen/llm_minimind/hibrida.py
python eksperimen/llm_minimind/evaluasi_v11.py
```
