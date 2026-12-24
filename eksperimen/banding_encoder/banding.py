"""Uji banding encoder untuk mencocokkan nama layanan ke konsep nama baku -- hasil AWAL.

Encoder: TF-IDF huruf 3-5 (baseline), multilingual-e5-small, multilingual-e5-base (ONNX), SapBERT XLM-R base
(cambridgeltl/SapBERT-UMLS-2020AB-all-lang-from-XLMR, PyTorch, pooling CLS). Pembanding: cocok persis teks.

Desain (tanpa bocoran antar-RS):
- RS dibagi acak (seed tetap): 80% RS indeks, 20% RS uji. Indeks = kunci (nama konsep) yang muncul di >= 1 RS indeks.
- Kueri = kunci yang HANYA muncul di RS uji (nama baru bagi indeks). Nama yang muncul di lembar gold pasangan
  (eksperimen/nama_baku/out/gold_pasangan_v1.xlsx, kolom nama_a/nama_b) dikeluarkan dari kueri dan indeks.
- Label (SILVER): konsep dari eksperimen nama baku. Kueri "bisa dijawab" bila konsepnya punya anggota di indeks;
  selain itu jawabannya "belum ada padanannya". Catatan: konsep dibangun dengan e5-small + TF-IDF, jadi label ini
  condong menguntungkan e5-small/TF-IDF; angka ini bukan ketepatan sebenarnya (menunggu gold set).
- Sampel kueri bertingkat: <= N_JAWAB kueri bisa-dijawab dan <= N_TIDAK kueri tanpa-padanan, dibagi dua: separuh
  kalibrasi (memilih ambang skor top-1) dan separuh uji.
Ukuran: hit@1 dan hit@5 (konsep benar) pada kueri bisa-dijawab; dengan ambang: akurasi total (jawab benar atau
menolak dengan benar), presisi jawaban, porsi dijawab; AUROC skor top-1 untuk "jawaban benar" vs lainnya.

Pemakaian: python -I eksperimen/banding_encoder/banding.py <folder model hf cache> [encoder ...]
  encoder: tfidf e5small e5base sapbert (default semua). Embedding di-cache di <cache>/emb_banding/.
"""
import glob
import json
import os
import sys
import time

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import normalize as l2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
NB = os.path.join(ROOT, "eksperimen", "nama_baku", "out")
OUT = os.path.join(HERE, "out")
SEED, N_JAWAB, N_TIDAK, TOPK = 20261224, 3000, 1500, 5


def snap(cache, repo):
    p = glob.glob(os.path.join(cache, f"models--{repo.replace('/', '--')}", "snapshots", "*"))
    return p[0]


def data():
    A = pd.read_csv(os.path.join(NB, "anggota.csv.gz"), usecols=["kunci", "nama_konsep", "konsep_id"])
    V = pd.read_csv(os.path.join(NB, "varian.csv.gz"), usecols=["rs_id", "kunci", "nama_asli"]).dropna(subset=["kunci"])
    G = pd.read_excel(os.path.join(NB, "gold_pasangan_v1.xlsx"), sheet_name="nilai_pasangan", usecols=["nama_a", "nama_b"])
    gold_nama = set(G.nama_a) | set(G.nama_b)
    keluar = set(V[V.nama_asli.isin(gold_nama)].kunci)
    rng = np.random.default_rng(SEED)
    rs = np.array(sorted(V.rs_id.unique()))
    uji = set(rs[rng.permutation(len(rs))[: int(round(0.2 * len(rs)))]])
    rs_per = V.groupby("kunci").rs_id.agg(set)
    di_indeks = rs_per.map(lambda s: bool(s - uji))
    A = A[~A.kunci.isin(keluar)].copy()
    A["teks"] = A.nama_konsep.astype(str)
    I = A[A.kunci.map(di_indeks).fillna(False)].reset_index(drop=True)
    Q = A[~A.kunci.map(di_indeks).fillna(True)].copy()
    konsep_indeks = set(I.konsep_id)
    Q["bisa_dijawab"] = Q.konsep_id.isin(konsep_indeks)
    qa = Q[Q.bisa_dijawab]
    qn = Q[~Q.bisa_dijawab]
    Q = pd.concat([qa.iloc[rng.permutation(len(qa))[:N_JAWAB]], qn.iloc[rng.permutation(len(qn))[:N_TIDAK]]])
    Q = Q.iloc[rng.permutation(len(Q))].reset_index(drop=True)
    Q["bagian"] = np.where(np.arange(len(Q)) % 2 == 0, "kalibrasi", "uji")
    info = dict(rs_total=len(rs), rs_uji=len(uji), kunci_indeks=len(I), konsep_indeks=len(konsep_indeks),
                kueri_kandidat_bisa=len(qa), kueri_kandidat_tidak=len(qn), kueri_sampel=len(Q),
                kunci_keluar_gold=len(keluar))
    return I, Q, info


def emb_onnx(texts, mdir, prefix="query: ", batch=128):
    import onnxruntime as ort
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(os.path.join(mdir, "onnx", "tokenizer.json"))
    tok.enable_padding(pad_id=1, pad_token="<pad>")
    tok.enable_truncation(max_length=64)
    so = ort.SessionOptions()
    so.intra_op_num_threads = os.cpu_count()
    sess = ort.InferenceSession(os.path.join(mdir, "onnx", "model.onnx"), so)
    names = {i.name for i in sess.get_inputs()}
    out = []
    for i in range(0, len(texts), batch):
        enc = tok.encode_batch([prefix + t for t in texts[i:i + batch]])
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        feed = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in names:
            feed["token_type_ids"] = np.zeros_like(ids)
        h = sess.run(None, feed)[0]
        v = (h * mask[..., None]).sum(1) / mask.sum(1, keepdims=True)
        out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
    return np.vstack(out).astype(np.float32)


def emb_sapbert(texts, mdir, batch=128):
    import torch
    from transformers import AutoModel, AutoTokenizer
    torch.set_num_threads(os.cpu_count())
    tok = AutoTokenizer.from_pretrained(mdir)
    model = AutoModel.from_pretrained(mdir).eval()
    out = []
    with torch.inference_mode():
        for i in range(0, len(texts), batch):
            enc = tok(texts[i:i + batch], padding=True, truncation=True, max_length=32, return_tensors="pt")
            v = model(**enc).last_hidden_state[:, 0].numpy()
            out.append(v / np.linalg.norm(v, axis=1, keepdims=True))
    return np.vstack(out).astype(np.float32)


def embed(name, texts, cache, tag):
    f = os.path.join(cache, "emb_banding", f"{name}_{tag}_{len(texts)}.npy")
    if os.path.exists(f):
        return np.load(f)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    t0 = time.time()
    if name == "e5small":
        E = emb_onnx(texts, snap(cache, "intfloat/multilingual-e5-small"))
    elif name == "e5base":
        E = emb_onnx(texts, snap(cache, "intfloat/multilingual-e5-base"))
    elif name == "sapbert":
        E = emb_sapbert(texts, snap(cache, "cambridgeltl/SapBERT-UMLS-2020AB-all-lang-from-XLMR"))
    print(f"  {name} {tag}: {len(texts):,} teks, {time.time() - t0:.0f} dtk", flush=True)
    np.save(f, E)
    return E


def retrieval(name, I, Q, cache):
    ti, tq = list(I.teks), list(Q.teks)
    if name == "tfidf":
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(ti + tq)
        Ei, Eq = l2(vec.transform(ti)), l2(vec.transform(tq))
        S_all = None
    else:
        Ei, Eq = embed(name, ti, cache, "indeks"), embed(name, tq, cache, "kueri")
    top_i, top_s = [], []
    for s in range(0, len(tq), 256):
        S = Eq[s:s + 256] @ Ei.T
        S = S.toarray() if hasattr(S, "toarray") else S
        p = np.argpartition(S, -TOPK, axis=1)[:, -TOPK:]
        sv = np.take_along_axis(S, p, 1)
        o = np.argsort(-sv, axis=1)
        top_i.append(np.take_along_axis(p, o, 1))
        top_s.append(np.take_along_axis(sv, o, 1))
    return np.vstack(top_i), np.vstack(top_s)


def nilai(Q, I, ti, ts):
    kons = I.konsep_id.to_numpy()
    pred1 = kons[ti[:, 0]]
    benar1 = pred1 == Q.konsep_id.to_numpy()
    benar5 = np.array([q in set(kons[r]) for q, r in zip(Q.konsep_id, ti)])
    s1 = ts[:, 0]
    jaw = Q.bisa_dijawab.to_numpy()
    kal = (Q.bagian == "kalibrasi").to_numpy()
    best_t, best_acc = None, -1
    for t in np.unique(np.round(s1[kal], 4)):
        ok = np.where(s1[kal] >= t, benar1[kal] & jaw[kal], ~jaw[kal])
        if ok.mean() > best_acc:
            best_acc, best_t = ok.mean(), t
    u = ~kal
    dijawab = s1[u] >= best_t
    ok = np.where(dijawab, benar1[u] & jaw[u], ~jaw[u])
    target = benar1[u] & jaw[u]
    return dict(hit1_bisa_dijawab=round(100 * benar1[u & jaw].mean(), 1), hit5_bisa_dijawab=round(100 * benar5[u & jaw].mean(), 1),
                ambang=round(float(best_t), 4), akurasi_dengan_ambang=round(100 * ok.mean(), 1),
                presisi_jawaban=round(100 * target[dijawab].mean(), 1) if dijawab.any() else np.nan,
                porsi_dijawab=round(100 * dijawab.mean(), 1),
                tolak_benar_tanpa_padanan=round(100 * (~dijawab[~jaw[u]]).mean(), 1),
                auroc_skor=round(roc_auc_score(target, s1[u]), 3) if 0 < target.mean() < 1 else np.nan)


def main(cache, encoders):
    os.makedirs(OUT, exist_ok=True)
    I, Q, info = data()
    print(json.dumps(info), flush=True)
    rows = []
    # pembanding: cocok persis teks konsep
    exact = Q.teks.isin(set(I.teks)).to_numpy()
    tmap = I.drop_duplicates("teks").set_index("teks").konsep_id
    pe = Q.teks.map(tmap)
    u = (Q.bagian == "uji").to_numpy()
    jaw = Q.bisa_dijawab.to_numpy()
    okx = np.where(exact[u], (pe.to_numpy()[u] == Q.konsep_id.to_numpy()[u]) & jaw[u], ~jaw[u])
    rows.append(dict(encoder="cocok persis teks", hit1_bisa_dijawab=round(100 * (pe[u & jaw] == Q.konsep_id[u & jaw]).mean(), 1),
                     akurasi_dengan_ambang=round(100 * okx.mean(), 1), porsi_dijawab=round(100 * exact[u].mean(), 1)))
    for name in encoders:
        t0 = time.time()
        ti, ts = retrieval(name, I, Q, cache)
        r = nilai(Q, I, ti, ts)
        r = dict(encoder=name, **r, detik=round(time.time() - t0))
        print(r, flush=True)
        rows.append(r)
        pd.DataFrame(rows).to_csv(os.path.join(OUT, "hasil_banding.csv"), index=False)
    R = pd.DataFrame(rows)
    md = f"""# Uji banding encoder: nama layanan -> konsep nama baku (HASIL AWAL)

**Label: AWAL, label silver.** Konsep acuan berasal dari eksperimen nama baku yang dibangun dengan e5-small + TF-IDF,
sehingga label condong menguntungkan kedua metode itu. Angka ini bukan ketepatan sebenarnya; itu menunggu penilaian
`eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.

## Desain
{pd.Series(info).to_frame('nilai').to_markdown()}

- RS uji (20%) tidak dipakai membangun indeks; kueri = nama yang hanya muncul di RS uji. Nama di lembar gold pasangan
  dikeluarkan. Sampel bertingkat: <= {N_JAWAB} kueri bisa-dijawab + <= {N_TIDAK} kueri tanpa padanan, dibagi dua
  (kalibrasi ambang / uji). Angka di bawah dari separuh UJI.

## Hasil
{R.to_markdown(index=False)}

Kolom: hit1/hit5 = konsep benar di peringkat 1 / 5 pada kueri yang bisa dijawab; akurasi_dengan_ambang = jawaban benar
atau menolak dengan benar ("belum ada padanannya") memakai ambang skor top-1 dari separuh kalibrasi; presisi_jawaban =
porsi jawaban yang benar; tolak_benar_tanpa_padanan = porsi kueri tanpa padanan yang ditolak; auroc_skor = kemampuan
skor top-1 memisahkan jawaban benar dari lainnya.
"""
    open(os.path.join(OUT, "LAPORAN_banding_encoder_awal.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:] or ["tfidf", "e5small", "e5base", "sapbert"])
