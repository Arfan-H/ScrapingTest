"""Nama baku v1.1: gabungkan konsep yang terpecah karena VARIAN EJAAN (hasil awal).

Masukan (hanya dibaca): eksperimen/nama_baku/out/{anggota,konsep,varian}.csv.gz (versi v1; tidak ditimpa karena
gold_pasangan_v1 disusun dari versi itu). Keluaran: eksperimen/nama_baku/out_v2/.

Kunci ejaan (sama = varian ejaan dari layanan yang sama):
- nama konsep tanpa konteks bagian; tanda baca/hyphen -> spasi; kata pengisi (tindakan, pemeriksaan, tarif, biaya)
  dibuang; tiap kata dinormalkan: ph->f, th->t, kh->k, ch->k, oe->u, ae->e, x->ks, q->k, y->i, ce/ci->se/si, c lain->k,
  huruf ganda dirapatkan, akhiran -e dibuang pada kata > 5 huruf; kata berangka tidak diubah; urutan kata diabaikan.
- kunci kedua: kata yang sama tanpa spasi (ct scan = ctscan).
Penggabungan (union-find, dari konsep dengan RS terbanyak): dua konsep dengan kunci ejaan sama digabung HANYA bila
lolos penjaga (bangun_nama_baku.tolak) antara nama pusatnya dan tidak ada dokumen yang memuat keduanya. Konsep
generik (nama | bagian) tidak digabung lintas bagian.
Pemakaian: python -I eksperimen/nama_baku/gabung_ejaan.py
"""
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "acuan_normalisasi"))
from bangun_nama_baku import tolak  # noqa: E402
import bangun_acuan as BA  # noqa: E402

IN = os.path.join(HERE, "out")
OUT = os.path.join(HERE, "out_v2")
PENGISI = {"tindakan", "pemeriksaan", "tarif", "biaya"}


def kata_fonetik(t):
    if re.search(r"\d", t):
        return t
    for a, b in [("ph", "f"), ("th", "t"), ("kh", "k"), ("ch", "k"), ("oe", "u"), ("ae", "e"), ("x", "ks"), ("q", "k"), ("y", "i")]:
        t = t.replace(a, b)
    t = re.sub(r"c(?=[ei])", "s", t)
    t = t.replace("c", "k")
    t = re.sub(r"(.)\1+", r"\1", t)
    if len(t) > 5 and t.endswith("e"):
        t = t[:-1]
    return t


def kunci_ejaan(nama):
    s = nama.split(" | ")[0].lower()
    toks = [w for w in re.findall(r"[a-z0-9]+", s) if w not in PENGISI]
    toks = [kata_fonetik(w) for w in toks]
    return " ".join(sorted(toks)), "".join(toks)


def main():
    os.makedirs(OUT, exist_ok=True)
    A = pd.read_csv(os.path.join(IN, "anggota.csv.gz"))
    C = pd.read_csv(os.path.join(IN, "konsep.csv.gz"))
    V = pd.read_csv(os.path.join(IN, "varian.csv.gz"), low_memory=False)
    docs = V.dropna(subset=["konsep_id"]).groupby("konsep_id").dokumen_id.agg(frozenset)
    pusat = A[A.skor_tempel.isna()].set_index("konsep_id").kunci            # kunci pusat per konsep
    C["pusat_kunci"] = C.konsep_id.map(pusat)
    C = C.dropna(subset=["pusat_kunci"]).sort_values(["n_rs", "n_baris"], ascending=False).reset_index(drop=True)
    C["generik_kunci"] = C.pusat_kunci.str.contains(" | ", regex=False)
    k1, k2 = zip(*C.pusat_kunci.map(kunci_ejaan))
    C["kunci_ejaan"], C["kunci_rapat"] = k1, k2

    induk = {k: k for k in C.konsep_id}
    doc_grup = {k: docs.get(k, frozenset()) for k in C.konsep_id}
    nama_grup = dict(zip(C.konsep_id, C.pusat_kunci))

    def akar(x):
        while induk[x] != x:
            induk[x] = induk[induk[x]]
            x = induk[x]
        return x
    log = []
    for kol in ["kunci_ejaan", "kunci_rapat"]:
        for key, g in C[~C.generik_kunci & (C[kol].str.len() >= 3)].groupby(kol, sort=False):
            if len(g) < 2:
                continue
            ids = list(g.konsep_id)          # sudah urut RS terbanyak
            for b in ids[1:]:
                ra, rb = akar(ids[0]), akar(b)
                if ra == rb:
                    continue
                why = tolak(nama_grup[ra].split(" | ")[0], nama_grup[rb].split(" | ")[0])
                if not why and doc_grup[ra] & doc_grup[rb]:
                    why = "muncul bersama di dokumen yang sama"
                log.append(dict(kunci=key, jenis_kunci=kol, konsep_a=ra, nama_a=nama_grup[ra], konsep_b=rb,
                                nama_b=nama_grup[rb], digabung=not why, alasan_tolak=why))
                if not why:
                    induk[rb] = ra
                    doc_grup[ra] = doc_grup[ra] | doc_grup[rb]
    peta = {k: akar(k) for k in induk}
    L = pd.DataFrame(log)
    L.to_csv(os.path.join(OUT, "penggabungan_ejaan.csv.gz"), index=False)

    A["konsep_id_v2"] = A.konsep_id.map(peta).fillna(A.konsep_id)
    V["konsep_id_v2"] = V.konsep_id.map(peta).fillna(V.konsep_id)
    A.to_csv(os.path.join(OUT, "anggota_v2.csv.gz"), index=False)
    V.to_csv(os.path.join(OUT, "varian_v2.csv.gz"), index=False)
    C2 = C.assign(konsep_id_v2=C.konsep_id.map(peta)).groupby("konsep_id_v2").agg(
        nama_baku=("nama_baku", "first"), nama_tampil=("nama_tampil", "first"), kategori=("kategori", "first"),
        n_konsep_v1=("konsep_id", "size"), n_kunci=("n_kunci", "sum"), n_baris=("n_baris", "sum"),
        alias=("alias", lambda s: " ;; ".join(s))).reset_index()
    C2["n_rs"] = C2.konsep_id_v2.map(V.dropna(subset=["konsep_id_v2"]).groupby("konsep_id_v2").rs_id.nunique())
    C2.sort_values("n_baris", ascending=False).to_csv(os.path.join(OUT, "konsep_v2.csv.gz"), index=False)

    # ukuran: v1 vs v2
    V["nama_norm"] = V.nama_norm_v2
    rows = [BA.ukur(V, "konsep_id", nama="nama baku v1"), BA.ukur(V, "konsep_id_v2", nama="nama baku v1.1 (gabung ejaan)")]
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(OUT, "pengukuran_v2.csv"), index=False)

    # sampel tinjau: pasangan yang digabung, hanya nama dari dokumen pengembangan
    dev = set(pd.read_csv(os.path.join(ROOT, "pilot", "eval", "gold", "dokumen_dikecualikan.csv")).dokumen_id)
    boleh = set(V[V.dokumen_id.isin(dev)].kunci.dropna())
    G = L[L.digabung & L.nama_a.isin(boleh) & L.nama_b.isin(boleh)]
    S = G.sample(min(60, len(G)), random_state=7)[["nama_a", "nama_b", "jenis_kunci"]]
    S.assign(sama_layanan="", catatan="").to_csv(os.path.join(OUT, "sampel_tinjau_gabung_ejaan.csv"), index=False)
    tol = L[~L.digabung].alasan_tolak.str.split(":").str[0].value_counts().to_dict() if len(L) else {}
    md = f"""# Nama baku v1.1: gabung konsep yang terpecah karena varian ejaan (HASIL AWAL)

Versi v1 (`out/`) tidak diubah; `gold_pasangan_v1.xlsx` tetap merujuk v1. Ketepatan penggabungan belum diukur:
`sampel_tinjau_gabung_ejaan.csv` ({len(S)} pasangan dari dokumen pengembangan) perlu dinilai manusia.

- Pasangan konsep dengan kunci ejaan sama yang diperiksa: {len(L):,}; digabung: {int(L.digabung.sum()) if len(L) else 0:,};
  ditolak: {tol}.
- Konsep: v1 {C.konsep_id.nunique():,} -> v1.1 {C2.konsep_id_v2.nunique():,}; konsep terbesar v1.1: {int(C2.n_konsep_v1.max())} konsep v1.

## Ukuran (semua baris)
{R.to_markdown(index=False)}

## Contoh penggabungan (dokumen pengembangan)
{G.head(25)[['nama_a', 'nama_b', 'jenis_kunci']].to_markdown(index=False)}

Catatan: menjalankan ulang uji banding encoder dengan label v1.1 tidak bisa dipakai sebagai bukti perbaikan, karena
labelnya sendiri yang berubah. Bukti yang sah datang dari penilaian manusia.
"""
    open(os.path.join(OUT, "LAPORAN_v2.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
