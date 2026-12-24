"""Siapkan korpus pretrain + SFT untuk LLM kecil (MiniMind) normalisasi nama layanan.

Aturan kebocoran:
- Uji dipisah per RUMAH SAKIT (semua dokumen RS uji keluar dari pretrain dan SFT). 10% RS uji, 5% RS validasi.
- 200 pasangan gold (out/gold_pasangan_v1.xlsx): setiap baris yang nama asli / nama_norm_v2 / kuncinya sama dengan
  nama_a atau nama_b gold dikeluarkan dari pretrain, SFT, validasi, dan uji.
- Harga tidak pernah masuk korpus (tidak memakai kolom harga maupun baris_mentah).
- Tidak membaca *_manifest.csv, *_strata.csv, v3_*, atau gold ekstraksi v3.
"""
import json
import os
import random
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
NB = os.path.join(ROOT, "eksperimen", "nama_baku")
sys.path.insert(0, NB)
from normalisasi import ABBR, RX_INJEKSI, RX_KATETER, RX_OBGYN, RX_SHOCK, norm_name_v2  # noqa: E402

# singkatan yang diajarkan eksplisit (ABBR parser + aturan konteks normalisasi.py); ejaan (rontgen->foto dsb.) tidak
SINGKATAN = {k: v for k, v in ABBR.items() if k != v and k not in {"sc", "dc", "rontgen", "photo", "thorak", "thoraks",
                                                                   "toraks", "pyshio", "fisio", "sgot", "sgpt"}}


def singkatan(nama, judul=""):
    """-> 'sc=subkutan; usg=ultrasonografi' atau '-'. SC/DC bergantung konteks (nama + judul bagian)."""
    s = str(nama).lower()
    ctx = f"{s} {str(judul).lower()}"
    out = []
    for t in re.findall(r"[a-z0-9]+", s):
        if t == "sc":
            e = "subkutan" if RX_INJEKSI.search(ctx) else "sectio caesarea" if RX_OBGYN.search(ctx) else None
        elif t == "dc":
            e = "defibrilasi" if RX_SHOCK.search(ctx) else "dower kateter" if RX_KATETER.search(ctx) else None
        else:
            e = SINGKATAN.get(t)
        if e and f"{t}={e}" not in out:
            out.append(f"{t}={e}")
    return "; ".join(out) if out else "-"

OUT = os.path.join(HERE, "data")
SEED = 20261224
os.makedirs(OUT, exist_ok=True)


RX_HARGA = re.compile(r"\b\d{1,3}(?:[.,]\d{3})+(?:,-)?|\b\d{5,}\b")


def tanpa_harga(s):
    """Buang pola mirip harga yang tertempel OCR ke nama (mis. '21.510.000'); model tidak boleh belajar harga."""
    return re.sub(r"\s+", " ", RX_HARGA.sub(" ", str(s))).strip()


def kunci_teks(s):
    return re.sub(r"\s+", " ", str(s).lower()).strip()


def main():
    rng = np.random.default_rng(SEED)
    V = pd.read_csv(os.path.join(NB, "out", "varian.csv.gz"),
                    usecols=["tarif_id", "dokumen_id", "rs_id", "konsep_id", "kunci", "nama_asli", "nama_norm_v2", "alasan_norm"])
    K = pd.read_csv(os.path.join(NB, "out", "konsep.csv.gz"), usecols=["konsep_id", "nama_baku", "kategori", "generik"])
    T2 = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"),
                     usecols=["tarif_id", "judul_bagian", "kategori_bertingkat", "nama_induk"])
    T1 = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset", "tarif.csv.gz"),
                     usecols=["tarif_id", "dokumen_id", "rs_id", "halaman", "kategori_asli", "nama_asli", "nama_norm"])
    G = pd.read_excel(os.path.join(NB, "out", "gold_pasangan_v1.xlsx"), sheet_name="nilai_pasangan")
    print("baris varian", len(V), "tarif v1", len(T1), "gold", len(G))

    # ---- himpunan nama gold (dikeluarkan dari semua pelatihan) ----
    gnama = pd.concat([G.nama_a, G.nama_b]).dropna().astype(str)
    g_teks = {kunci_teks(x) for x in gnama}
    g_norm = {norm_name_v2(x)[0] for x in gnama}
    def kena_gold(nama_asli, nama_norm=None, kunci=None):
        return (kunci_teks(nama_asli) in g_teks) | (nama_norm in g_norm) | (kunci in g_norm)

    # ---- pemisahan per RS ----
    rs = sorted(set(T1.rs_id.dropna()))
    perm = rng.permutation(len(rs))
    n_uji, n_val = int(round(0.10 * len(rs))), int(round(0.05 * len(rs)))
    rs_uji = {rs[i] for i in perm[:n_uji]}
    rs_val = {rs[i] for i in perm[n_uji:n_uji + n_val]}
    # dokumen multi-RS: dokumen dianggap uji bila salah satu RS-nya uji (dokumen_rs.csv)
    DR = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset", "dokumen_rs.csv"))
    dok_rs = DR.groupby("dokumen_id").rs_id.apply(set).to_dict()
    def bagian(dok, r):
        semua = dok_rs.get(dok, set()) | {r}
        if semua & rs_uji:
            return "uji"
        if semua & rs_val:
            return "val"
        return "latih"
    pd.DataFrame({"rs_id": rs, "bagian": ["uji" if r in rs_uji else "val" if r in rs_val else "latih" for r in rs]}) \
        .to_csv(os.path.join(OUT, "split_rs.csv"), index=False)

    # ---- tabel SFT: nama asli + judul bagian -> nama baku | kategori ----
    D = V.merge(K, on="konsep_id", how="left").merge(T2, on="tarif_id", how="left")
    D = D[D.nama_baku.notna() & D.nama_asli.notna()].copy()
    D["split"] = [bagian(d, r) for d, r in zip(D.dokumen_id, D.rs_id)]
    D["gold"] = [bool(kena_gold(a, b, c)) for a, b, c in zip(D.nama_asli, D.nama_norm_v2, D.kunci)]
    D["judul_bagian"] = D.judul_bagian.fillna("").astype(str).map(tanpa_harga).str.slice(0, 80)
    D["nama_asli"] = D.nama_asli.astype(str).map(tanpa_harga).str.slice(0, 160)
    D["nama_baku"] = D.nama_baku.astype(str).map(tanpa_harga)
    D = D[(D.nama_asli != "") & (D.nama_baku != "")]
    print("baris kena gold (dibuang):", int(D.gold.sum()), "; per split:", D.groupby("split").size().to_dict())
    D = D[~D.gold]
    D["singkatan"] = [singkatan(n, j) for n, j in zip(D.nama_asli, D.judul_bagian)]
    cols = ["singkatan", "split", "dokumen_id", "rs_id", "nama_asli", "judul_bagian", "nama_norm_v2", "kunci", "alasan_norm",
            "konsep_id", "nama_baku", "kategori", "generik"]
    U = D[cols].drop_duplicates(["split", "rs_id", "nama_asli", "judul_bagian"])
    U.to_csv(os.path.join(OUT, "pasangan_sft.csv.gz"), index=False)
    print("pasangan unik per split:", U.groupby("split").size().to_dict())

    def pesan(r):
        u = f"Normalisasi nama layanan RS.\nBagian: {r.judul_bagian or '-'}\nNama: {r.nama_asli}"
        a = f"{r.nama_baku} | {r.kategori} | singkatan: {r.singkatan}"
        return {"conversations": [{"role": "user", "content": u}, {"role": "assistant", "content": a}]}
    for sp in ["latih", "val"]:
        S = U[U.split == sp].drop_duplicates(["nama_asli", "judul_bagian", "nama_baku"])
        if sp == "latih":   # baris bersingkatan jarang (~3%): ulangi 3x agar perluasan singkatan terpelajari
            S = pd.concat([S] + [S[S.singkatan != "-"]] * 2)
        S = S.iloc[rng.permutation(len(S))]
        with open(os.path.join(OUT, f"sft_{sp}.jsonl"), "w", encoding="utf-8") as f:
            for r in S.itertuples():
                f.write(json.dumps(pesan(r), ensure_ascii=False) + "\n")
        print("sft", sp, len(S))

    # ---- korpus pretrain: per dokumen/halaman, judul bagian lalu nama layanan (tanpa harga) ----
    T1 = T1.merge(T2[["tarif_id", "judul_bagian"]], on="tarif_id", how="left")
    T1["split"] = [bagian(d, r) for d, r in zip(T1.dokumen_id, T1.rs_id)]
    T1 = T1[T1.split == "latih"]
    T1 = T1[~np.array([bool(kena_gold(a, b)) for a, b in zip(T1.nama_asli.fillna(""), T1.nama_norm.fillna(""))])]
    n_teks = 0
    with open(os.path.join(OUT, "pretrain.jsonl"), "w", encoding="utf-8") as f:
        for (dok, hal), g in T1.groupby(["dokumen_id", "halaman"], sort=False):
            baris, judul_lalu = [], None
            for r in g.itertuples():
                j = r.judul_bagian if isinstance(r.judul_bagian, str) else (r.kategori_asli if isinstance(r.kategori_asli, str) else "")
                if j and j != judul_lalu:
                    baris.append(f"## {tanpa_harga(j)[:100]}")
                    judul_lalu = j
                n = tanpa_harga(r.nama_asli)[:160] if isinstance(r.nama_asli, str) else ""
                if n and (not baris or baris[-1] != n):
                    baris.append(n)
            # potong menjadi segmen <= ~40 baris agar muat di konteks pendek
            for i in range(0, len(baris), 40):
                seg = baris[i:i + 40]
                if len(seg) >= 2:
                    f.write(json.dumps({"text": "\n".join(seg)}, ensure_ascii=False) + "\n")
                    n_teks += 1
    print("segmen pretrain", n_teks)
    json.dump({"seed": SEED, "n_rs": len(rs), "n_rs_uji": len(rs_uji), "n_rs_val": len(rs_val),
               "n_nama_gold_teks": len(g_teks), "n_nama_gold_norm": len(g_norm)},
              open(os.path.join(OUT, "ringkasan_split.json"), "w"), indent=1)


if __name__ == "__main__":
    random.seed(SEED)
    main()
