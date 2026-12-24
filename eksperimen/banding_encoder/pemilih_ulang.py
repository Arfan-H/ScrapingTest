"""Pemilih ulang berbasis penjaga pada uji banding encoder -- hasil AWAL (label silver).

Data, pembagian RS, sampel kueri, separuh kalibrasi/uji, dan embedding sama dengan banding.py / hibrida_galat.py.
Untuk tiap kueri diambil K kandidat teratas (default 5) dari sebuah pengurut (TF-IDF, e5-small, atau hibrida
0,8 x e5-small + 0,2 x TF-IDF). Kandidat yang ditolak penjaga dicoret, lalu dipilih kandidat tersisa dengan skor
tertinggi. Bila semua kandidat dicoret, jawabannya "konsep baru" (belum ada padanannya).
Penjaga = penjaga eksperimen nama baku (angka berbeda, kata satu sisi, kata kontras, analit/spesimen satu sisi),
dengan satu perubahan: token modalitas (ct, mri, usg, rontgen, foto) hanya dihitung kontras bila KEDUA nama memuat
modalitas dan modalitasnya berbeda; modalitas yang hanya ada di satu nama tidak membuat kandidat dicoret.
Ambang "belum ada padanan" dikalibrasi ulang di separuh kalibrasi; semua angka dari separuh uji.
Catatan: label silver dibangun dengan penjaga yang sama, jadi sebagian kenaikan mengikuti cara label dibuat.
Pemakaian: python -I eksperimen/banding_encoder/pemilih_ulang.py <folder model hf cache>
"""
import os
import sys

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import normalize as l2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "nama_baku"))
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "acuan_normalisasi"))
import banding as B  # noqa: E402
import bangun_acuan as BA  # noqa: E402
from bangun_nama_baku import ANALIT, BERTENTANGAN_EXTRA, seragam  # noqa: E402
from hibrida_galat import top  # noqa: E402

OUT = os.path.join(HERE, "out")
MODALITAS = {"ct", "mri", "usg", "rontgen", "foto"}
W = 0.8


def tolak_rr(a, b):
    a, b = seragam(a.split(" | ")[0]), seragam(b.split(" | ")[0])
    ta, tb = BA.toks(a), BA.toks(b)
    da, db = ta - tb, tb - ta
    if (da | db) & ANALIT:
        return "analit/spesimen satu sisi"
    if any(any(c.isdigit() for c in t) for t in da | db):
        return "angka berbeda"
    if (da | db) & BA.SATU_SISI:
        return "kata satu sisi"
    for g in BA.KONTRAS + BERTENTANGAN_EXTRA:
        if (ta & g) != (tb & g) and ((da | db) & g):
            if g == MODALITAS and not (ta & g and tb & g):
                continue
            return "kata kontras"
    return ""


def pilih_ulang(Q, I, ti, ts):
    qi_txt, ii_txt = Q.teks.to_numpy(), I.teks.to_numpy()
    idx = np.full(len(Q), -1)
    sc = np.full(len(Q), -np.inf)
    for q in range(len(Q)):
        for j in range(ti.shape[1]):
            if not tolak_rr(qi_txt[q], ii_txt[ti[q, j]]):
                idx[q], sc[q] = ti[q, j], ts[q, j]
                break
    return idx, sc


def nilai(Q, I, idx, sc):
    kons = I.konsep_id.to_numpy()
    ada = idx >= 0
    benar = ada & (np.where(ada, kons[np.maximum(idx, 0)], -1) == Q.konsep_id.to_numpy())
    jaw = Q.bisa_dijawab.to_numpy()
    kal = (Q.bagian == "kalibrasi").to_numpy()
    s = np.where(ada, sc, -9.0)
    best_t, best_acc = None, -1
    for t in np.unique(np.round(s[kal & ada], 4)):
        d = ada[kal] & (s[kal] >= t)
        ok = np.where(d, benar[kal] & jaw[kal], ~jaw[kal]).mean()
        if ok > best_acc:
            best_acc, best_t = ok, t
    u = ~kal
    d = ada[u] & (s[u] >= best_t)
    ok = np.where(d, benar[u] & jaw[u], ~jaw[u])
    tgt = benar[u] & jaw[u]
    return dict(hit1_bisa_dijawab=round(100 * benar[u & jaw].mean(), 1), ambang=round(float(best_t), 4),
                akurasi_dengan_ambang=round(100 * ok.mean(), 1), presisi_jawaban=round(100 * tgt[d].mean(), 1),
                porsi_dijawab=round(100 * d.mean(), 1), tolak_benar_tanpa_padanan=round(100 * (~d[~jaw[u]]).mean(), 1),
                auroc_skor=round(roc_auc_score(tgt, s[u]), 3),
                semua_kandidat_dicoret=round(100 * (~ada[u]).mean(), 1)), benar


def main(cache):
    I, Q, info = B.data()
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(list(I.teks) + list(Q.teks))
    Ti, Tq = l2(vec.transform(list(I.teks))).tocsr(), l2(vec.transform(list(Q.teks))).tocsr()
    Ei = np.load(os.path.join(cache, "emb_banding", f"e5small_indeks_{len(I)}.npy"))
    Eq = np.load(os.path.join(cache, "emb_banding", f"e5small_kueri_{len(Q)}.npy"))
    pengurut = {"tfidf": lambda a, b: (Tq[a:b] @ Ti.T).toarray(),
                "e5small": lambda a, b: Eq[a:b] @ Ei.T,
                f"hibrida e5small+tfidf (w={W})": lambda a, b: W * (Eq[a:b] @ Ei.T) + (1 - W) * (Tq[a:b] @ Ti.T).toarray()}
    u_jaw = ((Q.bagian == "uji") & Q.bisa_dijawab).to_numpy()
    rows, contoh = [], []
    dev = set(pd.read_csv(os.path.join(ROOT, "pilot", "eval", "gold", "dokumen_dikecualikan.csv")).dokumen_id)
    V = pd.read_csv(os.path.join(B.NB, "varian.csv.gz"), usecols=["dokumen_id", "kunci"])
    boleh = set(V[V.dokumen_id.isin(dev)].kunci)
    for nama, fn in pengurut.items():
        for K in [5, 10]:
            ti, ts = top(fn, len(Q), k=K)
            sebelum, b0 = nilai(Q, I, ti[:, 0], ts[:, 0])
            idx, sc = pilih_ulang(Q, I, ti, ts)
            sesudah, b1 = nilai(Q, I, idx, sc)
            jadi_benar, jadi_salah = int((~b0 & b1 & u_jaw).sum()), int((b0 & ~b1 & u_jaw).sum())
            if K == 5:
                rows.append(dict(pengurut=nama, K=K, tahap="sebelum", **sebelum))
            rows.append(dict(pengurut=nama, K=K, tahap="sesudah pemilih ulang", **sesudah,
                             salah_jadi_benar=jadi_benar, benar_jadi_salah=jadi_salah))
            if K == 5 and nama.startswith("hibrida"):
                for q in np.where(u_jaw & (b0 != b1))[0]:
                    a, b_, c = Q.kunci.iat[q], I.kunci.iat[ti[q, 0]], I.kunci.iat[idx[q]] if idx[q] >= 0 else None
                    contoh.append(dict(arah="salah jadi benar" if b1[q] else "benar jadi salah", kueri=Q.teks.iat[q],
                                       sebelum=I.teks.iat[ti[q, 0]], sesudah=I.teks.iat[idx[q]] if idx[q] >= 0 else "(konsep baru)",
                                       alasan_coret=tolak_rr(Q.teks.iat[q], I.teks.iat[ti[q, 0]]),
                                       boleh_tampil=a in boleh and b_ in boleh and (c is None or c in boleh)))
            print(nama, K, sesudah, jadi_benar, jadi_salah, flush=True)
    R = pd.DataFrame(rows)
    C = pd.DataFrame(contoh)
    R.to_csv(os.path.join(OUT, "hasil_pemilih_ulang.csv"), index=False)
    C.drop(columns="boleh_tampil").to_csv(os.path.join(OUT, "pemilih_ulang_perubahan.csv"), index=False)
    alasan = C[C.arah == "salah jadi benar"].alasan_coret.value_counts().to_dict() if len(C) else {}
    ex = C[C.boleh_tampil].groupby("arah").head(8) if len(C) else C
    kol = ["pengurut", "K", "tahap", "hit1_bisa_dijawab", "akurasi_dengan_ambang", "auroc_skor", "presisi_jawaban",
           "porsi_dijawab", "tolak_benar_tanpa_padanan", "semua_kandidat_dicoret", "salah_jadi_benar", "benar_jadi_salah"]
    md = f"""# Pemilih ulang berbasis penjaga (HASIL AWAL, label silver)

Data dan sampel sama dengan `LAPORAN_banding_encoder_awal.md` (separuh uji: kueri bisa-dijawab dan tanpa padanan).
K kandidat teratas -> kandidat yang ditolak penjaga dicoret -> kandidat tersisa terbaik, atau "konsep baru" bila
semua dicoret. Token modalitas (ct/mri/usg/rontgen/foto) hanya dihitung kontras bila kedua nama memuat modalitas
yang berbeda. Ambang "belum ada padanan" dikalibrasi ulang di separuh kalibrasi.

**Catatan penting:** label silver dibangun dengan penjaga yang sama, jadi sebagian kenaikan mengikuti cara label
dibuat. Angka yang bisa dikutip menunggu penilaian `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.

## Hasil
{R[[k for k in kol if k in R.columns]].to_markdown(index=False)}

`salah_jadi_benar` / `benar_jadi_salah` = jumlah kueri bisa-dijawab (separuh uji) yang berubah status peringkat 1.
Alasan coret pada kueri yang menjadi benar (hibrida, K=5): {alasan}

## Contoh perubahan (hibrida, K=5; hanya nama dari dokumen pengembangan)
{ex[['arah', 'kueri', 'sebelum', 'sesudah', 'alasan_coret']].to_markdown(index=False) if len(ex) else '-'}
"""
    open(os.path.join(OUT, "LAPORAN_pemilih_ulang_awal.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main(sys.argv[1])
