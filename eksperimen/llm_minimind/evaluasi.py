"""Evaluasi LLM MiniMind vs baseline TF-IDF nearest neighbour pada RS UJI, probe singkatan, dan label awal gold.

  python evaluasi.py [--model model/sft.pt] [--n_uji 0]

Keluaran di out/: hasil_uji.csv.gz, metrik.json, probe_singkatan.csv, label_awal_gold_pasangan_v1.xlsx
"""
import argparse
import difflib
import json
import os
import re
import sys
import time

import numpy as np
import pandas as pd
import torch
from sklearn.feature_extraction.text import TfidfVectorizer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from latih import KONFIG, MD, MiniMindConfig, MiniMindForCausalLM, prompt_user, tok_  # noqa: E402
from siapkan_data import NB, singkatan, tanpa_harga  # noqa: E402

OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)


def teks_user(nama, judul):
    return f"Normalisasi nama layanan RS.\nBagian: {judul or '-'}\nNama: {nama}"


def urai(s):
    p = [x.strip() for x in s.split("|")]
    baku = p[0] if p else ""
    kat = p[1] if len(p) > 1 else ""
    sk = p[2].replace("singkatan:", "").strip() if len(p) > 2 else ""
    return baku, kat, sk


@torch.no_grad()
def generate_greedy(model, tok, users, maks_baru=64, bs=96):
    """Greedy + KV cache; batch dikelompokkan per panjang prompt yang SAMA (tanpa padding -> tanpa mask)."""
    enc = [tok(prompt_user(u), add_special_tokens=False).input_ids for u in users]
    hasil = [None] * len(users)
    by_len = {}
    for i, e in enumerate(enc):
        by_len.setdefault(len(e), []).append(i)
    eos = tok.eos_token_id
    for L, idxs in by_len.items():
        for s in range(0, len(idxs), bs):
            ids = idxs[s:s + bs]
            x = torch.tensor([enc[i] for i in ids])
            out = model(x, use_cache=True)
            past = out.past_key_values
            nxt = out.logits[:, -1].argmax(-1)
            gen = [nxt]
            done = nxt.eq(eos)
            for _ in range(maks_baru - 1):
                if done.all():
                    break
                out = model(nxt[:, None], past_key_values=past, use_cache=True)
                past = out.past_key_values
                nxt = out.logits[:, -1].argmax(-1)
                nxt = torch.where(done, torch.full_like(nxt, eos), nxt)
                gen.append(nxt); done |= nxt.eq(eos)
            G = torch.stack(gen, 1).tolist()
            for k, i in enumerate(ids):
                g = G[k]
                g = g[:g.index(eos)] if eos in g else g
                hasil[i] = tok.decode(g, skip_special_tokens=True).strip()
    return hasil


def sama(a, b):
    return re.sub(r"\s+", " ", str(a).strip().lower()) == re.sub(r"\s+", " ", str(b).strip().lower())


def mirip(a, b):
    return difflib.SequenceMatcher(None, str(a), str(b)).ratio()


RX_ANGKA = re.compile(r"\d+")


def angka(s):
    """Angka bermakna dalam nama ternormalisasi (nomor urut di awal nama diabaikan)."""
    return sorted(RX_ANGKA.findall(re.sub(r"^\s*\d+[.)]?\s+", "", str(s))))


def label_gold(model, tok, vec, L, nn):
    """Label AWAL untuk 200 pasangan gold (nama gold tidak pernah dilatih). Disimpan terpisah; lembar asli tidak diubah.

    Aturan di atas nama hasil normalisasi LLM (bukan kesamaan persis saja, yang terlalu ketat):
      sama persis -> Ya; angka berbeda -> Tidak; kemiripan ejaan >= 0,90 -> Ya; selain itu -> Tidak yakin.
    """
    G = pd.read_excel(os.path.join(NB, "out", "gold_pasangan_v1.xlsx"), sheet_name="nilai_pasangan")
    na, nb_ = G.nama_a.astype(str).map(tanpa_harga), G.nama_b.astype(str).map(tanpa_harga)
    ra = generate_greedy(model, tok, [teks_user(n, "") for n in na])
    rb = generate_greedy(model, tok, [teks_user(n, "") for n in nb_])
    ia, _ = nn(na); ib, _ = nn(nb_)
    cos = np.asarray((vec.transform(na).multiply(vec.transform(nb_))).sum(1)).ravel()
    O = G[["no", "id", "nama_a", "kategori_a", "nama_b", "kategori_b"]].copy()
    O["llm_baku_a"] = [urai(r)[0] for r in ra]; O["llm_baku_b"] = [urai(r)[0] for r in rb]
    O["llm_kat_a"] = [urai(r)[1] for r in ra]; O["llm_kat_b"] = [urai(r)[1] for r in rb]
    O["llm_mirip_baku"] = [round(mirip(x, y), 3) for x, y in zip(O.llm_baku_a, O.llm_baku_b)]
    O["llm_sama_persis"] = [sama(x, y) for x, y in zip(O.llm_baku_a, O.llm_baku_b)]
    O["tfidf_cos_ab"] = cos.round(3)
    O["tfidf_baku_a"] = L.nama_baku.values[ia]; O["tfidf_baku_b"] = L.nama_baku.values[ib]
    O["tfidf_tetangga_sama"] = O.tfidf_baku_a == O.tfidf_baku_b
    lab, why = [], []
    for r in O.itertuples():
        if r.llm_sama_persis:
            lab.append("Ya"); why.append("nama hasil normalisasi LLM identik")
        elif angka(r.llm_baku_a) != angka(r.llm_baku_b):
            lab.append("Tidak"); why.append(f"angka berbeda {angka(r.llm_baku_a)} vs {angka(r.llm_baku_b)}")
        elif r.llm_mirip_baku >= 0.90:
            lab.append("Ya"); why.append("beda ejaan/kata kecil (kemiripan >= 0,90)")
        else:
            lab.append("Tidak yakin"); why.append("perlu ditinjau manusia")
    O["label_awal"], O["alasan"] = lab, why
    with pd.ExcelWriter(os.path.join(OUT, "label_awal_gold_pasangan_v1.xlsx")) as xw:
        pd.DataFrame({"catatan": [
            "LABEL AWAL OTOMATIS - BUKAN label gold. Jangan dipakai untuk menghitung presisi model mana pun.",
            "Sarannya: nilai lembar asli eksperimen/nama_baku/out/gold_pasangan_v1.xlsx secara BUTA dulu, baru bandingkan.",
            "label_awal dari nama hasil normalisasi LLM MiniMind: identik -> Ya; angka berbeda -> Tidak;",
            "  kemiripan ejaan >= 0,90 -> Ya; selain itu -> Tidak yakin. Ambang 0,90 belum dikalibrasi.",
            "Kolom tfidf_* hanya sinyal pembanding (tetangga TF-IDF terdekat; cos = kemiripan huruf A-B).",
            "Diketahui lemah: LLM kadang salah salin teks OCR rusak, dan tidak mengenali paket/bagian (A bagian dari B).",
        ]}).to_excel(xw, sheet_name="catatan", index=False)
        O.to_excel(xw, sheet_name="label_awal", index=False)
    return {"label_awal": O.label_awal.value_counts().to_dict(),
            "llm_sama_persis": int(O.llm_sama_persis.sum()), "tfidf_tetangga_sama": int(O.tfidf_tetangga_sama.sum()),
            "korelasi_mirip_llm_vs_cos_tfidf": round(float(np.corrcoef(O.llm_mirip_baku, O.tfidf_cos_ab)[0, 1]), 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="model/sft.pt")
    ap.add_argument("--n_uji", type=int, default=0, help="0 = semua pasangan uji")
    ap.add_argument("--hanya_gold", action="store_true", help="hanya perbarui label awal gold di metrik.json")
    a = ap.parse_args()
    torch.set_num_threads(os.cpu_count())
    U = pd.read_csv(os.path.join(HERE, "data", "pasangan_sft.csv.gz"), keep_default_na=False)
    L = U[U.split == "latih"].drop_duplicates(["nama_asli", "judul_bagian", "nama_baku"]).reset_index(drop=True)
    T = U[U.split == "uji"].drop_duplicates(["nama_asli", "judul_bagian"]).reset_index(drop=True)
    if a.n_uji:
        T = T.sample(a.n_uji, random_state=0).reset_index(drop=True)
    konsep_latih = set(L.konsep_id)
    baku_latih = set(L.nama_baku)
    nama_latih = set(L.nama_asli.str.lower().str.strip())
    T["konsep_dilihat"] = T.konsep_id.isin(konsep_latih)
    T["nama_dilihat"] = T.nama_asli.str.lower().str.strip().isin(nama_latih)
    T["ada_singkatan"] = T.singkatan != "-"
    print("latih", len(L), "uji", len(T), "RS uji", T.rs_id.nunique(), "dokumen uji", T.dokumen_id.nunique())

    # ---------------- baseline TF-IDF nearest neighbour ----------------
    t0 = time.time()
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), lowercase=True, sublinear_tf=True, min_df=2)
    XL = vec.fit_transform(L.nama_asli)
    def nn(qs):
        Xq = vec.transform(qs)
        best, sim = np.zeros(Xq.shape[0], int), np.zeros(Xq.shape[0])
        for s in range(0, Xq.shape[0], 500):
            S = (Xq[s:s + 500] @ XL.T).toarray()
            best[s:s + 500] = S.argmax(1); sim[s:s + 500] = S.max(1)
        return best, sim
    if a.hanya_gold:
        tok = tok_()
        model = MiniMindForCausalLM(MiniMindConfig(**KONFIG))
        model.load_state_dict(torch.load(os.path.join(HERE, a.model), map_location="cpu")); model.eval()
        M = json.load(open(os.path.join(OUT, "metrik.json")))
        M["gold_label_awal"] = label_gold(model, tok, vec, L, nn)
        json.dump(M, open(os.path.join(OUT, "metrik.json"), "w"), indent=1, ensure_ascii=False)
        print(json.dumps(M["gold_label_awal"], indent=1, ensure_ascii=False))
        return
    b, sim = nn(T.nama_asli)
    T["tfidf_baku"], T["tfidf_kat"], T["tfidf_sk"], T["tfidf_sim"] = L.nama_baku.values[b], L.kategori.values[b], L.singkatan.values[b], sim
    print(f"TF-IDF selesai {time.time()-t0:.0f}s")

    # ---------------- LLM ----------------
    tok = tok_()
    model = MiniMindForCausalLM(MiniMindConfig(**KONFIG))
    model.load_state_dict(torch.load(os.path.join(HERE, a.model), map_location="cpu")); model.eval()
    t0 = time.time()
    raw = generate_greedy(model, tok, [teks_user(n, j) for n, j in zip(T.nama_asli, T.judul_bagian)])
    print(f"LLM generate {len(T)} dalam {time.time()-t0:.0f}s")
    T["llm_mentah"] = raw
    P = [urai(r) for r in raw]
    T["llm_baku"], T["llm_kat"], T["llm_sk"] = [p[0] for p in P], [p[1] for p in P], [p[2] for p in P]
    # rujukan aturan: normalisasi.py (nama_norm_v2) - label nama_baku sendiri diturunkan dari aturan ini (sirkular)
    T["aturan_baku"] = T.nama_norm_v2

    def metrik(df):
        r = {"n": int(len(df))}
        for m in ["llm", "tfidf", "aturan"]:
            r[f"{m}_baku_tepat"] = round(float(np.mean([sama(x, y) for x, y in zip(df[f"{m}_baku"], df.nama_baku)])) * 100, 1)
            r[f"{m}_baku_mirip"] = round(float(np.mean([mirip(x, y) for x, y in zip(df[f"{m}_baku"], df.nama_baku)])) * 100, 1)
        for m in ["llm", "tfidf"]:
            r[f"{m}_kat_tepat"] = round(float(np.mean([sama(x, y) for x, y in zip(df[f"{m}_kat"], df.kategori)])) * 100, 1)
            r[f"{m}_singkatan_tepat"] = round(float(np.mean([sama(x, y) for x, y in zip(df[f"{m}_sk"], df.singkatan)])) * 100, 1)
        r["batas_atas_tfidf (nama_baku ada di latih)"] = round(float(df.nama_baku.isin(baku_latih).mean()) * 100, 1)
        return r
    M = {"semua": metrik(T),
         "konsep pernah dilihat": metrik(T[T.konsep_dilihat]),
         "konsep baru": metrik(T[~T.konsep_dilihat]),
         "nama asli pernah dilihat": metrik(T[T.nama_dilihat]),
         "nama asli baru": metrik(T[~T.nama_dilihat]),
         "ada singkatan": metrik(T[T.ada_singkatan]),
         "sc/dc berkonteks": metrik(T[T.singkatan.str.contains(r"\b(?:sc|dc)=", regex=True)])}
    # makro per RS (tiap RS bobot sama)
    perrs = T.groupby("rs_id").apply(lambda g: pd.Series({
        "llm": np.mean([sama(x, y) for x, y in zip(g.llm_baku, g.nama_baku)]),
        "tfidf": np.mean([sama(x, y) for x, y in zip(g.tfidf_baku, g.nama_baku)])}), include_groups=False)
    M["makro_per_RS"] = {"n_rs": int(len(perrs)), "llm_median": round(float(perrs.llm.median()) * 100, 1),
                         "tfidf_median": round(float(perrs.tfidf.median()) * 100, 1),
                         "rs_llm_lebih_baik": int((perrs.llm > perrs.tfidf).sum()), "rs_tfidf_lebih_baik": int((perrs.tfidf > perrs.llm).sum())}
    # bootstrap per RS (selisih akurasi nama baku LLM - TF-IDF), unit = RS
    rng = np.random.default_rng(0)
    T["_l"] = [sama(x, y) for x, y in zip(T.llm_baku, T.nama_baku)]
    T["_t"] = [sama(x, y) for x, y in zip(T.tfidf_baku, T.nama_baku)]
    g = T.groupby("rs_id")[["_l", "_t"]].agg(["sum", "count"])
    ls, ts, cn = g[("_l", "sum")].values, g[("_t", "sum")].values, g[("_l", "count")].values
    d = []
    for _ in range(2000):
        k = rng.integers(0, len(cn), len(cn))
        d.append((ls[k].sum() - ts[k].sum()) / cn[k].sum())
    M["selisih_llm_tfidf_baku_pp_CI95_bootstrap_RS"] = [round(float(np.percentile(d, q)) * 100, 1) for q in (2.5, 50, 97.5)]
    T = T.drop(columns=["_l", "_t"])
    T.to_csv(os.path.join(OUT, "hasil_uji.csv.gz"), index=False)

    # ---------------- probe singkatan (contoh buatan, di luar data) ----------------
    probe = [("Injeksi SC", "TINDAKAN KEPERAWATAN", "sc=subkutan"), ("Injeksi IM/IV/SC", "", "sc=subkutan"),
             ("Suntik SC insulin", "", "sc=subkutan"), ("Pemberian obat SC", "IGD", "sc=subkutan"),
             ("SC Elektif", "KEBIDANAN", "sc=sectio caesarea"), ("Operasi SC cito", "OK", "sc=sectio caesarea"),
             ("DC Shock", "IGD", "dc=defibrilasi"), ("Tindakan DC Shock", "", "dc=defibrilasi"),
             ("DC Syok / Kardioversi", "ICU", "dc=defibrilasi"), ("Pasang DC", "TINDAKAN KEPERAWATAN", "dc=dower kateter"),
             ("Aff DC", "", "dc=dower kateter"), ("Ganti DC", "RAWAT INAP", "dc=dower kateter"),
             ("USG Abdomen", "RADIOLOGI", "usg=ultrasonografi"), ("EKG 12 lead", "", "ekg=elektrokardiografi"),
             ("Pemasangan IUD", "KB", "iud=alat kontrasepsi dalam rahim"), ("Pasang NGT", "", "ngt=nasogastric tube"),
             ("Pemeriksaan GDS", "LABORATORIUM", "gds=gula darah sewaktu"), ("BTA sputum", "LAB", "bta=bakteri tahan asam"),
             ("EEG", "SARAF", "eeg=elektroensefalografi"), ("Hb", "HEMATOLOGI", "hb=hemoglobin")]
    pr = pd.DataFrame(probe, columns=["nama", "bagian", "harapan_singkatan"])
    pr["aturan_singkatan"] = [singkatan(n, j) for n, j in zip(pr.nama, pr.bagian)]
    raw = generate_greedy(model, tok, [teks_user(n, j) for n, j in zip(pr.nama, pr.bagian)])
    pr["llm_keluaran"] = raw
    pr["llm_singkatan"] = [urai(r)[2] for r in raw]
    bb, _ = nn(pr.nama)
    pr["tfidf_tetangga"] = L.nama_asli.values[bb]
    pr["tfidf_baku"] = L.nama_baku.values[bb]
    pr["tfidf_singkatan"] = L.singkatan.values[bb]
    for m in ["llm", "tfidf", "aturan"]:
        pr[f"{m}_benar"] = [h in str(s) for h, s in zip(pr.harapan_singkatan, pr[f"{m}_singkatan"])]
    pr.to_csv(os.path.join(OUT, "probe_singkatan.csv"), index=False)
    M["probe_singkatan"] = {m: f"{int(pr[f'{m}_benar'].sum())}/{len(pr)}" for m in ["llm", "tfidf", "aturan"]}

    M["gold_label_awal"] = label_gold(model, tok, vec, L, nn)
    json.dump(M, open(os.path.join(OUT, "metrik.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(M, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
