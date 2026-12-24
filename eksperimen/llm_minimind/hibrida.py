"""Gabungan TF-IDF NN + fallback, ambang dipilih di RS VALIDASI, diterapkan ke RS UJI (out/hasil_uji.csv.gz).

  H-aturan : tetangga TF-IDF bila skor >= ambang, selain itu nama_norm_v2 (normalisasi.py)  -- tanpa LLM
  H-LLM    : tetangga TF-IDF bila skor >= ambang, selain itu keluaran LLM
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
from evaluasi import generate_greedy, sama, teks_user, urai  # noqa: E402
from latih import KONFIG, MiniMindConfig, MiniMindForCausalLM, tok_  # noqa: E402

torch.set_num_threads(os.cpu_count())
U = pd.read_csv(os.path.join(HERE, "data", "pasangan_sft.csv.gz"), keep_default_na=False)
L = U[U.split == "latih"].drop_duplicates(["nama_asli", "judul_bagian", "nama_baku"]).reset_index(drop=True)
V = U[U.split == "val"].drop_duplicates(["nama_asli", "judul_bagian"]).sample(6000, random_state=0).reset_index(drop=True)
T = pd.read_csv(os.path.join(HERE, "out", "hasil_uji.csv.gz"), keep_default_na=False)

vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=True, sublinear_tf=True, min_df=2)
XL = vec.fit_transform(L.nama_asli)
Xq = vec.transform(V.nama_asli)
best, sim = np.zeros(len(V), int), np.zeros(len(V))
for s in range(0, len(V), 500):
    S = (Xq[s:s + 500] @ XL.T).toarray()
    best[s:s + 500] = S.argmax(1); sim[s:s + 500] = S.max(1)
V["tfidf_baku"], V["tfidf_kat"], V["tfidf_sim"] = L.nama_baku.values[best], L.kategori.values[best], sim
tok = tok_()
model = MiniMindForCausalLM(MiniMindConfig(**KONFIG))
model.load_state_dict(torch.load(os.path.join(HERE, "model", "sft.pt"), map_location="cpu")); model.eval()
P = [urai(r) for r in generate_greedy(model, tok, [teks_user(n, j) for n, j in zip(V.nama_asli, V.judul_bagian)])]
V["llm_baku"], V["llm_kat"] = [p[0] for p in P], [p[1] for p in P]
V["aturan_baku"] = V.nama_norm_v2


def akurasi(df, tau, fb):
    pred = np.where(df.tfidf_sim >= tau, df.tfidf_baku, df[f"{fb}_baku"])
    return float(np.mean([sama(a, b) for a, b in zip(pred, df.nama_baku)]))


hasil = {"n_val": len(V)}
grid = np.round(np.arange(0.50, 1.001, 0.01), 2)
for fb in ["aturan", "llm"]:
    acc = [akurasi(V, t, fb) for t in grid]
    tau = float(grid[int(np.argmax(acc))])
    seen = T.konsep_dilihat.astype(str) == "True"
    hasil[f"H-{fb}"] = {"ambang_dari_val": tau, "akurasi_val": round(max(acc) * 100, 1),
                        "uji_semua": round(akurasi(T, tau, fb) * 100, 1),
                        "uji_konsep_dilihat": round(akurasi(T[seen], tau, fb) * 100, 1),
                        "uji_konsep_baru": round(akurasi(T[~seen], tau, fb) * 100, 1),
                        "porsi_uji_pakai_tfidf": round(float((T.tfidf_sim >= tau).mean()) * 100, 1)}
hasil["val_tunggal"] = {m: round(float(np.mean([sama(a, b) for a, b in zip(V[f"{m}_baku"], V.nama_baku)])) * 100, 1)
                        for m in ["llm", "tfidf", "aturan"]}
json.dump(hasil, open(os.path.join(HERE, "out", "metrik_hibrida.json"), "w"), indent=1)
print(json.dumps(hasil, indent=1))
