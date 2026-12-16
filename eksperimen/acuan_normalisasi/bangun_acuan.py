"""EKSPERIMEN (terpisah dari pipeline utama): acuan normalisasi dari data sendiri + tautan ke kode standar.

Tidak mengubah apa pun di pilot/ (pipeline, keluaran, gold set). Hanya MEMBACA:
  pilot/out/dataset_v2/tarif_v2.csv.gz, pilot/out/pemetaan/v2/{pemetaan_kode_v2,kandidat_padanan_layanan}.csv.gz
Menulis hanya ke eksperimen/acuan_normalisasi/out/.

Acuan:
  E0  entri = nama_norm + kategori_std (identitas layanan; kelas/komponen/varian tetap atribut baris)
  E1  E0 + pasangan sinonim SALING-TERBAIK dari kandidat_padanan v2 (tanpa rantai: tiap entri paling banyak satu
      pasangan), dengan penjaga: tidak muncul bersama di dokumen yang sama, tidak berbeda angka, tidak berbeda di
      kelompok kata yang saling meniadakan (HDL/LDL, forceps/vakum, kanan/kiri, elektif/cito, dengan/tanpa, ...),
      tidak ada kata tindakan/penyulit yang hanya di satu sisi (aff, pasang, kesulitan, skingrafting, ...)
Tautan (bukan kunci identitas; relasi bertipe + skor + modifier):
  LOINC   : usulan_kuat -> exact, usulan_lemah -> related
  ICD-9-CM: kode sisa (Other/unspecified/NEC) -> broader; usulan_kuat tanpa modifier -> exact; usulan_kuat dengan
            modifier -> broader; usulan_lemah -> related
  KPTL    : TIDAK dicoba (sumber jdih.kemkes.go.id diblokir jaringan sesi ini)
Ukuran (sama untuk semua acuan, atas semua baris tarif_v2):
  cakupan baris   = baris yang tertaut ke id acuan yang muncul di >= 2 RS / semua baris (atau baris dalam lingkup)
  median per RS   = median (antar-RS) porsi baris RS itu yang tercakup
  tabrakan        = di dalam satu dokumen, satu id acuan tertaut ke >= 2 / >= 3 nama_norm berbeda (porsi pasangan
                    dokumen x id); % beda harga = di antara tabrakan dengan harga pembanding (total, tanpa varian,
                    kelas sama), porsi yang harganya berbeda

Pemakaian: python -I eksperimen/acuan_normalisasi/bangun_acuan.py
"""
import os
import re

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
OUT = os.path.join(HERE, "out")
DS2 = os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz")
PM = os.path.join(ROOT, "pilot", "out", "pemetaan", "v2")
DEV = os.path.join(ROOT, "pilot", "eval", "gold", "dokumen_dikecualikan.csv")

KONTRAS = [
    {"hdl", "ldl", "vldl"}, {"direct", "indirect", "direk", "indirek", "total"}, {"kanan", "kiri", "bilateral", "unilateral"},
    {"elektif", "cito", "emergency", "darurat", "terencana"}, {"kecil", "sedang", "besar", "khusus", "canggih", "sederhana", "kompleks"},
    {"dengan", "tanpa", "non"}, {"forceps", "forsep", "vakum", "vacuum", "ekstraksi"}, {"anak", "dewasa", "bayi", "neonatus"},
    {"i", "ii", "iii", "iv", "v", "vi"}, {"atas", "bawah"}, {"pria", "wanita", "laki", "perempuan"},
    {"pertama", "kedua", "lanjutan", "ulang"}, {"siang", "malam"}, {"umum", "spesialis", "subspesialis", "konsultan"},
    {"t3", "t4", "ft3", "ft4", "tsh"}, {"igg", "igm", "iga", "ige"}, {"sgot", "sgpt"}, {"ureum", "kreatinin", "bun"},
    {"kolesterol", "trigliserida", "trigliserid"}, {"ap", "pa", "lateral", "oblique"}, {"ct", "mri", "usg", "rontgen", "foto"},
    {"atas", "bawah"}, {"mayor", "minor"}, {"hamil", "nifas"}, {"rawat", "jalan", "inap"},
]
# kata yang mengubah arti bila hanya ada di salah satu nama (tindakan berbeda, penyulit, tambahan prosedur)
SATU_SISI = {"aff", "lepas", "pelepasan", "angkat", "pengangkatan", "pasang", "pemasangan", "ganti", "penggantian", "insersi",
             "kesulitan", "penyulit", "komplikasi", "graft", "grafting", "skingraft", "skingrafting", "flap", "revisi",
             "rekonstruksi", "biopsi", "eksplorasi", "drainase", "kontras", "narkose", "anestesi", "ga", "la", "sa", "cito",
             "elektif", "kanan", "kiri", "bilateral", "anak", "dewasa", "bayi", "plus", "paket"}
MOD_RX = [("ukuran", r"\d+ ?(?:cm|mm)|<|>|\bkecil\b|\bsedang\b|\bbesar\b"), ("urgensi", r"\bcito\b|\belektif\b|emergen"),
          ("sisi", r"\bkanan\b|\bkiri\b|bilateral|unilateral"), ("kontras", r"kontras"),
          ("golongan", r"\bkhusus\b|\bcanggih\b|\bsederhana\b"), ("usia", r"\banak\b|\bdewasa\b|\bbayi\b|neonat")]
RESIDUAL = re.compile(r"\b(?:other|unspecified|not elsewhere|nec)\b", re.I)


def toks(s):
    return set(re.findall(r"[a-z0-9]+", s))


def bertentangan(a, b):
    ta, tb = toks(a), toks(b)
    diff_a, diff_b = ta - tb, tb - ta
    if any(t.isdigit() or re.search(r"\d", t) for t in diff_a | diff_b):
        return "angka berbeda"
    one = (diff_a | diff_b) & SATU_SISI
    if one:
        return "kata satu sisi: " + "/".join(sorted(one))
    for g in KONTRAS:
        if (ta & g) != (tb & g) and ((diff_a & g) or (diff_b & g)):
            return "kata kontras: " + "/".join(sorted((diff_a | diff_b) & g))
    return ""


def modifier(nama):
    return ";".join(lab for lab, rx in MOD_RX if re.search(rx, nama))


def ukur(T, col, scope=None, nama="acuan"):
    """Cakupan, median per RS, tabrakan di dalam dokumen, % beda harga."""
    X = T if scope is None else T[scope]
    linked = X[col].notna() & (X[col] != "")
    rs_per = X[linked].groupby(col).rs_id.nunique()
    multi = X[col].map(rs_per).fillna(0) >= 2
    cov = multi.mean()
    per_rs = multi.groupby(X.rs_id).mean().median()
    L = X[linked]
    g = L.groupby(["dokumen_id", col]).nama_norm.nunique()
    t2, t3 = (g >= 2).mean(), (g >= 3).mean()
    H = L[(L.komponen == "total") & L.varian.isna()]
    h = H.groupby(["dokumen_id", col, "kelas", "nama_norm"]).harga.median().reset_index()
    hh = h.groupby(["dokumen_id", col, "kelas"]).harga.agg(n="size", mn="min", mx="max")
    hh = hh[hh.n >= 2]
    beda = (hh.mx > hh.mn).groupby(level=[0, 1]).any()
    return dict(acuan=nama, baris_lingkup=len(X), baris_tertaut=int(linked.sum()), id_unik=int(L[col].nunique()),
                cakupan_baris=round(100 * cov, 1), median_per_rs=round(100 * per_rs, 1),
                tabrakan_2nama=round(100 * t2, 1), tabrakan_3nama=round(100 * t3, 1),
                tabrakan_dgn_harga=int(len(beda)), pct_beda_harga=round(100 * beda.mean(), 1) if len(beda) else np.nan)


def main():
    os.makedirs(OUT, exist_ok=True)
    T = pd.read_csv(DS2, low_memory=False, usecols=["tarif_id", "dokumen_id", "rs_id", "nama_norm", "layanan_kunci",
                                                    "kategori_std", "kelas", "komponen", "varian", "harga"])
    T["nama_norm"] = T.nama_norm.fillna("")
    ok = T.nama_norm.str.replace(r"[^a-z]", "", regex=True).str.len() >= 3
    T["E0"] = np.where(ok, T.nama_norm + " || " + T.kategori_std, "")

    # ---------- E1: sinonim saling-terbaik ----------
    K = pd.read_csv(os.path.join(PM, "kandidat_padanan_layanan.csv.gz"))
    K = K[K.label_sementara != "kemungkinan_berbeda"].copy()
    K["ea"] = K.layanan_a.str.split(" | ", regex=False).str[0] + " || " + K.kategori_std
    K["eb"] = K.layanan_b.str.split(" | ", regex=False).str[0] + " || " + K.kategori_std
    K = K[K.ea != K.eb]
    K = K.groupby(["ea", "eb"], as_index=False).sim_teks.max()
    both = pd.concat([K.rename(columns={"ea": "x", "eb": "y"}), K.rename(columns={"eb": "x", "ea": "y"})])
    # rantai (untuk dibandingkan): komponen terhubung bila semua pasangan digabung
    parent = {}

    def find(a):
        while parent.get(a, a) != a:
            parent[a] = parent.get(parent[a], parent[a])
            a = parent[a]
        return a
    for a, b in zip(K.ea, K.eb):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    comp = pd.Series({k: find(k) for k in set(K.ea) | set(K.eb)}).value_counts()
    best = both.sort_values("sim_teks", ascending=False).drop_duplicates("x").set_index("x").y
    mutual = K[(K.ea.map(best) == K.eb) & (K.eb.map(best) == K.ea)].copy()
    docs = T[T.E0 != ""].groupby("E0").dokumen_id.agg(frozenset)
    nrs = T[T.E0 != ""].groupby("E0").rs_id.nunique()
    mutual["dok_bersama"] = [len(docs.get(a, frozenset()) & docs.get(b, frozenset())) for a, b in zip(mutual.ea, mutual.eb)]
    mutual["tolak"] = [bertentangan(a.split(" || ")[0], b.split(" || ")[0]) for a, b in zip(mutual.ea, mutual.eb)]
    mutual.loc[(mutual.tolak == "") & (mutual.dok_bersama > 0), "tolak"] = "muncul bersama di dokumen yang sama"
    acc = mutual[mutual.tolak == ""]
    rep = {}
    for a, b in zip(acc.ea, acc.eb):
        keep = a if (nrs.get(a, 0), a) >= (nrs.get(b, 0), b) else b
        rep[a] = rep[b] = keep
    T["E1"] = T.E0.map(lambda e: rep.get(e, e))
    mutual.assign(diterima=mutual.tolak == "").to_csv(os.path.join(OUT, "sinonim_saling_terbaik.csv.gz"), index=False)

    # ---------- tautan ke kode standar ----------
    M = pd.read_csv(os.path.join(PM, "pemetaan_kode_v2.csv.gz"), low_memory=False,
                    usecols=["layanan_kunci", "kode_sistem", "usulan_top1", "skor_akhir", "keputusan"])
    M = M[M.keputusan.isin(["usulan_kuat", "usulan_lemah"])].copy()
    M["kode"] = M.usulan_top1.str.split(" | ", regex=False).str[0]
    M["nama_kode"] = M.usulan_top1.str.split(" | ", n=1, regex=False).str[1]
    M["modifier"] = M.layanan_kunci.str.split(" | ", regex=False).str[0].map(modifier)
    resid = M.nama_kode.fillna("").str.contains(RESIDUAL)
    kuat = M.keputusan == "usulan_kuat"
    M["relasi"] = np.select(
        [(M.kode_sistem == "LOINC") & kuat, M.kode_sistem == "LOINC", resid, kuat & (M.modifier == ""), kuat],
        ["exact", "related", "broader", "exact", "broader"], default="related")
    M.to_csv(os.path.join(OUT, "tautan_standar.csv.gz"), index=False,
             columns=["layanan_kunci", "kode_sistem", "kode", "nama_kode", "relasi", "skor_akhir", "keputusan", "modifier"])
    T = T.merge(M[["layanan_kunci", "kode_sistem", "kode", "relasi", "keputusan"]], on="layanan_kunci", how="left")
    lab = T.kategori_std.eq("Laboratorium") | T.kode_sistem.eq("LOINC")
    T["LOINC_kuat"] = np.where(T.kode_sistem.eq("LOINC") & T.keputusan.eq("usulan_kuat"), T.kode, "")
    T["LOINC_semua"] = np.where(T.kode_sistem.eq("LOINC"), T.kode, "")
    T["ICD_kuat"] = np.where(T.kode_sistem.eq("ICD-9-CM") & T.keputusan.eq("usulan_kuat"), T.kode, "")
    T["ICD_semua"] = np.where(T.kode_sistem.eq("ICD-9-CM"), T.kode, "")
    T["ICD_exact"] = np.where(T.kode_sistem.eq("ICD-9-CM") & T.relasi.eq("exact"), T.kode, "")

    rows = [ukur(T, "E0", nama="E0 data sendiri: nama + kategori"),
            ukur(T, "E1", nama="E1 data sendiri + sinonim saling-terbaik"),
            ukur(T, "LOINC_kuat", scope=lab, nama="LOINC usulan_kuat (lingkup baris lab)"),
            ukur(T, "LOINC_semua", scope=lab, nama="LOINC kuat+lemah (lingkup baris lab)"),
            ukur(T, "ICD_kuat", nama="ICD-9-CM usulan_kuat"),
            ukur(T, "ICD_exact", nama="ICD-9-CM relasi exact saja"),
            ukur(T, "ICD_semua", nama="ICD-9-CM kuat+lemah")]
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(OUT, "pengukuran.csv"), index=False)

    # entri acuan
    A = T[T.E1 != ""].groupby("E1").agg(n_rs=("rs_id", "nunique"), n_baris=("tarif_id", "size"),
                                         anggota=("E0", lambda s: " ;; ".join(sorted(set(s))))).reset_index()
    A.rename(columns={"E1": "entri_id"}).to_csv(os.path.join(OUT, "acuan_entri.csv.gz"), index=False)

    # contoh pasangan untuk ditinjau: hanya entri yang muncul di dokumen pengembangan
    dev = set(pd.read_csv(DEV).dokumen_id)
    boleh = set(T[T.dokumen_id.isin(dev)].E0)
    smp = acc[acc.ea.isin(boleh) & acc.eb.isin(boleh)]
    smp = smp.sample(min(60, len(smp)), random_state=11)[["ea", "eb", "sim_teks"]]
    smp.assign(sama_layanan="", catatan="").to_csv(os.path.join(OUT, "sampel_tinjau_sinonim.csv"), index=False)

    rej = mutual.tolak.replace("", "diterima").str.replace(r":.*", "", regex=True).value_counts()
    md = f"""# Hasil eksperimen acuan normalisasi

Terpisah dari pipeline utama; tidak ada file di `pilot/` yang diubah. Semua tautan kode masih USULAN.

## Sinonim
- Pasangan kandidat (bukan 'kemungkinan_berbeda'), tingkat entri: {len(K):,}.
- Bila semua digabung berantai, komponen terbesar berisi **{comp.iloc[0]:,} entri** (alasan memakai saling-terbaik).
- Pasangan saling-terbaik: {len(mutual):,}; keputusan: {rej.to_dict()}.
- Entri: E0 {T.E0[T.E0 != ''].nunique():,} -> E1 {T.E1[T.E1 != ''].nunique():,}.

## Pengukuran (semua baris tarif_v2, {len(T):,})
| acuan | baris lingkup | tertaut | id unik | cakupan baris (id di >= 2 RS) | median per RS | tabrakan >= 2 nama | >= 3 nama | tabrakan berharga | % beda harga |
|---|---|---|---|---|---|---|---|---|---|
""" + "\n".join(f"| {r.acuan} | {r.baris_lingkup:,} | {r.baris_tertaut:,} | {r.id_unik:,} | {r.cakupan_baris}% | {r.median_per_rs}% | "
                f"{r.tabrakan_2nama}% | {r.tabrakan_3nama}% | {r.tabrakan_dgn_harga:,} | {r.pct_beda_harga}% |" for r in R.itertuples()) + f"""

Relasi tautan ICD-9-CM/LOINC: {M.groupby(['kode_sistem', 'relasi']).size().to_dict()}

## Catatan
- E0 tidak bisa bertabrakan menurut definisi (satu id = satu nama); tabrakan E1 hanya muncul dari pasangan sinonim.
- KPTL tidak diuji: host jdih.kemkes.go.id diblokir jaringan sesi ini.
- Ketepatan sinonim dan kode belum diukur: `sampel_tinjau_sinonim.csv` (60 pasangan dari dokumen pengembangan) dan
  lembar validasi kode menunggu penilai manusia.
"""
    open(os.path.join(OUT, "HASIL.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
