"""Tambahan uji banding encoder: varian HIBRIDA dan ANALISIS JENIS GALAT -- hasil AWAL (label silver).

Memakai data, pembagian RS, sampel kueri, dan embedding yang sama dengan banding.py (cache <cache>/emb_banding/).
1. Hibrida = w x kosinus encoder + (1 - w) x kosinus TF-IDF huruf, w dipilih dari {0,2..0,8} pada separuh KALIBRASI
   (hit@1), dilaporkan pada separuh UJI dengan ukuran yang sama seperti banding.py.
2. Jenis galat (separuh uji, kueri bisa-dijawab): benar di keduanya / hanya TF-IDF / hanya encoder / salah di keduanya.
   Tiap jawaban salah diberi jenis otomatis dengan membandingkan nama kueri dan nama tebakan:
     beda angka / beda kata kontras / beda kata satu sisi / beda analit-spesimen   (penjaga eksperimen nama baku)
     ejaan sangat mirip (kosinus huruf >= 0,8)  -> kemungkinan label silver yang keliru atau konsep yang terpecah
     ejaan agak mirip (0,6 - 0,8)                -> sering varian ejaan/OCR yang konsepnya terpecah; perlu dicek manusia
     makna berbeda (< 0,6)                       -> salah pilih layanan lain
   Contoh nama hanya diambil dari kunci yang muncul di dokumen pengembangan.
Pemakaian: python -I eksperimen/banding_encoder/hibrida_galat.py <folder model hf cache> [encoder ...]
"""
import os
import sys

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize as l2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "nama_baku"))
import banding as B  # noqa: E402
from bangun_nama_baku import tolak  # noqa: E402

OUT = os.path.join(HERE, "out")
BOBOT = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]


def top(Sfun, nq, k=B.TOPK):
    ti, ts = [], []
    for s in range(0, nq, 256):
        S = Sfun(s, min(s + 256, nq))
        p = np.argpartition(S, -k, axis=1)[:, -k:]
        sv = np.take_along_axis(S, p, 1)
        o = np.argsort(-sv, axis=1)
        ti.append(np.take_along_axis(p, o, 1))
        ts.append(np.take_along_axis(sv, o, 1))
    return np.vstack(ti), np.vstack(ts)


def jenis(q, p, cs):
    r = tolak(q.split(" | ")[0], p.split(" | ")[0])
    if r:
        return r.split(":")[0]
    return "ejaan sangat mirip" if cs >= 0.8 else ("ejaan agak mirip" if cs >= 0.6 else "makna berbeda")


def main(cache, encoders):
    I, Q, info = B.data()
    ti_txt, tq_txt = list(I.teks), list(Q.teks)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(ti_txt + tq_txt)
    Ti, Tq = l2(vec.transform(ti_txt)).tocsr(), l2(vec.transform(tq_txt)).tocsr()
    kons = I.konsep_id.to_numpy()
    kal = (Q.bagian == "kalibrasi").to_numpy()
    jaw = Q.bisa_dijawab.to_numpy()
    dev = set(pd.read_csv(os.path.join(ROOT, "pilot", "eval", "gold", "dokumen_dikecualikan.csv")).dokumen_id)
    V = pd.read_csv(os.path.join(B.NB, "varian.csv.gz"), usecols=["dokumen_id", "kunci"])
    boleh = set(V[V.dokumen_id.isin(dev)].kunci)

    t_i, t_s = top(lambda a, b: (Tq[a:b] @ Ti.T).toarray(), len(Q))
    benar_tf = kons[t_i[:, 0]] == Q.konsep_id.to_numpy()
    rows, galat, contoh = [], [], []
    for name in encoders:
        f_i = os.path.join(cache, "emb_banding", f"{name}_indeks_{len(I)}.npy")
        f_q = os.path.join(cache, "emb_banding", f"{name}_kueri_{len(Q)}.npy")
        if not (os.path.exists(f_i) and os.path.exists(f_q)):
            print("lewati (embedding belum ada):", name)
            continue
        Ei, Eq = np.load(f_i), np.load(f_q)
        # 1. hibrida: pilih w di separuh kalibrasi
        best = None
        for w in BOBOT:
            hi, hs = top(lambda a, b: w * (Eq[a:b] @ Ei.T) + (1 - w) * (Tq[a:b] @ Ti.T).toarray(), len(Q))
            h1 = (kons[hi[:, 0]] == Q.konsep_id.to_numpy())[kal & jaw].mean()
            if best is None or h1 > best[0]:
                best = (h1, w, hi, hs)
        _, w, hi, hs = best
        r = B.nilai(Q, I, hi, hs)
        rows.append(dict(encoder=f"hibrida {name} (w={w})", **r))
        # 2. jenis galat: encoder murni vs TF-IDF
        e_i, e_s = top(lambda a, b: Eq[a:b] @ Ei.T, len(Q))
        benar_e = kons[e_i[:, 0]] == Q.konsep_id.to_numpy()
        u = ~kal & jaw
        kat = np.select([benar_tf & benar_e, benar_tf & ~benar_e, ~benar_tf & benar_e], ["benar di keduanya", f"hanya tfidf benar", f"hanya {name} benar"], "salah di keduanya")
        galat.append(pd.Series(kat[u]).value_counts().rename(name))
        for metode, idx, benar in [("tfidf", t_i, benar_tf), (name, e_i, benar_e)]:
            for qi in np.where(u & ~benar)[0]:
                q, p = Q.teks.iat[qi], I.teks.iat[idx[qi, 0]]
                cs = float(Tq[qi].multiply(Ti[idx[qi, 0]]).sum())
                contoh.append(dict(metode=metode, pembanding=name, kueri=q, tebakan=p, jenis=jenis(q, p, cs),
                                   boleh_tampil=Q.kunci.iat[qi] in boleh and I.kunci.iat[idx[qi, 0]] in boleh))
    R = pd.DataFrame(rows)
    G = pd.concat(galat, axis=1).fillna(0).astype(int) if galat else pd.DataFrame()
    C = pd.DataFrame(contoh)
    R.to_csv(os.path.join(OUT, "hasil_hibrida.csv"), index=False)
    C.drop(columns="boleh_tampil").to_csv(os.path.join(OUT, "galat_per_kueri.csv"), index=False)
    J = C.drop_duplicates(["metode", "kueri"]).groupby(["metode", "jenis"]).size().unstack(fill_value=0) if len(C) else pd.DataFrame()
    ex = []
    for (m, j), g in C[C.boleh_tampil].drop_duplicates(["metode", "kueri"]).groupby(["metode", "jenis"]):
        for r in g.head(3).itertuples():
            ex.append(f"| {m} | {j} | {r.kueri.replace('|', '/')} | {r.tebakan.replace('|', '/')} |")
    md = f"""# Hibrida dan jenis galat (HASIL AWAL, label silver)

Data, pembagian RS, dan sampel kueri sama dengan `LAPORAN_banding_encoder_awal.md`. Bobot hibrida w dipilih di separuh
kalibrasi; angka dari separuh uji.

## Hibrida (w x encoder + (1 - w) x TF-IDF)
{R.to_markdown(index=False) if len(R) else '(belum ada embedding encoder)'}

## Siapa benar di mana (separuh uji, kueri bisa-dijawab)
{G.to_markdown() if len(G) else '-'}

## Jenis galat (jawaban peringkat 1 yang salah)
{J.to_markdown() if len(J) else '-'}

Tafsiran jenis: "beda angka / kata kontras / satu sisi / analit" = memilih layanan yang mirip tetapi berbeda (galat
nyata); "ejaan sangat mirip" (kemiripan huruf >= 0,8) = tebakan hampir sama tulisannya dengan kueri, jadi kemungkinan label
silver (konsep) yang terpecah, bukan galat encoder; "ejaan agak mirip" (0,6-0,8) = sering varian ejaan/OCR, perlu dicek;
"makna berbeda" (< 0,6) = salah pilih layanan lain.

## Contoh (hanya nama dari dokumen pengembangan)
| metode | jenis | kueri | tebakan |
|---|---|---|---|
""" + "\n".join(ex) + "\n"
    open(os.path.join(OUT, "LAPORAN_hibrida_galat_awal.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or ["e5small", "e5base", "sapbert"])
