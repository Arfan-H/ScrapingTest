"""Pemetaan kode v2: kandidat -> re-ranking -> keputusan, per LAYANAN_KUNCI (nama, atau nama | bagian untuk nama pendek).

Perbedaan dengan baseline v1 (pilot/src/petakan_kode_bpk.py, disimpan di pilot/out/pemetaan/baseline_v1/):
1. Unit = layanan_kunci dari dataset v2 (nama <= 2 kata digabung bagian kanonik, mis. "thorax | ct scan").
2. Kamus alias v3 (pilot/src/kamus_alias.py): frasa utuh + syarat konteks (judul bagian, kategori).
3. Nama pendek mendapat petunjuk konteks dari bagiannya (mis. "ct scan" -> computerized axial tomography).
4. Bagian administrasi/diklat/ambulans/jenazah -> Lokal; bagian laboratorium -> LOINC.
5. Kandidat: 10 teratas per sistem, skor hibrida 0,7 x kosinus e5-small + 0,3 x kosinus TF-IDF (sama dengan v1).
6. Re-ranking dengan dua fitur aturan, bobot DITETAPKAN DI DEPAN (belum dilatih; akan diganti bobot yang dipelajari
   dari bagian dev gold set kode):
     bab   : +1 bila bab ICD-9-CM kandidat cocok dengan bab yang diharapkan dari bagian/konteks, -1 bila bertentangan
     modal : +1 bila modalitas pencitraan kandidat sama dengan kueri (ct/mri/usg/x-ray), -1 bila berbeda
     skor_akhir = skor_hibrida + 0,04 x bab + 0,04 x modal
7. Keputusan (ambang SEMENTARA, akan dikalibrasi dengan gold set):
     diterima_tervalidasi : layanan_kunci ada di pilot/config/alias_tervalidasi.csv (diisi PMIK; sekarang kosong)
     lokal                : tanpa kode standar
     usulan_kuat          : skor_akhir >= 0,82, selisih dengan kandidat ke-2 >= 0,02, tanpa fitur -1
     usulan_lemah         : skor_akhir >= 0,72
     tanpa_padanan_memadai: selain itu
   Semua selain 'diterima_tervalidasi' tetap USULAN dan perlu ditinjau manusia.

Keluaran: pilot/out/pemetaan/v2/pemetaan_kode_v2.csv.gz, perbandingan_v1_v2.csv.gz, LAPORAN_pemetaan_v2.md
Pemakaian: E5_DIR=<folder model> python -I pilot/src/petakan_kode_v2.py <folder cache embedding>
"""
import os
import re
import sys

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
from kamus_alias import translate_v3  # noqa: E402
from petakan_kode_bpk import embed_store  # noqa: E402
from suggest_codes import TARGET, load_targets  # noqa: E402

DS2 = os.path.join(ROOT, "pilot", "out", "dataset_v2")
OUT = os.path.join(ROOT, "pilot", "out", "pemetaan", "v2")
BASE1 = os.path.join(ROOT, "pilot", "out", "pemetaan", "baseline_v1", "pemetaan_kode_v1_cd71555.csv.gz")
VALID = os.path.join(ROOT, "pilot", "config", "alias_tervalidasi.csv")
W_BAB, W_MODAL = 0.04, 0.04
T_KUAT, T_LEMAH, MARGIN = 0.82, 0.72, 0.02
K = 10

LOKAL_BAGIAN = {"administrasi", "diklat", "ambulans", "pemulasaraan jenazah", "rawat inap", "medical check up"}
LOINC_BAGIAN = {"laboratorium"}
HINT = {"ct scan": "computerized axial tomography", "mri": "magnetic resonance imaging", "usg": "diagnostic ultrasound",
        "radiologi": "x-ray", "kebidanan": "obstetric", "gigi": "dental tooth", "mata": "eye", "tht": "ear nose throat",
        "kulit kelamin": "skin", "rehabilitasi medik": "physical therapy", "jantung": "cardiac heart",
        "endoskopi": "endoscopy", "hemodialisa": "hemodialysis", "patologi anatomi": "pathology tissue examination",
        "bank darah": "transfusion blood", "intensif": "intensive care"}
# bab ICD-9-CM vol. 3 yang diharapkan per bagian/konteks (rentang kode)
BAB = {"kebidanan": [(65, 75.99)], "gigi": [(23, 24.99), (87.1, 87.12)], "mata": [(8, 16.99), (95, 95.26)],
       "tht": [(18, 22.99), (95.4, 95.49)], "kulit kelamin": [(86, 86.99)], "ct scan": [(87, 88.99)],
       "mri": [(87, 88.99)], "usg": [(87, 88.99)], "radiologi": [(87, 88.99), (92, 92.99)],
       "rehabilitasi medik": [(93, 93.99)], "jantung": [(35, 37.99), (88.4, 88.79), (89.4, 89.69)],
       "hemodialisa": [(39.95, 39.95)], "patologi anatomi": [(90, 91.99)], "bank darah": [(99, 99.09)]}
MODAL_Q = [("ct", r"\bct\b|ct ?scan|computerized axial tomography|\bmsct\b"), ("mri", r"\bmri\b|magnetic resonance"),
           ("usg", r"\busg\b|ultrasono|ultrasound|doppler|\becho\b|ekokardio"),
           ("xray", r"x-?ray|rontgen|r[oö]ntgen|\bfoto\b|radiograph")]
MODAL_C = [("ct", r"computerized axial tomography|\bc\.?a\.?t\.? scan|\bct\b"), ("mri", r"magnetic resonance"),
           ("usg", r"ultrasound"), ("xray", r"x-ray|radiograph|roentgen")]


def modal(text, rules):
    t = str(text).lower()
    return {m for m, rx in rules if re.search(rx, t)}


def bab_code(code):
    try:
        return float(code)
    except ValueError:
        return None


def main(cache):
    os.makedirs(OUT, exist_ok=True)
    T = pd.read_csv(os.path.join(DS2, "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["layanan_kunci", "nama_norm", "nama_asli", "kategori_std", "bagian_kanonik", "judul_bagian",
                             "rs_id", "dokumen_id", "qc_masalah"])
    T = T[T.nama_norm.notna() & (T.nama_norm.str.replace(r"[^a-z]", "", regex=True).str.len() >= 3)]
    mode = lambda s: s.fillna("").mode().iloc[0]  # noqa: E731
    P = T.groupby("layanan_kunci").agg(
        nama_norm=("nama_norm", "first"), kategori_std=("kategori_std", mode), bagian_kanonik=("bagian_kanonik", mode),
        judul_contoh=("judul_bagian", mode), n_rs=("rs_id", "nunique"), n_dokumen=("dokumen_id", "nunique"),
        n_baris=("nama_norm", "size"), pct_qc_masalah=("qc_masalah", lambda s: round(s.mean() * 100, 1)),
        contoh_nama_asli=("nama_asli", mode)).reset_index()
    P = P.sort_values(["n_rs", "n_baris"], ascending=False).reset_index(drop=True)

    # ---- sistem kode ----
    P["kode_sistem"] = P.kategori_std.map(TARGET).fillna("ICD-9-CM")
    P["sistem_dari"] = "kategori"
    m = P.bagian_kanonik.isin(LOKAL_BAGIAN) & (P.kode_sistem != "Lokal")
    P.loc[m, ["kode_sistem", "sistem_dari"]] = ["Lokal", "bagian"]
    m = P.bagian_kanonik.isin(LOINC_BAGIAN) & (P.kode_sistem == "ICD-9-CM")
    P.loc[m, ["kode_sistem", "sistem_dari"]] = ["LOINC", "bagian"]

    # ---- kueri: nama + kamus v3 (berkonteks) + petunjuk bagian untuk nama pendek ----
    q, used = [], []
    for r in P.itertuples():
        tr, u = translate_v3(r.nama_norm, r.judul_contoh, r.kategori_std)
        extra = ""
        if r.layanan_kunci != r.nama_norm:  # nama pendek
            extra = HINT.get(r.bagian_kanonik, "")
        elif r.bagian_kanonik == "radiologi" and not modal(r.nama_norm, MODAL_Q):
            extra = "x-ray"
        q.append(re.sub(r"\s+", " ", f"{extra} {r.nama_norm} {tr}").strip())
        used.append("; ".join(u))
    P["query"], P["kamus_dipakai"] = q, used
    print(f"layanan_kunci: {len(P):,} | per sistem: {P.kode_sistem.value_counts().to_dict()}", flush=True)

    # ---- kandidat ----
    targets = load_targets()
    coded = (P.kode_sistem != "Lokal").to_numpy()
    Q = P[coded].reset_index()
    Eq = embed_store(list(Q["query"]), cache)
    cand = {}
    for sysname, tgt in targets.items():
        Et = embed_store(list(tgt.teks), cache)
        vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True).fit(list(tgt.teks))
        Xt = vec.transform(tgt.teks)
        idx_all, sc_all = [], []
        for i in range(0, len(Q), 4000):
            S = 0.7 * (Eq[i:i + 4000] @ Et.T) + 0.3 * (vec.transform(Q["query"].iloc[i:i + 4000]) @ Xt.T).toarray()
            idx = np.argpartition(-S, K, axis=1)[:, :K]
            sc = np.take_along_axis(S, idx, 1)
            o = np.argsort(-sc, axis=1)
            idx_all.append(np.take_along_axis(idx, o, 1))
            sc_all.append(np.take_along_axis(sc, o, 1))
        cand[sysname] = (np.vstack(idx_all), np.vstack(sc_all))
        print(f"{sysname}: kandidat untuk {len(Q):,} kunci", flush=True)

    # LOINC vs ICD untuk 'Tindakan Lain' tanpa bagian: aturan v1 (LOINC menang bila yakin)
    sys_q = Q.kode_sistem.to_numpy().copy()
    generic = ((Q.kategori_std == "Tindakan Lain") & (Q.sistem_dari == "kategori")).to_numpy()
    lo, ic = cand["LOINC"][1][:, 0], cand["ICD-9-CM"][1][:, 0]
    lo_better = (lo >= 0.72) & (lo - ic >= 0.03)
    sys_q[generic & lo_better] = "LOINC"

    # ---- re-ranking + keputusan ----
    cmod = {s: [modal(n, MODAL_C) for n in tgt.nama] for s, tgt in targets.items()}
    cbab = {s: [bab_code(c) for c in tgt.kode] for s, tgt in targets.items()}
    rows = []
    for i, r in Q.iterrows():
        s = sys_q[i]
        tgt = targets[s]
        idx, sc = cand[s][0][i], cand[s][1][i]
        qmod = modal(f"{r.query} {r.judul_contoh}", MODAL_Q) if s == "ICD-9-CM" else set()
        ctx = r.bagian_kanonik if r.bagian_kanonik in BAB else ("kebidanan" if r.kategori_std == "Kebidanan" else
                                                                  "gigi" if r.kategori_std == "Gigi" else
                                                                  "radiologi" if r.kategori_std == "Radiologi" else
                                                                  "rehabilitasi medik" if r.kategori_std == "Rehab Medik" else "")
        scored = []
        for j, h in zip(idx, sc):
            code, name = tgt.kode.iloc[j], tgt.nama.iloc[j]
            fb = fm = 0
            if s == "ICD-9-CM":
                c = cbab[s][j]
                if ctx and c is not None:
                    fb = 1 if any(a <= c <= b for a, b in BAB[ctx]) else -1
                cm = cmod[s][j]
                if qmod and cm:
                    fm = 1 if qmod & cm else -1
            scored.append((h + W_BAB * fb + W_MODAL * fm, h, fb, fm, code, name))
        scored.sort(key=lambda x: -x[0])
        top, second = scored[0], (scored[1][0] if len(scored) > 1 else -1)
        margin = top[0] - second
        if top[0] >= T_KUAT and margin >= MARGIN and top[2] >= 0 and top[3] >= 0:
            kep = "usulan_kuat"
        elif top[0] >= T_LEMAH:
            kep = "usulan_lemah"
        else:
            kep = "tanpa_padanan_memadai"
        rows.append(dict(index=r["index"], kode_sistem=s, sistem_dari=("skor_tertinggi" if (generic & lo_better)[i] else r.sistem_dari),
                         usulan_top1=f"{top[4]} | {top[5]}", skor_hibrida=round(top[1], 3), skor_akhir=round(top[0], 3),
                         fitur_bab=top[2], fitur_modalitas=top[3], margin=round(margin, 3), keputusan=kep,
                         kandidat_top5=" ;; ".join(f"{c} | {n} | {a:.2f}" for a, _, _, _, c, n in scored[:5])))
    R = pd.DataFrame(rows).set_index("index")
    for c in R.columns:
        P.loc[R.index, c] = R[c]
    P.loc[~coded, "keputusan"] = "lokal"
    P["status"] = np.where(P.keputusan == "lokal", "lokal_tanpa_kode", "usulan")
    if os.path.exists(VALID):
        V = pd.read_csv(VALID, dtype=str).fillna("")
        V = V[V.layanan_kunci != ""].drop_duplicates("layanan_kunci").set_index("layanan_kunci")
        hit = P.layanan_kunci.isin(V.index)
        P.loc[hit, "keputusan"] = "diterima_tervalidasi"
        P.loc[hit, "status"] = "tervalidasi"
        P.loc[hit, "kode"] = P.loc[hit, "layanan_kunci"].map(V.kode)
    for c in ["kode", "nama_kode", "reviewer", "catatan"]:
        if c not in P:
            P[c] = ""
    cols = ["layanan_kunci", "nama_norm", "contoh_nama_asli", "kategori_std", "bagian_kanonik", "judul_contoh",
            "kode_sistem", "sistem_dari", "n_rs", "n_dokumen", "n_baris", "pct_qc_masalah", "query", "kamus_dipakai",
            "usulan_top1", "skor_hibrida", "skor_akhir", "fitur_bab", "fitur_modalitas", "margin", "keputusan",
            "kandidat_top5", "status", "kode", "nama_kode", "reviewer", "catatan"]
    P[cols].to_csv(os.path.join(OUT, "pemetaan_kode_v2.csv.gz"), index=False)
    print("keputusan:", P.keputusan.value_counts().to_dict(), flush=True)
    bandingkan(P)


def bandingkan(P):
    """Perbandingan dengan baseline v1 pada dataset yang sama (per nama_norm)."""
    B = pd.read_csv(BASE1, low_memory=False, usecols=["nama_norm", "kode_sistem", "usulan_top1", "skor", "keyakinan"])
    J = P.merge(B.rename(columns={"kode_sistem": "sistem_v1", "usulan_top1": "top1_v1", "skor": "skor_v1",
                                  "keyakinan": "keyakinan_v1"}), on="nama_norm", how="left")
    J["kode_v1"] = J.top1_v1.fillna("").str.split(" | ", regex=False).str[0]
    J["kode_v2"] = J.usulan_top1.fillna("").str.split(" | ", regex=False).str[0]
    J["berubah"] = (J.kode_v1 != J.kode_v2) | (J.sistem_v1 != J.kode_sistem)
    keep = ["layanan_kunci", "nama_norm", "kategori_std", "bagian_kanonik", "n_rs", "n_baris", "sistem_v1", "top1_v1",
            "skor_v1", "kode_sistem", "usulan_top1", "skor_akhir", "keputusan", "kamus_dipakai", "berubah"]
    J[keep].to_csv(os.path.join(OUT, "perbandingan_v1_v2.csv.gz"), index=False)

    dev = set(pd.read_csv(os.path.join(ROOT, "pilot", "eval", "gold", "dokumen_dikecualikan.csv")).dokumen_id)
    T = pd.read_csv(os.path.join(DS2, "tarif_v2.csv.gz"), low_memory=False, usecols=["layanan_kunci", "dokumen_id"])
    boleh = set(T[T.dokumen_id.isin(dev)].layanan_kunci)  # contoh hanya dari kunci yang ada di dokumen pengembangan
    kasus = ["sectio caesaria", "seksio sesaria", "sectio caesarea", "vena sectio", "sectio alta", "injeksi im iv sc ic",
             "frozen section", "pemasangan spiral", "thorax | ct scan", "thorax | radiologi", "abdomen | usg", "pelvis | radiologi"]
    esc = lambda v: str(v).replace("|", "\\|") if isinstance(v, str) else "-"  # noqa: E731
    rows = []
    for k in kasus:
        x = J[(J.layanan_kunci == k) | (J.nama_norm == k)]
        x = x[x.layanan_kunci.isin(boleh)]
        for r in x.head(3).itertuples():
            rows.append(f"| {esc(r.layanan_kunci)} | {esc(r.top1_v1)} | {esc(r.usulan_top1 if isinstance(r.usulan_top1, str) else r.kode_sistem)} | {r.keputusan} |")
    cov = J.sistem_v1.notna().mean()
    coded = J[(J.kode_sistem != "Lokal") & J.sistem_v1.notna() & (J.sistem_v1 != "Lokal")]
    md = f"""# Laporan pemetaan kode v2 (kandidat -> re-ranking -> keputusan)

Dibuat oleh `pilot/src/petakan_kode_v2.py`. **Semua hasil masih USULAN**: belum ada gold set kode, jadi tidak ada
angka akurasi. Bobot re-ranking ({W_BAB}/{W_MODAL}) dan ambang keputusan ({T_KUAT}/{T_LEMAH}, selisih {MARGIN})
ditetapkan di depan dan akan diganti/dikalibrasi dengan bagian dev gold set kode.

## Ringkasan
- Layanan_kunci: {len(P):,} (v1 per nama_norm; {cov:.1%} kunci v2 punya pasangan nama di baseline v1).
- Sistem kode: {P.kode_sistem.value_counts().to_dict()}.
- Keputusan: {P.keputusan.value_counts().to_dict()}.
- Dari kunci berkode di kedua versi ({len(coded):,}), usulan top-1 berubah pada {coded.berubah.mean():.1%}
  (berbobot baris: {np.average(coded.berubah, weights=coded.n_baris):.1%}).
- Kunci yang memakai kamus v3: {(P.kamus_dipakai.fillna('') != '').mean():.1%}.

## Kasus yang sudah diketahui (contoh hanya dari kunci yang muncul di dokumen pengembangan)
| layanan_kunci | usulan v1 (baseline) | usulan v2 | keputusan v2 |
|---|---|---|---|
""" + "\n".join(rows) + """

## Keterbatasan
- Perubahan ini dibuat dengan melihat contoh kesalahan baseline (sectio, sc, thorax). Saat gold set kode dibuat,
  nama-nama kelompok itu dicatat sebagai data pengembangan atau dikeluarkan dari bagian test.
- Konteks diambil dari `judul_bagian`/`bagian_kanonik` turunan heuristik (pilot/out/dataset_v2/KAMUS_DATA_v2.md).
- Fitur graf (harga relatif di dalam RS, pola muncul bersama) belum dipakai di sini; tersedia di
  `kandidat_padanan_layanan.csv.gz` untuk pencocokan antar-layanan.
"""
    open(os.path.join(OUT, "LAPORAN_pemetaan_v2.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main(sys.argv[1])
