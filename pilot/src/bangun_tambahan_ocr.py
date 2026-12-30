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
        ok = False
        for teks, top, bot in cands[:2]:
            for t, sc, x0, x1, t2, b2 in pg["rapid"]:
                ov = min(bot, b2) - max(top, t2)
                if ov >= 0.5 * min(bot - top, b2 - t2) and (h in angka(t) or h in angka(t, True)):
                    ok = True
                    break
            if ok:
                break
        hasil.append("dua_mesin_sepakat" if ok else "belum_terverifikasi")
    return hasil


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
    bad = T.verifikasi_ocr == "belum_terverifikasi"
    T.loc[bad, "qc_masalah"] = True
    T.loc[bad, "flag_qc"] = (T.loc[bad, "flag_qc"].replace("ok", "") + ";harga_ocr_belum_terverifikasi").str.strip(";")
    T["metode_ekstraksi"] = "ocr_penuh"
    T = T.sort_values(["dokumen_id", "file", "halaman"], kind="stable")
    T["tarif_id"] = T.dokumen_id + "-O" + (T.groupby("dokumen_id").cumcount() + 1).map("{:06d}".format)
    T["tahun"] = T.dokumen_id.map(dict(zip(D.dokumen_id, D.tahun)))
    T["rs_id"] = T.dokumen_id.map(dict(zip(D.dokumen_id, D.rs_id)))
    T["status_bpk"] = T.dokumen_id.map(dict(zip(D.dokumen_id, D.status_bpk)))
    T["dokumen_sudah_ada"] = T.dokumen_id.map(dict(zip(D.dokumen_id, D.dokumen_sudah_ada)))
    cols = ["tarif_id", "dokumen_id", "rs_id", "tahun", "status_bpk", "file", "halaman", "kategori_asli", "nama_asli",
            "nama_norm", "kategori_std", "kelas", "varian", "komponen", "harga", "termasuk_bhp", "sumber_bhp", "n_kolom_harga",
            "sumber_harga", "metode_ekstraksi", "flag_qc", "qc_masalah", "verifikasi_harga", "verifikasi_ocr",
            "dokumen_sudah_ada", "baris_mentah"]
    T[cols].to_csv(os.path.join(OUT, "tarif_tambahan.csv.gz"), index=False)

    q = T.groupby("dokumen_id").agg(n_baris=("tarif_id", "size"),
                                    n_terverifikasi=("verifikasi_ocr", lambda s: int((s != "belum_terverifikasi").sum())))
    D = D.join(q, on="dokumen_id")
    D["n_baris"] = D.n_baris.fillna(0).astype(int)
    D["n_terverifikasi"] = D.n_terverifikasi.fillna(0).astype(int)
    dcols = ["dokumen_id", "jenis", "nomor", "tahun", "daerah", "kab_kota", "provinsi", "judul", "nama", "kategori", "perubahan",
             "status_bpk", "rs_id", "nama_rs", "rs_generik", "jenis_scan", "hal", "n_baris", "n_terverifikasi",
             "dokumen_sudah_ada", "rs_sudah_ada", "file", "detail_url", "pdf_url"]
    D[dcols].sort_values(["provinsi", "kab_kota", "tahun"]).to_csv(os.path.join(OUT, "dokumen_tambahan.csv"), index=False)
    RS = (D.groupby("rs_id").agg(nama_rs=("nama_rs", "first"), kab_kota=("kab_kota", "first"), provinsi=("provinsi", "first"),
                                 nama_generik=("rs_generik", "first"), n_dokumen=("dokumen_id", "nunique"),
                                 rs_sudah_ada=("rs_sudah_ada", "first")).reset_index())
    RS.to_csv(os.path.join(OUT, "rumah_sakit_tambahan.csv"), index=False)

    v = T.verifikasi_ocr.value_counts()
    baru = T[~T.dokumen_sudah_ada]
    md = f"""# Dataset tambahan dari 41 buku tarif scan (OCR penuh)

Parser beku dijalankan pada salinan PDF berlapis teks hasil OCR penuh (`pilot/src/ocr_penuh.py`: Tesseract 5 ind+eng
300 dpi; RapidOCR 200 dpi sebagai mesin kedua). Dataset utama dan dataset v2 tidak diubah.

- File diproses: {len(Mx)} dari {len(K)}; dokumen: {D.dokumen_id.nunique()} ({int(D.dokumen_sudah_ada.sum())} id dokumen
  sudah ada di dataset utama, kemungkinan berkas lain dari peraturan yang sama).
- RS: {RS.rs_id.nunique()} ({int(RS.rs_sudah_ada.sum())} sudah ada di dataset utama, {int((~RS.rs_sudah_ada).sum())} RS baru).
- Baris tarif: {len(T):,}. Di dokumen yang belum ada di dataset utama: {len(baru):,}.
- Verifikasi harga OCR:
  - jumlah komponen cocok: {int(v.get('jumlah_cocok', 0)):,};
  - dua mesin OCR sepakat: {int(v.get('dua_mesin_sepakat', 0)):,};
  - **belum terverifikasi: {int(v.get('belum_terverifikasi', 0)):,}** (qc_masalah = True). Jangan dipakai sebelum dicek.
- Nama layanan dari scan sering rusak (huruf salah baca). Jangan memetakan nama ke konsep tanpa pemeriksaan.

Per dokumen: `dokumen_tambahan.csv` (n_baris, n_terverifikasi).
"""
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
