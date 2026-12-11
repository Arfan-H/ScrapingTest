"""Kandidat padanan antar-layanan (layanan_kunci yang mungkin sama di RS berbeda) + fitur graf.

Langkah:
1. Kandidat teks: untuk setiap layanan_kunci, 6 tetangga terdekat (kosinus embedding e5-small atas kueri v2:
   nama + kamus v3 + petunjuk bagian) di dalam kategori_std yang sama; disimpan bila kosinus >= 0,85.
2. Fitur graf/struktur (tidak dipakai untuk menyaring; hanya dicatat):
   - n_dok_bersama : jumlah DOKUMEN yang memuat kedua kunci. Dua nama di dokumen yang sama hampir pasti layanan
                     berbeda (mis. SC elektif vs SC cito), jadi ini sinyal "berbeda".
   - n_rs_a, n_rs_b, n_rs_bersama
   - sama_bagian   : bagian_kanonik sama dan tidak kosong
   - selisih_indeks_harga : |indeks_a - indeks_b|, indeks = median log(harga / median harga RS yang sama untuk
                     kategori_std dan kelas yang sama); harga relatif di dalam RS, bukan harga absolut
3. Label SEMENTARA (aturan tetap, belum divalidasi; untuk menyusun sampel gold set pasangan nanti):
   kandidat_sinonim_kuat : kosinus >= 0,92, n_dok_bersama = 0, selisih_indeks <= 0,5 (atau tak diketahui)
   kandidat_sinonim      : kosinus >= 0,85, n_dok_bersama = 0
   kemungkinan_berbeda   : n_dok_bersama >= 1

Keluaran: pilot/out/pemetaan/v2/kandidat_padanan_layanan.csv.gz
Pemakaian: E5_DIR=<folder model> python -I pilot/src/kandidat_padanan.py <folder cache embedding>
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
from petakan_kode_bpk import embed_store  # noqa: E402

DS2 = os.path.join(ROOT, "pilot", "out", "dataset_v2")
OUT = os.path.join(ROOT, "pilot", "out", "pemetaan", "v2")
KNN, MIN_SIM = 6, 0.85


def main(cache):
    T = pd.read_csv(os.path.join(DS2, "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["layanan_kunci", "kategori_std", "bagian_kanonik", "rs_id", "dokumen_id", "harga", "kelas",
                             "komponen", "varian"])
    M = pd.read_csv(os.path.join(OUT, "pemetaan_kode_v2.csv.gz"), low_memory=False,
                    usecols=["layanan_kunci", "query", "kategori_std", "bagian_kanonik", "n_rs"])
    T = T[T.layanan_kunci.isin(M.layanan_kunci)]
    # indeks harga relatif di dalam RS
    H = T[(T.komponen == "total") & T.varian.isna() & (T.harga > 0)].copy()
    H["lh"] = np.log(H.harga)
    H["lr"] = H.lh - H.groupby(["rs_id", "kategori_std", "kelas"]).lh.transform("median")
    idx_h = H.groupby("layanan_kunci").lr.median()
    docs = T.groupby("layanan_kunci").dokumen_id.agg(lambda s: frozenset(s))
    rss = T.groupby("layanan_kunci").rs_id.agg(lambda s: frozenset(s))

    E = embed_store(list(M["query"].fillna(M.layanan_kunci)), cache)
    pairs = []
    for kat, g in M.groupby("kategori_std"):
        ii = g.index.to_numpy()
        X = E[ii]
        for s in range(0, len(ii), 500):
            S = X[s:s + 500] @ X.T
            for r in range(S.shape[0]):
                S[r, s + r] = -1
            k = min(KNN, len(ii) - 1)
            if k <= 0:
                continue
            nb = np.argpartition(-S, k, axis=1)[:, :k]
            sv = np.take_along_axis(S, nb, 1)
            for r in range(S.shape[0]):
                a = ii[s + r]
                for j, v in zip(nb[r], sv[r]):
                    b = ii[j]
                    if v >= MIN_SIM and a < b:
                        pairs.append((a, b, float(v)))
        print(f"  {kat}: {len(ii):,} kunci, pasangan sejauh ini {len(pairs):,}", flush=True)
    P = pd.DataFrame(pairs, columns=["ia", "ib", "sim_teks"]).drop_duplicates(["ia", "ib"])
    ka, kb = M.layanan_kunci.to_numpy()[P.ia], M.layanan_kunci.to_numpy()[P.ib]
    P["layanan_a"], P["layanan_b"] = ka, kb
    P["kategori_std"] = M.kategori_std.to_numpy()[P.ia]
    ba, bb = M.bagian_kanonik.fillna("").to_numpy()[P.ia], M.bagian_kanonik.fillna("").to_numpy()[P.ib]
    P["sama_bagian"] = (ba == bb) & (ba != "")
    P["n_dok_bersama"] = [len(docs[a] & docs[b]) for a, b in zip(ka, kb)]
    P["n_rs_a"] = [len(rss[a]) for a in ka]
    P["n_rs_b"] = [len(rss[b]) for b in kb]
    P["n_rs_bersama"] = [len(rss[a] & rss[b]) for a, b in zip(ka, kb)]
    P["selisih_indeks_harga"] = (pd.Series(ka).map(idx_h).to_numpy() - pd.Series(kb).map(idx_h).to_numpy())
    P["selisih_indeks_harga"] = P.selisih_indeks_harga.abs().round(3)
    P["sim_teks"] = P.sim_teks.round(4)
    lab = np.where(P.n_dok_bersama >= 1, "kemungkinan_berbeda",
                   np.where((P.sim_teks >= 0.92) & (P.selisih_indeks_harga.fillna(0) <= 0.5), "kandidat_sinonim_kuat",
                            "kandidat_sinonim"))
    P["label_sementara"] = lab
    cols = ["layanan_a", "layanan_b", "kategori_std", "sim_teks", "sama_bagian", "n_dok_bersama", "n_rs_a", "n_rs_b",
            "n_rs_bersama", "selisih_indeks_harga", "label_sementara"]
    P = P.sort_values("sim_teks", ascending=False)
    P[cols].to_csv(os.path.join(OUT, "kandidat_padanan_layanan.csv.gz"), index=False)
    print("pasangan:", len(P), P.label_sementara.value_counts().to_dict())


if __name__ == "__main__":
    main(sys.argv[1])
