"""Evaluasi ulang terhadap NAMA BAKU v1.1 (eksperimen/nama_baku/out_v2/, gabung varian ejaan), berdampingan dengan v1.

LLM TIDAK dilatih ulang (masih target v1). Dua varian LLM:
  llm       : keluaran apa adanya (out/hasil_uji.csv.gz)
  llm_peta  : nama baku v1 hasil LLM dipetakan ke nama baku v1.1 memakai kamus dari baris LATIH saja
TF-IDF NN mengambil label v1.1 dari tetangga latihnya. Ambang hibrida dipilih ulang di RS validasi per versi acuan.
Metrik:
  baku_tepat  : string nama baku sama persis dengan acuan
  konsep_tepat: keluaran sama dengan nama baku acuan ATAU dengan salah satu kunci/nama baku konsep acuan (longgar;
                kamus kunci->konsep dipakai hanya untuk MENILAI, tidak untuk memprediksi)
Keluaran: out/metrik_v11.json, out/hasil_uji_v11.csv.gz, out/hasil_val_llm.csv.gz
"""
import json
import os
import sys

import numpy as np
import pandas as pd
import torch
from sklearn.feature_extraction.text import TfidfVectorizer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from evaluasi import generate_greedy, teks_user, urai  # noqa: E402
from latih import KONFIG, MiniMindConfig, MiniMindForCausalLM, tok_  # noqa: E402
from siapkan_data import NB, tanpa_harga  # noqa: E402

OUT = os.path.join(HERE, "out")
TAU_GRID = np.round(np.arange(0.50, 1.001, 0.01), 2)


def nrm(s):
    return pd.Series(s).astype(str).str.strip().str.lower().str.replace(r"\s+", " ", regex=True).values


def main():
    torch.set_num_threads(os.cpu_count())
    # ---------- acuan v1 dan v1.1 ----------
    A1 = pd.read_csv(os.path.join(NB, "out", "anggota.csv.gz"), usecols=["kunci", "konsep_id"])
    K1 = pd.read_csv(os.path.join(NB, "out", "konsep.csv.gz"), usecols=["konsep_id", "nama_baku", "kategori"])
    A2 = pd.read_csv(os.path.join(NB, "out_v2", "anggota_v2.csv.gz"), usecols=["kunci", "konsep_id", "konsep_id_v2"])
    K2 = pd.read_csv(os.path.join(NB, "out_v2", "konsep_v2.csv.gz"), usecols=["konsep_id_v2", "nama_baku", "kategori"])
    peta12 = A2.drop_duplicates("konsep_id").set_index("konsep_id").konsep_id_v2
    K2i = K2.set_index("konsep_id_v2")
    kamus = {  # string -> konsep (untuk MENILAI saja)
        "v1": {**dict(zip(nrm(K1.nama_baku.map(tanpa_harga)), K1.konsep_id)), **dict(zip(nrm(A1.kunci), A1.konsep_id))},
        "v1.1": {**dict(zip(nrm(K2.nama_baku.map(tanpa_harga)), K2.konsep_id_v2)), **dict(zip(nrm(A2.kunci), A2.konsep_id_v2))},
    }

    U = pd.read_csv(os.path.join(HERE, "data", "pasangan_sft.csv.gz"), keep_default_na=False)
    L = U[U.split == "latih"].drop_duplicates(["nama_asli", "judul_bagian", "nama_baku"]).reset_index(drop=True)
    V = U[U.split == "val"].drop_duplicates(["nama_asli", "judul_bagian"]).sample(6000, random_state=0).reset_index(drop=True)
    T = pd.read_csv(os.path.join(OUT, "hasil_uji.csv.gz"), keep_default_na=False)

    def beri_v11(df):
        df["id_v1"] = df.konsep_id
        df["id_v1.1"] = df.konsep_id.map(peta12)
        df["baku_v1"], df["kat_v1"] = df.nama_baku, df.kategori
        df["baku_v1.1"] = df["id_v1.1"].map(K2i.nama_baku).map(tanpa_harga)
        df["kat_v1.1"] = df["id_v1.1"].map(K2i.kategori)
    for df in (L, V, T):
        beri_v11(df)

    # ---------- TF-IDF NN (setelan sama dengan evaluasi.py) ----------
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=True, sublinear_tf=True, min_df=2)
    XL = vec.fit_transform(L.nama_asli)

    def nn(qs):
        Xq = vec.transform(qs)
        best, sim = np.zeros(Xq.shape[0], int), np.zeros(Xq.shape[0])
        for s in range(0, Xq.shape[0], 500):
            S = (Xq[s:s + 500] @ XL.T).toarray()
            best[s:s + 500] = S.argmax(1); sim[s:s + 500] = S.max(1)
        return best, sim
    for df in (T, V):
        b, sim = nn(df.nama_asli)
        df["tfidf_sim"] = sim
        for v in ("v1", "v1.1"):
            df[f"tfidf_baku_{v}"], df[f"tfidf_kat_{v}"] = L[f"baku_{v}"].values[b], L[f"kat_{v}"].values[b]
    print("TF-IDF selesai", flush=True)

    # ---------- LLM pada validasi (untuk ambang hibrida) ----------
    pv = os.path.join(OUT, "hasil_val_llm.csv.gz")
    if os.path.exists(pv):
        V["llm_baku"] = pd.read_csv(pv, keep_default_na=False).llm_baku.values
    else:
        tok = tok_()
        model = MiniMindForCausalLM(MiniMindConfig(**KONFIG))
        model.load_state_dict(torch.load(os.path.join(HERE, "model", "sft.pt"), map_location="cpu")); model.eval()
        V["llm_baku"] = [urai(r)[0] for r in generate_greedy(model, tok, [teks_user(n, j) for n, j in zip(V.nama_asli, V.judul_bagian)])]
        V[["nama_asli", "judul_bagian", "llm_baku"]].to_csv(pv, index=False)
    V["aturan_baku"] = V.nama_norm_v2

    # ---------- LLM dipetakan v1 -> v1.1 (kamus dari baris LATIH saja) ----------
    pl = (L.groupby(["baku_v1", "baku_v1.1"]).size().reset_index(name="n")
          .sort_values("n", ascending=False).drop_duplicates("baku_v1").set_index("baku_v1")["baku_v1.1"])
    peta_latih = dict(zip(nrm(pl.index), pl.values))
    for df in (T, V):
        df["llm_peta_baku"] = [peta_latih.get(k, x) for k, x in zip(nrm(df.llm_baku), df.llm_baku)]

    # ---------- metrik ----------
    def benar(pred, df, v, longgar=False):
        p, r = nrm(pred), nrm(df[f"baku_{v}"])
        ok = p == r
        if longgar:
            k = kamus[v]
            ok = ok | np.array([k.get(x) == i for x, i in zip(p, df[f"id_{v}"])])
        return ok

    def prediksi(df, m, v, tau=None):
        if m == "llm":
            return df.llm_baku.values
        if m == "llm_peta":
            return df.llm_peta_baku.values
        if m == "tfidf":
            return df[f"tfidf_baku_{v}"].values
        if m == "aturan":
            return df.aturan_baku.values
        fb = {"H-aturan": "aturan_baku", "H-llm": "llm_baku" if v == "v1" else "llm_peta_baku"}[m]
        return np.where(df.tfidf_sim >= tau, df[f"tfidf_baku_{v}"], df[fb])

    metode = ["tfidf", "aturan", "H-aturan", "llm", "llm_peta", "H-llm"]
    M = {"catatan": "LLM dilatih dengan target v1 (tidak dilatih ulang); llm_peta = keluaran LLM dipetakan v1->v1.1 "
                    "dengan kamus dari baris latih. Persen.", "n_uji": int(len(T))}
    rng = np.random.default_rng(0)
    for v in ("v1", "v1.1"):
        tau = {}
        for m in ("H-aturan", "H-llm"):
            acc = [benar(prediksi(V, m, v, t), V, v).mean() for t in TAU_GRID]
            tau[m] = float(TAU_GRID[int(np.argmax(acc))])
        dikenal = T[f"id_{v}"].isin(set(L[f"id_{v}"]))
        R = {"ambang_dari_val": tau, "porsi_konsep_dikenal": round(float(dikenal.mean()) * 100, 1)}
        ok = {}
        for m in metode:
            if m == "llm_peta" and v == "v1":
                continue
            pr = prediksi(T, m, v, tau.get(m))
            ok[m] = benar(pr, T, v)
            okl = benar(pr, T, v, longgar=True)
            R[m] = {"baku_tepat": round(ok[m].mean() * 100, 1),
                    "baku_tepat_dikenal": round(ok[m][dikenal.values].mean() * 100, 1),
                    "baku_tepat_baru": round(ok[m][~dikenal.values].mean() * 100, 1),
                    "konsep_tepat_longgar": round(okl.mean() * 100, 1),
                    "konsep_tepat_longgar_dikenal": round(okl[dikenal.values].mean() * 100, 1)}
            T[f"ok_{m}_{v}"] = ok[m]
        for m, kol in (("llm", "llm_kat"), ("tfidf", f"tfidf_kat_{v}")):
            kk = nrm(T[kol]) == nrm(T[f"kat_{v}"])
            R[m]["kategori_tepat"] = round(kk.mean() * 100, 1)
            R[m]["kategori_tepat_dikenal"] = round(kk[dikenal.values].mean() * 100, 1)
        # bootstrap per RS
        terbaik = "llm" if v == "v1" else "llm_peta"
        g = pd.DataFrame({k: ok[k] for k in ok}).assign(rs=T.rs_id.values).groupby("rs")
        s, c = g.sum(), g.size().values
        R["bootstrap_RS_selisih_pp"] = {}
        for lawan in ("tfidf", "H-aturan", "H-llm"):
            d = []
            for _ in range(2000):
                k = rng.integers(0, len(c), len(c))
                d.append((s[terbaik].values[k].sum() - s[lawan].values[k].sum()) / c[k].sum())
            R["bootstrap_RS_selisih_pp"][f"{terbaik} - {lawan}"] = [round(float(np.percentile(d, q)) * 100, 1) for q in (2.5, 50, 97.5)]
        per = s.div(c, axis=0)
        R["rs_menang"] = {f"{terbaik} > H-aturan": int((per[terbaik] > per["H-aturan"]).sum()),
                          f"H-aturan > {terbaik}": int((per["H-aturan"] > per[terbaik]).sum()), "n_rs": int(len(c))}
        M[v] = R
    # baris yang labelnya berubah v1 -> v1.1
    ub = nrm(T["baku_v1"]) != nrm(T["baku_v1.1"])
    M["label_berubah"] = {"n": int(ub.sum()), "pct": round(float(ub.mean()) * 100, 1),
                          **{m: {"v1": round(T.loc[ub, f"ok_{m}_v1"].mean() * 100, 1),
                                 "v1.1": round(T.loc[ub, f"ok_{m}_v1.1"].mean() * 100, 1)}
                             for m in ("tfidf", "aturan", "H-aturan", "llm", "H-llm")}}
    M["label_berubah"]["llm_peta"] = {"v1.1": round(T.loc[ub, "ok_llm_peta_v1.1"].mean() * 100, 1)}
    json.dump(M, open(os.path.join(OUT, "metrik_v11.json"), "w"), indent=1, ensure_ascii=False)
    kol = ["rs_id", "dokumen_id", "nama_asli", "judul_bagian", "id_v1", "baku_v1", "id_v1.1", "baku_v1.1", "kat_v1.1",
           "llm_baku", "llm_peta_baku", "llm_kat", "tfidf_sim", "tfidf_baku_v1.1", "tfidf_kat_v1.1", "aturan_baku"]
    T[kol].to_csv(os.path.join(OUT, "hasil_uji_v11.csv.gz"), index=False)
    print(json.dumps(M, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
