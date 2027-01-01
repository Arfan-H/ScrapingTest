"""Dataset TAMBAHAN dari 41 buku tarif scan yang di-OCR penuh (pilot/src/ocr_penuh.py).

Parser, dataset v2, dan dataset utama TIDAK diubah. Tambahan ini disimpan terpisah.

Langkah:
1. Parser beku (to_standard.extract_doc, lewat uji_parser_bpk.run_one) dijalankan pada salinan PDF berlapis teks OCR
   (pilot/out/bpk/ocr_penuh/pdf). Hasilnya pilot/out/bpk_ocr/uji_parser_baris.csv.gz.
2. Status BHP dari pasal (bhp_pasal.py) dan penerapannya (terapkan_bhp.py), sama dengan dataset utama.
3. Dokumen, RS, dan baris tarif dirakit dengan aturan bangun_dataset.py (fungsi yang sama).
   - Status dicabut/diubah diambil dari kolom dicabut di daftar BPK.
   - Dokumen yang id-nya sudah ada di dataset utama ditandai (dokumen_sudah_ada), supaya tidak terhitung dua kali.
4. VERIFIKASI HARGA OCR (baru, karena scan bisa salah baca angka). Harga dianggap terverifikasi bila:
   - jumlah_cocok: >= 2 angka tepat sebelumnya di baris yang sama berjumlah persis = harga (rinci() dari
     turunkan_komponen), atau
   - dua_mesin_sepakat: RapidOCR (mesin kedua) membaca angka yang sama di baris yang sama. "Baris yang sama" berarti
     kotaknya tumpang-tindih vertikal dengan baris Tesseract yang memuat harga itu dan paling mirip dengan teks baris
     parser.
   Selain itu: belum_terverifikasi, dan qc_masalah = True.

Keluaran: pilot/out/dataset_tambahan_ocr/
- tarif_tambahan.csv.gz: kolom sama dengan dataset/tarif.csv.gz, ditambah verifikasi_ocr dan dokumen_sudah_ada.
  tarif_id = dokumen_id + "-O" + urutan.
- dokumen_tambahan.csv, rumah_sakit_tambahan.csv, LAPORAN.md
Pemakaian: python -I pilot/src/bangun_tambahan_ocr.py
"""
import gzip
import json
import multiprocessing as mp
import os
import re
import subprocess
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
from bangun_dataset import load_wilayah, norm_daerah, parse_peraturan, resolve_wilayah, rs_from_judul, slug  # noqa: E402
from turunkan_komponen import angka, rinci  # noqa: E402
import baca_ulang_ocr
import sel_tabel
import judul_kelas_ocr  # noqa: E402

OCR_DIR = os.path.join(ROOT, "pilot", "out", "bpk", "ocr_penuh")
KERJA = os.path.join(ROOT, "pilot", "out", "bpk_ocr")
OUT = os.path.join(ROOT, "pilot", "out", "dataset_tambahan_ocr")
PROBLEM = {"nama_terpotong", "komponen_tidak_jumlah", "kolom_harga_tak_dikenal", "kelas_grup_tanpa_judul",
           "kelas_kolom_tanpa_judul", "harga_ambigu", "urutan_kelas_aneh", "label_kelas_tak_jelas"}


def jalankan_parser(K):
    os.environ["OCR_CACHE"] = os.path.join(KERJA, "_tanpa_cache")      # parser jangan memakai cache ocr_ulang
    os.makedirs(os.environ["OCR_CACHE"], exist_ok=True)
    import uji_parser_bpk as U
    jobs = [(os.path.join(OCR_DIR, "pdf", f), f, int(i) if pd.notna(i) else 0) for f, i in zip(K.file, K.item)]
    jobs = [j for j in jobs if os.path.exists(j[0])]
    with mp.Pool(4) as pool:
        res = pool.map(U.run_one, jobs)
    M = pd.DataFrame([m for m, _ in res])
    R = pd.concat([d for _, d in res if len(d)], ignore_index=True)
    M.to_csv(os.path.join(KERJA, "uji_parser_per_dokumen.csv"), index=False)
    R.to_csv(os.path.join(KERJA, "uji_parser_baris.csv.gz"), index=False)
    return M


def baris_tess(halaman):
    per = {}
    for t, conf, x0, x1, top, bot, key in halaman["tess"]:
        per.setdefault(tuple(key), []).append((x0, t, top, bot))
    out = []
    for ws in per.values():
        ws.sort()
        out.append((" ".join(w[1] for w in ws), min(w[2] for w in ws), max(w[3] for w in ws)))
    return out


def kata(s):
    return set(re.findall(r"[a-z]{3,}", str(s).lower()))


def verifikasi(T):
    """Kolom verifikasi_ocr per baris tarif."""
    cache, hasil = {}, []
    for r in T.itertuples():
        h = int(r.harga) if pd.notna(r.harga) else None
        if h is None:
            hasil.append("belum_terverifikasi")
            continue
        if rinci(r.baris_mentah, h):
            hasil.append("jumlah_cocok")
            continue
        if r.file not in cache:
            f = os.path.join(OCR_DIR, "kotak", r.file + ".json.gz")
            cache[r.file] = json.load(gzip.open(f, "rt", encoding="utf-8")) if os.path.exists(f) else {}
        pg = cache[r.file].get(str(int(r.halaman))) if pd.notna(r.halaman) else None
        if not pg or not pg.get("rapid"):
            hasil.append("belum_terverifikasi")
            continue
        kb = kata(r.baris_mentah)
        cands = [ln for ln in baris_tess(pg) if h in angka(ln[0]) or h in angka(ln[0], True)]
        cands.sort(key=lambda ln: -len(kata(ln[0]) & kb))
        ok, kanan = False, False
        di_baris = set(angka(r.baris_mentah)) | set(angka(r.baris_mentah, True))
        for teks, top, bot in cands[:2]:
            sejajar = [b for b in pg["rapid"] if min(bot, b[5]) - max(top, b[4]) >= 0.5 * min(bot - top, b[5] - b[4])]
            cocok = [b for b in sejajar if h in baca_ulang_ocr.nums(b[0])]
            if cocok:
                ok = True
                # angka lain di KANAN harga pada baris yang sama yang tidak terbaca parser: harga ini mungkin komponen,
                # bukan total (baris scan miring terpotong, mis. "15.000 | 5.000 | 20.000" terbaca 15.000)
                x1 = max(b[3] for b in cocok)
                kanan = any(b[2] > x1 and any(v not in di_baris for v in baca_ulang_ocr.nums(b[0])) for b in sejajar)
                break
        hasil.append("angka_lain_di_kanan" if ok and kanan else "dua_mesin_sepakat" if ok else "belum_terverifikasi")
    return hasil


BULAN = "januari|februari|pebruari|maret|april|mei|juni|juli|agustus|september|oktober|nopember|november|desember"
BUKAN_TARIF = (rf"(?i)\b(?:nomor|no\.?)\s*:?\s*\d+\s*tahun\s*(?:19|20)\d\d|\btanggal\b.*\b(?:{BULAN})\b"
               rf"|\b(?:{BULAN})\s+(?:19|20)\d\d\b|\btahun\s+(?:19|20)\d\d\b")
LABEL_VER = {"dua_mesin_sepakat": "dua mesin OCR sepakat di baris yang sama", "jumlah_cocok": "jumlah komponen cocok",
             "bacaan_ulang_sepakat": "bacaan ulang RapidOCR 300 dpi sepakat dengan harga tersimpan",
             "diperbaiki_jumlah_cocok": "harga dibetulkan: komponen berjumlah persis total",
             "diperbaiki_dua_bacaan": "harga dibetulkan: RapidOCR dan bacaan ulang Tesseract sepakat",
             "sel_sepakat": "sel tabel 400 dpi: Tesseract dan RapidOCR sepakat dengan harga tersimpan",
             "diperbaiki_sel": "harga dibetulkan: sel tabel 400 dpi, Tesseract dan RapidOCR sepakat",
             "potongan_sepakat": "potongan kata harga 400 dpi: Tesseract dan RapidOCR sepakat dengan harga tersimpan",
             "diperbaiki_potongan": "harga dibetulkan: potongan kata harga 400 dpi, dua mesin sepakat, nama-harga satu sel",
             "angka_lain_di_kanan": "dua mesin sepakat, tetapi ada angka lain di kanan harga (mungkin komponen)",
             "komponen_ganda": "komponen dari baris yang totalnya sudah tercatat",
             "belum_terverifikasi": "belum terverifikasi"}


def pita_baris():
    """-> fungsi r -> (teks baris Tesseract, top, bottom, kotak RapidOCR sejajar) atau None."""
    cache = {}

    def f(r):
        if pd.isna(r.harga) or pd.isna(r.halaman):
            return None
        if r.file not in cache:
            p = os.path.join(OCR_DIR, "kotak", r.file + ".json.gz")
            cache[r.file] = json.load(gzip.open(p, "rt", encoding="utf-8")) if os.path.exists(p) else {}
        pg = cache[r.file].get(str(int(r.halaman)))
        if not pg:
            return None
        h, kb = int(r.harga), kata(r.baris_mentah)
        cands = [ln for ln in baris_tess(pg) if h in angka(ln[0]) or h in angka(ln[0], True)]
        if not cands:
            return None
        teks, top, bot = max(cands, key=lambda ln: len(kata(ln[0]) & kb))
        rap = [b for b in (pg.get("rapid") or []) if min(bot, b[5]) - max(top, b[4]) >= 0.5 * min(bot - top, b[5] - b[4])]
        return teks, top, bot, rap
    return f


def main():
    os.makedirs(KERJA, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    K = pd.read_csv(os.path.join(ROOT, "bpk_v3", "klasifikasi.csv"))
    K = K[K.folder == "buku_tarif/ocr"].copy()
    K["item"] = K.item_ocr.fillna(K.item_teks)

    # 1-2. parser beku + BHP
    Mx = jalankan_parser(K)
    py = [sys.executable, "-I"]
    subprocess.run(py + [os.path.join(HERE, "bhp_pasal.py"), os.path.join(OCR_DIR, "pdf"), os.path.join(KERJA, "bhp_pasal.csv")],
                   check=True, capture_output=True)
    subprocess.run(py + [os.path.join(HERE, "terapkan_bhp.py"), os.path.join(KERJA, "uji_parser_baris.csv.gz"),
                         os.path.join(KERJA, "bhp_pasal.csv"), os.path.join(KERJA, "uji_parser_baris_bhp.csv.gz")],
                   check=True, capture_output=True)

    # 3. dokumen dan RS (aturan bangun_dataset.py)
    M = pd.read_csv(os.path.join(ROOT, "bpk_v3", "metadata.csv"))
    M["file"] = M.file.astype(str).str.replace("\\", "/", regex=False).str.split("/").str[-1]
    L = pd.read_csv(os.path.join(ROOT, "bpk_v3", "list.csv"))
    D = K[["file", "hal", "mutu", "jenis"]].rename(columns={"jenis": "jenis_scan"}).merge(
        M[["file", "nama", "judul", "detail_url", "pdf_url"]], on="file", how="left")
    D = D.merge(L[["detail_url", "jenis", "tahun", "kategori", "dicabut"]], on="detail_url", how="left")
    kab, provs = load_wilayah()
    parsed = D.nama.map(parse_peraturan)
    D["jenis_p"], D["daerah"], D["nomor"], D["tahun_p"] = zip(*parsed)
    D["jenis"] = D.jenis.fillna(D.jenis_p)
    D["tahun"] = D.tahun.fillna(D.tahun_p).astype(str).str[:4]
    D.loc[D.jenis == "PMK", "daerah"] = "Pemerintah Pusat"
    wil = [resolve_wilayah(d, kab, provs) if j != "PMK" else ("", "") for d, j in zip(D.daerah, D.jenis)]
    D["kab_kota"], D["provinsi"] = zip(*wil)
    D["dokumen_id"] = [slug(f"{j}-{norm_daerah(d) if j != 'PMK' else ''}-{n}-{t}").replace("--", "-")
                       for j, d, n, t in zip(D.jenis, D.daerah, D.nomor, D.tahun)]
    D["perubahan"] = D.judul.fillna("").str.contains(r"^\s*perubahan", case=False)
    D["status_bpk"] = D.dicabut.map(lambda x: "dicabut" if x == "ya" else "berlaku")
    rs = [rs_from_judul(j, d if jn != "PMK" else "") for j, d, jn in zip(D.judul, D.daerah, D.jenis)]
    D["nama_rs"], D["rs_generik"] = zip(*rs)

    def rs_key(name, kk, prov):        # sama dengan bangun_dataset.main.rs_key
        core = re.sub(r"\b(Kabupaten|Kab\.?|Kota|Provinsi|Prov\.?|Kelas\s+[A-D]|Non\s+Pendidikan|BLUD|Daerah)\b", " ",
                      name, flags=re.I)
        for w in str(kk).split()[1:] + str(prov).split():
            core = re.sub(rf"\b{re.escape(w)}\b", " ", core, flags=re.I)
        core = re.sub(r"\bdr\.?\s*", "DR ", core, flags=re.I)
        return slug(f"{core}-{kk or prov}")
    D["rs_id"] = [rs_key(n, kk, p) for n, kk, p in zip(D.nama_rs, D.kab_kota, D.provinsi)]
    lama = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset", "dokumen.csv"), usecols=["dokumen_id"])
    rs_lama = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset", "rumah_sakit.csv"), usecols=["rs_id"])
    D["dokumen_sudah_ada"] = D.dokumen_id.isin(set(lama.dokumen_id))
    D["rs_sudah_ada"] = D.rs_id.isin(set(rs_lama.rs_id))

    # baris tarif (aturan bangun_dataset.py) + verifikasi OCR
    from to_standard import std_kelas
    from normalize import norm_name, std_category
    from verifikasi_harga import check
    T = pd.read_csv(os.path.join(KERJA, "uji_parser_baris_bhp.csv.gz"), low_memory=False).rename(columns={"dokumen_id": "file"})
    T["dokumen_id"] = T.file.map(dict(zip(D.file, D.dokumen_id)))
    T["kelas"] = T.kelas.fillna("Non-kelas").astype(str).str.strip()
    odd = T.kelas.str.match(r"(?i)^(kelas|klas|kls)\s*\S+$")
    T.loc[odd, "kelas"] = T.loc[odd, "kelas"].map(std_kelas)
    T["nama_norm"] = T.nama_asli.astype(str).map(norm_name)
    T["kategori_std"] = [std_category(k if isinstance(k, str) else "", n) for k, n in zip(T.kategori_asli, T.nama_norm)]
    T["flags"] = T["flags"].fillna("")
    T["varian"] = T["varian"].fillna("") if "varian" in T else ""
    T["komponen"] = T["komponen"].fillna("total")
    dup = T.duplicated(["dokumen_id", "nama_norm", "kelas", "varian", "komponen", "harga"], keep="first")
    T.loc[dup, "flags"] = (T.loc[dup, "flags"] + "|duplikat").str.strip("|")
    T["flag_qc"] = T["flags"].replace("", "ok").str.replace("|", ";", regex=False)
    T["qc_masalah"] = T["flags"].map(lambda f: bool(set(f.split("|")) & PROBLEM))
    T["verifikasi_harga"] = [check(r, h) for r, h in zip(T.baris_mentah, T.harga)]
    T["verifikasi_ocr"] = verifikasi(T)
    # baca ulang + perbaikan berbukti (baca_ulang_ocr.py); nama yang berubah dinormalisasi ulang
    kos0 = {ln.strip() for ln in open(os.path.join(ROOT, "pilot", "config", "kosakata_tarif.txt"), encoding="utf-8")
            if ln.strip() and not ln.startswith("#")}
    T = baca_ulang_ocr.perbaiki(T.reset_index(drop=True), kos0, pita_baris())
    T = baca_ulang_ocr.konfirmasi(T, kos0, pita_baris())          # bacaan ketiga untuk semua baris
    T = sel_tabel.terapkan(T, kos0, pita_baris())                 # putaran kedua: garis tabel dan baca sel
    # putaran ketiga: label kelas dari judul kolom tabel (hanya bila dua sumber sepakat / dokumen lolos uji)
    _kot = {}

    def kot_of(f):
        if f not in _kot:
            p = os.path.join(OCR_DIR, "kotak", f + ".json.gz")
            _kot[f] = json.load(gzip.open(p, "rt", encoding="utf-8")) if os.path.exists(p) else {}
        return _kot[f]
    T, lolos_judul, stat_judul = judul_kelas_ocr.terapkan(T, kot_of, sel_tabel.pita_kata)
    berubah = T.kelas.astype(str) != T.kelas_ocr_awal.astype(str)
    T.loc[berubah, "catatan_baca_ulang"] = [
        ((c + "; ") if isinstance(c, str) else "") + f'kelas dari judul kolom tabel: "{a}" -> "{b}"'
        for c, a, b in zip(T.loc[berubah, "catatan_baca_ulang"], T.loc[berubah, "kelas_ocr_awal"], T.loc[berubah, "kelas"])]
    T.loc[berubah, "kolom_kelas"] = False
    ubah = T.nama_asli.astype(str) != T.nama_ocr_awal.astype(str)
    T.loc[ubah, "nama_norm"] = T.loc[ubah, "nama_asli"].astype(str).map(norm_name)
    T.loc[ubah, "kategori_std"] = [std_category(k if isinstance(k, str) else "", n) for k, n in
                                   zip(T.loc[ubah, "kategori_asli"], T.loc[ubah, "nama_norm"])]
    bad = T.verifikasi_ocr.isin(["belum_terverifikasi", "angka_lain_di_kanan", "komponen_ganda"])
    T.loc[bad, "qc_masalah"] = True
    T.loc[bad, "flag_qc"] = (T.loc[bad, "flag_qc"].replace("ok", "") + ";harga_ocr_belum_terverifikasi").str.strip(";")
    T["metode_ekstraksi"] = "ocr_penuh"
    # kelompok: siap_pakai = harga terverifikasi + nama layanan terbaca + peraturan belum ada di dataset utama
    kos = {ln.strip() for ln in open(os.path.join(ROOT, "pilot", "config", "kosakata_tarif.txt"), encoding="utf-8")
           if ln.strip() and not ln.startswith("#")}

    def mutu_nama(n):
        w = [x for x in re.findall(r"[a-z]+", str(n).lower()) if len(x) >= 3]
        return round(sum(x in kos for x in w) / len(w), 2) if w else None
    T["mutu_nama"] = T.nama_asli.map(mutu_nama)
    alasan = []
    pf = pita_baris()
    sim_pita = [baca_ulang_ocr._mirip(p[0], r.baris_mentah) if p else None
                for r, p in ((r, pf(r)) for r in T.assign(harga=T.harga_ocr_awal).itertuples())]
    for v, m, ada, kel, kom, h, raw, nm, cb, kh, kn, sp, stl, bsl, kk in zip(
            T.verifikasi_ocr, T.mutu_nama, T.dokumen_id.map(dict(zip(D.dokumen_id, D.dokumen_sudah_ada))), T.kelas, T.komponen,
            T.harga, T.baris_mentah.astype(str), T.nama_asli, T.catatan_baca_ulang, T.konfirmasi_harga, T.konfirmasi_nama,
            sim_pita, T.sel_tabel, T.baca_sel, T.kolom_kelas):
        a = []
        n = angka(raw)
        # total tanpa kolom kelas mestinya angka terakhir di baris; ada angka lebih besar sesudahnya = mungkin komponen
        if (kel == "Non-kelas" and kom == "total" and pd.notna(h) and int(h) in n and n[-1] != int(h) and max(n) > int(h)
                and v not in ("diperbaiki_jumlah_cocok", "jumlah_cocok", "bacaan_ulang_sepakat")):
            a.append("bukan angka terakhir di baris (mungkin komponen)")
        # angka - kata - angka: baris memuat dua tabel berdampingan, nama bisa tercampur
        if re.search(r"(?:\d{1,3}(?:[.,]\d{3})+|\d{4,})\S*\s+(?:\S+\s+)*?[A-Za-z]{3,}[^\d]*(?:\d{1,3}(?:[.,]\d{3})+|\d{4,})", raw):
            a.append("angka-kata-angka di satu baris (mungkin dua tabel berdampingan)")
        if len(re.findall(r"\d{4,}|\d{1,3}[.,]\d{3}", str(nm))) >= 2:
            a.append("nama layanan memuat sisa angka harga")
        if v == "belum_terverifikasi":
            a.append("harga belum terverifikasi")
        elif v == "angka_lain_di_kanan":
            a.append("ada angka lain di kanan harga (mungkin komponen, bukan total)")
        elif v == "komponen_ganda":
            a.append("komponen dari baris yang totalnya sudah tercatat")
        if kh == "konflik" and v not in ("sel_sepakat", "diperbaiki_sel", "potongan_sepakat", "diperbaiki_potongan"):
            a.append("mesin OCR kedua membaca angka lain di baris ini")
        # putaran kedua (sel_tabel.py): garis tabel memisahkan nama dan harga; atau sel harga dibaca lain oleh dua mesin
        if stl == "beda_sel":
            a.append("nama dan harga dipisah garis tabel (bisa beda baris)")
        if bsl == "lain" and v != "diperbaiki_jumlah_cocok":
            a.append("sel harga terbaca lain oleh dua mesin (lihat harga_sel)")
        if bsl == "potongan_lain" and v not in ("diperbaiki_jumlah_cocok", "komponen_ganda"):
            a.append("potongan harga terbaca lain oleh dua mesin (lihat harga_sel)")
        if kk:
            a.append("tabel berkolom kelas: hanya satu kolom tercatat, kelasnya tidak diketahui")
        # siap pakai butuh sedikitnya satu konfirmasi di luar verifikasi awal: bacaan ketiga, baca sel, atau potongan
        # (audit: baris tanpa konfirmasi tambahan masih bisa salah, mis. "Hot Pack" 30.000 terbaca 90.000)
        if not (kh == "ya" or bsl in ("sepakat", "dibetulkan", "potongan_sepakat", "potongan_dibetulkan")):
            a.append("belum ada konfirmasi tambahan (bacaan ketiga, sel, atau potongan)")
        # bukan baris tarif: nomor/tanggal peraturan yang terbaca sebagai baris
        if re.search(BUKAN_TARIF, raw) or re.search(BUKAN_TARIF, str(nm)):
            a.append("bukan baris tarif (nomor/tanggal peraturan)")
        if isinstance(cb, str) and "bertumpuk" in cb and "bertumpuk dibantah garis tabel" not in cb:
            a.append("dua baris tabel terbaca bertumpuk (nama/harga bisa tertukar)")
        if isinstance(cb, str) and "total di depan" in cb:
            a.append("total di depan, harga tersimpan mungkin komponen")
        # nama terbaca: semua kata dikenal kosakata tarif, atau kata isi yang dikenal >= 2x kata tak dikenal
        # (baca_ulang_ocr.nama_terbaca). Nama tak dikenal tetap boleh bila mesin OCR lain membacanya sama persis
        # (mis. nama tempat "Trowulan").
        # nama satu kata pendek (<= 3 huruf) yang kebetulan ada di kosakata ("Pfr", "LIL") harus dibaca sama oleh mesin lain
        kata_nm = [x for x in re.findall(r"[a-z]+", str(nm).lower()) if len(x) >= 3]
        pendek = len(kata_nm) == 1 and len(kata_nm[0]) <= 3 and kn not in ("ya", "mirip")
        hanya_umum = bool(kata_nm) and all(x in baca_ulang_ocr.GENERIK for x in kata_nm)
        if ((not baca_ulang_ocr.nama_terbaca(nm, kos) or pendek) and kn != "ya") or hanya_umum:
            a.append("nama layanan rusak atau tak dikenal")
        # pita baris di scan tidak bisa dipastikan: teks pita jauh dari teks baris parser (mis. baris parser hanya
        # "Rp 50,000" dan harga yang sama ada di baris lain); pemeriksaan silang dua mesin mungkin terjadi di baris lain
        if sp is not None and sp < 0.4:
            a.append("baris di scan tidak bisa dipastikan (harga yang sama ada di baris lain)")
        # baris "Jumlah"/"Total" saja: baris jumlah tabel, bukan layanan
        if re.fullmatch(r"\W*(?:sub\s*)?(?:jumlah|total|grand\s*total)\b[\W\d]*(?:rp\W*)?[\W\d]*", str(nm).lower()):
            a.append("nama hanya label jumlah/total, bukan layanan")

        if ada:
            a.append("peraturan sudah ada di dataset utama")
        alasan.append("; ".join(a))
    T["alasan_dicek"] = alasan
    T["kelompok"] = ["siap_pakai" if not a else "perlu_dicek" for a in alasan]
    T = T.sort_values(["dokumen_id", "file", "halaman"], kind="stable")
    T["tarif_id"] = T.dokumen_id + "-O" + (T.groupby("dokumen_id").cumcount() + 1).map("{:06d}".format)
    T["tahun"] = T.dokumen_id.map(dict(zip(D.dokumen_id, D.tahun)))
    T["rs_id"] = T.dokumen_id.map(dict(zip(D.dokumen_id, D.rs_id)))
    T["status_bpk"] = T.dokumen_id.map(dict(zip(D.dokumen_id, D.status_bpk)))
    T["dokumen_sudah_ada"] = T.dokumen_id.map(dict(zip(D.dokumen_id, D.dokumen_sudah_ada)))
    cols = ["tarif_id", "dokumen_id", "rs_id", "tahun", "status_bpk", "file", "halaman", "kategori_asli", "nama_asli",
            "nama_norm", "kategori_std", "kelas", "varian", "komponen", "harga", "termasuk_bhp", "sumber_bhp", "n_kolom_harga",
            "sumber_harga", "metode_ekstraksi", "flag_qc", "qc_masalah", "verifikasi_harga", "verifikasi_ocr",
            "mutu_nama", "kelompok", "alasan_dicek", "konfirmasi_harga", "konfirmasi_nama", "sel_tabel", "baca_sel", "harga_sel",
            "saran_nama_sel", "kolom_kelas", "kelas_judul", "kelas_ocr_awal", "harga_ocr_awal", "nama_ocr_awal",
            "catatan_baca_ulang",
            "dokumen_sudah_ada", "baris_mentah"]
    T[cols].to_csv(os.path.join(OUT, "tarif_tambahan.csv.gz"), index=False)

    q = T.groupby("dokumen_id").agg(n_baris=("tarif_id", "size"),
                                    n_terverifikasi=("verifikasi_ocr", lambda s: int(s.isin(["jumlah_cocok", "dua_mesin_sepakat",
                                                                                               "bacaan_ulang_sepakat", "diperbaiki_jumlah_cocok",
                                                                                               "diperbaiki_dua_bacaan", "sel_sepakat",
                                                                                               "diperbaiki_sel", "potongan_sepakat",
                                                                                               "diperbaiki_potongan"]).sum())),
                                    n_siap_pakai=("kelompok", lambda s: int((s == "siap_pakai").sum())))
    D = D.join(q, on="dokumen_id")
    D["n_baris"] = D.n_baris.fillna(0).astype(int)
    D["n_terverifikasi"] = D.n_terverifikasi.fillna(0).astype(int)
    D["n_siap_pakai"] = D.n_siap_pakai.fillna(0).astype(int)
    dcols = ["dokumen_id", "jenis", "nomor", "tahun", "daerah", "kab_kota", "provinsi", "judul", "nama", "kategori", "perubahan",
             "status_bpk", "rs_id", "nama_rs", "rs_generik", "jenis_scan", "hal", "n_baris", "n_terverifikasi", "n_siap_pakai",
             "dokumen_sudah_ada", "rs_sudah_ada", "file", "detail_url", "pdf_url"]
    D[dcols].sort_values(["provinsi", "kab_kota", "tahun"]).to_csv(os.path.join(OUT, "dokumen_tambahan.csv"), index=False)
    RS = (D.groupby("rs_id").agg(nama_rs=("nama_rs", "first"), kab_kota=("kab_kota", "first"), provinsi=("provinsi", "first"),
                                 nama_generik=("rs_generik", "first"), n_dokumen=("dokumen_id", "nunique"),
                                 rs_sudah_ada=("rs_sudah_ada", "first")).reset_index())
    RS.to_csv(os.path.join(OUT, "rumah_sakit_tambahan.csv"), index=False)

    v = T.verifikasi_ocr.value_counts()
    baru = T[~T.dokumen_sudah_ada]
    alas = T[T.kelompok == "perlu_dicek"].alasan_dicek.str.split("; ").explode().value_counts()
    Dd = D.drop_duplicates("dokumen_id").copy()
    per = (T.groupby("dokumen_id").agg(baris=("tarif_id", "size"), siap_pakai=("kelompok", lambda x: int((x == "siap_pakai").sum())))
           .join(Dd.set_index("dokumen_id")[["nama_rs", "tahun", "jenis_scan", "dokumen_sudah_ada"]]))
    per["persen_siap"] = (100 * per.siap_pakai / per.baris).round(0).astype(int)
    per = per.sort_values("persen_siap", ascending=False).reset_index()
    md = f"""# Dataset tambahan dari 41 buku tarif scan (OCR penuh)

Parser beku dijalankan pada salinan PDF berlapis teks hasil OCR penuh (`pilot/src/ocr_penuh.py`).
- Teks dibaca Tesseract 5 (ind+eng) pada 300 dpi.
- RapidOCR pada 200 dpi dipakai sebagai mesin kedua.
- Dataset utama dan dataset v2 tidak diubah.

## Ringkasan
- File: {len(Mx)} dari {len(K)}. Peraturan: {D.dokumen_id.nunique()}; {int(Dd.dokumen_sudah_ada.sum())} di antaranya sudah ada di dataset
  utama (file lain dari peraturan yang sama, ditandai dokumen_sudah_ada).
- RS: {RS.rs_id.nunique()}; {int((~RS.rs_sudah_ada).sum())} RS belum ada di dataset utama.
- Baris tarif: {len(T):,}. Di peraturan yang belum ada di dataset utama: {len(baru):,}.
- Kelompok:
  - **siap_pakai: {int((T.kelompok == 'siap_pakai').sum()):,}**. Harga terverifikasi, nama layanan terbaca, dan tidak ada
    tanda masalah lain.
  - perlu_dicek: {int((T.kelompok == 'perlu_dicek').sum()):,}. Alasannya (satu baris bisa punya lebih dari satu):
{chr(10).join(f'    - {k}: {n:,}' for k, n in alas.items())}

## Verifikasi harga
{chr(10).join(f'- {LABEL_VER.get(k, k)}: {n:,}' for k, n in v.items())}

## Baca ulang dan perbaikan (pilot/src/baca_ulang_ocr.py)
Pita baris yang harganya belum terverifikasi atau mungkin komponen dibaca ulang. Ada dua versi bacaan ulang, keduanya
dipakai: versi 1 (Tesseract psm 7 400 dpi dan RapidOCR pada potongan tipis, dibekukan di baca_ulang.json.gz) dan versi 2
(Tesseract 300 dpi dan RapidOCR 300 dpi berubin pada potongan dengan ruang konteks, di baca_ulang_v2.json.gz). Harga awal
disimpan di harga_ocr_awal, nama awal di nama_ocr_awal, alasannya di catatan_baca_ulang.
- Harga dibetulkan: {int((T.harga != T.harga_ocr_awal).sum()):,} baris.
  - {int((T.verifikasi_ocr == 'diperbaiki_jumlah_cocok').sum()):,} karena komponen berjumlah persis sama dengan total
    (hanya tabel tanpa kolom kelas, tepat satu kelompok jumlah, dan bacaan memuat sedikitnya sebanyak angka baris
    parser).
  - {int((T.verifikasi_ocr == 'diperbaiki_dua_bacaan').sum()):,} karena RapidOCR dan Tesseract yang membaca ulang sama-sama
    membaca satu angka berformat harga yang sama, tidak ada bacaan ulang yang membaca harga tersimpan, dan bacaan ulang
    tidak sekadar kehilangan digit depan harga tersimpan (15.000 yang terbaca ulang 5.000 tidak diubah).
- Harga tersimpan yang terbaca lagi oleh RapidOCR saat dibaca ulang (bacaan_ulang_sepakat):
  {int((T.verifikasi_ocr == 'bacaan_ulang_sepakat').sum()):,} baris. Tesseract yang membaca ulang dirinya sendiri tidak dihitung
  sebagai bukti, karena bisa mengulang salah baca yang sama ("laparoskopi" 60.000 terbaca 60.002 dua kali).
- Nama dibetulkan: {int((T.nama_asli.astype(str) != T.nama_ocr_awal.astype(str)).sum()):,} baris.
  - {int(T.catatan_baca_ulang.fillna('').str.contains('nama dibetulkan dari RapidOCR sebaris').sum()):,} dari kotak RapidOCR di baris
    harga yang sama (rantai angka diikuti dari harga ke kiri), hanya bila nama tersimpan tidak terbaca, nama RapidOCR
    terbaca, keduanya mirip (>= 0,5), dan pita memang baris parser ini.
  - {int(T.catatan_baca_ulang.fillna('').str.contains('dua mesin membaca sama').sum()):,} karena Tesseract dan RapidOCR membaca
    nama yang sama persis pada pita satu baris yang harganya juga terbaca lagi, tanpa kata yang hilang (nama tempat seperti
    "Mangun Harja" tidak ada di kosakata tarif).
- Nama dianggap terbaca bila semua katanya (>= 3 huruf) dikenal kosakata tarif, atau kata isi yang dikenal (>= 4 huruf,
  bukan kata umum seperti "tindakan", "per", "pemeriksaan") sedikitnya dua kali jumlah kata yang tak dikenal. Nama yang
  hanya berisi kata umum ("hari", "Kelas") dan nama satu kata pendek ("Pfr") yang tidak dibaca sama oleh mesin lain
  tidak dianggap terbaca. Koreksi ejaan dengan
  kosakata pernah dicoba lalu dibuang: ia mengubah nama sampah menjadi kata kamus ("Geese zhona" -> "Reese zona") dan salah
  membetulkan ("Terars" -> "Teras", padahal di PDF "Terapi").

## Bacaan ketiga untuk semua baris (konfirmasi_harga, konfirmasi_nama)
Setiap pita baris dibaca sekali lagi oleh RapidOCR 300 dpi (resolusi lain dari bacaan RapidOCR pertama di 200 dpi). Hanya
teks yang melintasi garis tengah pita yang diambil. Tidak menemukan harga BUKAN bukti salah: garis tengah bisa meleset dari
sel harga pada sel bertingkat atau scan miring.
- konfirmasi_harga, semua baris: {', '.join(f'{k} {n:,}' for k, n in T.konfirmasi_harga.value_counts().items())}.
- konfirmasi_harga, baris siap_pakai: {', '.join(f'{k} {n:,}' for k, n in T[T.kelompok == 'siap_pakai'].konfirmasi_harga.value_counts().items())}.
  - ya: harga tersimpan terbaca lagi.
  - beda: baris berharga tunggal; bacaan ketiga membaca satu angka lain, padahal RapidOCR 200 dpi dulu membaca harga
    tersimpan (dua bacaan lawan satu).
  - konflik: seperti beda, tetapi RapidOCR tidak pernah membaca harga tersimpan; baris masuk perlu_dicek.
- konfirmasi_nama (mesin lain dari sumber nama tersimpan): {', '.join(f'{k} {n:,}' for k, n in T.konfirmasi_nama.value_counts().items())}.
  "ya" = kata-katanya sama persis, "mirip" = kemiripan >= 0,75. Nama yang tidak dikenal kosakata tarif tetap boleh siap
  pakai bila konfirmasi_nama "ya".

## Putaran kedua: garis tabel dan sel (pilot/src/garis_tabel.py, pilot/src/sel_tabel.py)
Garis tabel dideteksi di gambar scan (PDF asli). Dua kotak ada di baris yang sama bila tidak ada garis horizontal yang
memotong segmen di antara keduanya; garis yang miring diikuti kemiringannya.
- Kesejajaran nama-harga (sel_tabel): {', '.join(f'{k} {n:,}' for k, n in T.sel_tabel.value_counts().items())}.
  "beda_sel" = kata nama dan kata harga di baris Tesseract yang sama ternyata dipisah garis tabel; baris masuk perlu_dicek.
- Baca sel harga (baca_sel): sel dipotong tepat di dalam garis tabel dari PDF asli 400 dpi, dibaca Tesseract dan RapidOCR.
  {', '.join(f'{k} {n:,}' for k, n in T.baca_sel.value_counts().items())}.
  - sepakat: dua mesin membaca harga tersimpan lagi (konfirmasi keempat).
  - dibetulkan: dua mesin sepakat pada angka lain; harga diganti angka sel ({int((T.verifikasi_ocr == 'diperbaiki_sel').sum()):,} baris,
    {int(T.catatan_baca_ulang.fillna('').str.contains('verifikasi sebelumnya (?!belum)', regex=True).sum()):,} di antaranya tadinya dianggap terverifikasi).
  - lain: dua mesin sepakat pada angka lain, tetapi harga tidak diganti (harga hasil penjumlahan komponen, atau bacaan sel
    hanya kehilangan digit depan); angkanya di harga_sel.
  - tak_sepakat: dua mesin tidak sepakat di sel; tidak dipakai.
- Nama dari isi sel (hanya nama yang tidak terbaca): {int(T.catatan_baca_ulang.fillna('').str.contains('nama dari sel tabel').sum()):,} dibetulkan
  (didukung bacaan RapidOCR 300 dpi); {int(T.saran_nama_sel.notna().sum()):,} lainnya hanya disimpan di saran_nama_sel.
- Audit ke gambar (sampel acak, 12 per jenis): harga sel untuk baris belum terverifikasi 12/12 benar; sel yang dibaca lain
  dari harga tersimpan 12/12 bacaan sel yang benar (mis. "LENGKONG" tersimpan 850.000, di scan 250.000; "Kanula" tersimpan
  21.000 yang ternyata harga baris "Kantong Plastik", harga Kanula 27.000; "Operasi Priapismus" sempat dibetulkan ke 5.250,
  di scan 5.250.000); perbaikan harga dari sel 12/12 benar; nama dari sel 12/12 benar ("Corte" -> "Cortisol").
- Sampel akhir putaran kedua, 24 baris siap_pakai satu per dokumen (12 acak, 12 dari baris yang TIDAK terkonfirmasi sel):
  24/24 harga cocok dengan scan. Nama: sebagian masih tanpa konteks judul tabel ("MINGGU", "Pada Keracunan") atau berisi
  sisa angka; satu nama berisi judul tabel, bukan layanannya.

## Putaran ketiga: menuntaskan keraguan (1 Januari 2027)
- Bertumpuk dibantah garis tabel: {int(T.catatan_baca_ulang.fillna('').str.contains('bertumpuk dibantah').sum()):,} baris (nama dan harga satu sel, isi sel
  bernama sama, harga sel terbaca sama).
- Potongan rapat di sekitar kata harga (untuk baris tanpa sel terkurung atau bacaan sel tak sepakat):
  {int((T.baca_sel == 'potongan_sepakat').sum()):,} sepakat dengan harga tersimpan; {int((T.verifikasi_ocr == 'diperbaiki_potongan').sum()):,} harga dibetulkan (hanya bila nama-harga
  terbukti satu sel); {int((T.baca_sel == 'potongan_lain').sum()):,} hanya jadi saran di harga_sel (halaman tanpa garis: pasangan nama-harga
  tidak bisa dipastikan). Potongan yang sekadar kehilangan digit bukan bantahan.
- Siap pakai kini wajib punya sedikitnya satu konfirmasi di luar verifikasi awal (bacaan ketiga, sel, atau potongan).
  Audit baris tanpa konfirmasi tambahan menemukan salah baca yang lolos ("Hot Pack" 30.000 terbaca 90.000).
- Tabel berkolom kelas (kolom_banyak.py): parser mencatat satu kolom sebagai Non-kelas bila judul kolom tidak dikenali.
  {int(T.kolom_kelas.fillna(False).astype(bool).sum()):,} baris ditandai (angka baris disepakati dua mesin >= 3 angka, atau teks mentah bersih
  >= 4 angka; tanpa hubungan jumlah; berurutan). Deteksi ini hati-hati: versi yang lebih longgar salah tandai sekitar
  separuh (tabel komponen yang satu komponennya salah baca). Pola yang sama ada di dataset utama: sekitar 5,5% baris
  Non-kelas (sampel 60.000).
- Label kelas dari judul kolom (judul_kelas_ocr.py): {int((T.kelas.astype(str) != T.kelas_ocr_awal.astype(str)).sum()):,} baris Gresik (judul "TARIF NON EXECUTIVE | TARIF
  EXECUTIVE") diberi label dari posisi kolom, hanya bila urutan angka dan posisi-x sepakat; kelas awal di kelas_ocr_awal.
  Dokumen lain belum lolos uji (judul kolom sering hanya di halaman awal tabel, atau posisi-x tidak tegas).
- Pelajaran dari audit: di halaman miring tanpa garis, angka sebuah baris bisa lebih tinggi/rendah daripada teksnya.
  Potongan kecil bisa menyesatkan pemeriksa (termasuk saya): beberapa "salah baris" di Gresik ternyata benar setelah
  halaman penuh dilihat. Pemeriksaan "angka terdekat" salah tandai di halaman seperti ini, jadi tidak dipakai.
- Sampel akhir (acak, satu per dokumen): 16/16 harga siap_pakai cocok dengan scan; 12/12 label Executive/Non Executive
  benar setelah aturan diperketat.

## Yang masih perlu pemeriksaan manusia
Semua baris perlu_dicek punya alasan di alasan_dicek, halaman PDF di halaman, dan saran (harga_sel, saran_nama_sel) bila
ada. Yang tidak bisa dipastikan otomatis:
- {int((T.alasan_dicek == 'nama layanan rusak atau tak dikenal').sum()):,} baris hanya karena nama: harganya terverifikasi, tetapi nama layanannya rusak di scan.
- Komponen atau total: baris dengan angka lain di baris yang bukan pola komponen = total yang jelas.
- Tabel berkolom kelas: kelas kolom harga tidak diketahui; perlu judul kolom tabel.
- Harga belum terverifikasi: dua mesin tidak sepakat, atau sel tidak terkurung garis.
- Di siap_pakai: label "kolom k/n (judul tak terbaca)" berarti urutan kolomnya diketahui tetapi nama kelasnya tidak;
  sebagian nama tidak lengkap (tanpa judul kelompok); sebagian kecil baris tabel kelas mungkin masih tercatat Non-kelas.

## Cek manual ke gambar scan (30 Desember 2026)
Baris diambil acak, satu per dokumen, lalu dicocokkan dengan potongan gambar scan di posisi barisnya.
- Putaran awal (sebelum baca ulang): harga terverifikasi yang terlihat di gambar umumnya benar, dan harga belum
  terverifikasi memang sering salah baca ("Cruris Ap-Lateral" terbaca 1.300.007 padahal 130.000/250.000).
- Putaran pemeriksaan ulang (bacaan ketiga untuk semua baris, sekitar 200 baris dilihat). Kesalahan yang ditemukan dan
  ditutup dengan aturan:
  - perbaikan harga yang salah: "Gula Darah" 15.000 diubah 5.000 (digit depan samar), "luka bakar 20-40 %" diubah 2.040
    (angka di nama terbaca sebagai harga), "IUD: Kontrol" dan "PROSEDUR ... (SEDANG)" diganti total kelompok kolom lain;
  - nama dari baris tetangga: "Test SPM" menjadi "Eysenck's Q", "Feeding Aid" menjadi "Pasak Tuang", "Inlay/Onlay
    Composite" menjadi "Gigi tiruan sebagian ...";
  - nama rusak yang lolos: "Reese zona" (hasil koreksi ejaan, kini dibuang), "Tw ion) z0ocol", "Pfr", "LIL", "hari";
  - 40 halaman dari 5 file tampil kosong di salinan OCR (teks vektor ikut terhapus); bacaan ulang kini dari PDF asli.
- Sampel akhir, 24 baris siap_pakai (satu per dokumen): 23 harganya cocok dengan scan. 1 tidak bisa dipastikan karena pita
  yang ditemukan ternyata baris lain berharga sama; baris seperti ini kini masuk perlu_dicek. "Mobil Jenazah" 20.000 adalah
  komponen jasa sarana dan memang tercatat begitu di kolom komponen.
- Nama di siap_pakai sebagian masih tidak lengkap: hanya satu baris dari nama bertingkat, atau tanpa judul kelompoknya
  ("Melalui Stoma", "Dengan Komplikasi").
- Koreksi (31 Desember 2026): putaran pertama mencatat "PROSEDUR LUTUT DAN TUNGKAI BAWAH SELAIN KAKI (SEDANG)" mendapat
  angka baris (BERAT). Itu keliru: garis tabel halaman itu miring turun ke kanan, dan bila garisnya diikuti, angka
  20.143.400 memang di sel baris (SEDANG); urutan RINGAN < SEDANG < BERAT juga cocok. Pemeriksaan baris miring yang
  mengandaikan baris datar (dicoba di putaran pertama) memang salah tandai; putaran kedua memakai garis tabel.

## Per peraturan
{per[['dokumen_id', 'nama_rs', 'tahun', 'jenis_scan', 'baris', 'siap_pakai', 'persen_siap', 'dokumen_sudah_ada']].to_markdown(index=False)}
"""
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
