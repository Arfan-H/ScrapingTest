"""Data untuk penjelajah graf v3 (pilot/penjelajah/): DOKUMEN PENGEMBANGAN dan buku tarif SCAN yang sudah yakin.

Cakupan sengaja dibatasi pada dokumen di pilot/eval/gold/dokumen_dikecualikan.csv (dokumen yang sudah dipakai saat
pengembangan), supaya dokumen gold set ekstraksi v3 dan pool cadangan tidak terbuka untuk ditinjau. Nama yang ada di
lembar gold pasangan (eksperimen/nama_baku/out/gold_pasangan_v1.xlsx) juga dikeluarkan, supaya penilaian pasangan
tetap buta.

Buku tarif scan (lapisan OCR graf v3) berada di luar pembagian gold/pool, jadi semuanya boleh tampil, tetapi HANYA baris
siap_pakai: harganya sudah punya bukti kedua. Baris perlu_dicek (digit pudar) tidak dimuat. Tiap dokumen diberi tanda sumber
dan tiap baris scan diberi kode bukti harganya.

Masukan (hanya dibaca): eksperimen/nama_baku/out_v2/{varian_v2,anggota_v2,konsep_v2}.csv.gz dan pisah_batas.csv,
eksperimen/nama_baku/out/{tautan_kode,di_bawah_ambang,ditolak_penjaga}.csv.gz, gold_pasangan_v1.xlsx (kolom nama saja),
pilot/out/dataset_v2/tarif_v2.csv.gz, pilot/out/dataset/{rumah_sakit,dokumen}.csv, pilot/ref/icd9cm_2010/,
pilot/out/graf_v3/RINGKASAN_graf_v3.md (angka ringkasan graf); untuk scan: pilot/out/dataset_tambahan_ocr/ dan pilot/out/graf_v3_ocr/.
Keluaran: pilot/penjelajah/data/ (meta.json, konsep.json = konsep di >= 2 RS, konsep_1rs.json, kunci.json, rs.json,
dok.json, detail/NNN.json). Teks baris PDF disertakan untuk konsep di >= 2 RS dan untuk baris bertanda.
Pemakaian: python -I pilot/src/buat_data_penjelajah.py
"""
import datetime
import json
import os
import re
import zlib

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize as l2

import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "eksperimen", "nama_baku"))
from gabung_ejaan import inti, tanpa_awalan_kode  # noqa: E402  nama inti (tanpa pengisi, awalan kategori, kepanjangan singkatan)
from batas_ukuran import teks_batas  # noqa: E402
from bangun_graf_v3 import VERSI, tautan_konsep  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
NB = os.path.join(ROOT, "eksperimen", "nama_baku")
OUT = os.path.join(ROOT, "pilot", "penjelajah", "data")
if "--keluar" in sys.argv:
    OUT = sys.argv[sys.argv.index("--keluar") + 1]
N_SHARD = 128
KATA_PEMBEDA = {"bahan", "alat", "sewa", "jasa", "bhp", "obat", "reagen", "reagensia", "kit", "baca", "bacaan",
                "ekspertise", "expertise", "interpretasi", "konsul", "konsultasi", "visite", "administrasi", "adm",
                "karcis", "film", "cetak", "cd", "pemakaian"}
# bit tanda per konsep (urutan dan arti sama dengan TANDA di app.js)
N_TANDA = 10
T_PENCILAN, T_TIDAK_COCOK, T_PEMBEDA, T_JAUH, T_LEBAR, T_KODE, T_NON2010, T_GABUNG, T_LEPAS, T_BATAS = (1 << i for i in range(N_TANDA))
# bit tanda per baris
B_PENCILAN, B_TIDAK_COCOK, B_QC, B_DILIHAT = 1, 2, 4, 8      # B_DILIHAT: pencilan scan yang sudah dicocokkan dengan gambar
SCAN = os.path.join(ROOT, "pilot", "out", "dataset_tambahan_ocr")
GRAF_SCAN = os.path.join(ROOT, "pilot", "out", "graf_v3_ocr")
BAWAAN = {9: 0, 10: -1, 11: -1, 12: 0, 13: -1}     # tanda, varian, rincian, bukti, satuan
# bukti harga baris scan (urutan dan arti sama dengan BUKTI di app.js)
BUKTI = ["mesin_lain_sepakat", "jumlah_cocok", "dibaca_manual", "pola_kelas_cocok", "jumlah_pdf_tidak_konsisten", "diperbaiki_jumlah_cocok"]


def tulis(nama, obj, per_baris=False):
    p = os.path.join(OUT, nama)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        if per_baris:   # satu larik, satu rekaman per baris
            f.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in obj) + "\n]\n")
        else:
            json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
    return os.path.getsize(p)


def shard_of(kid):
    return zlib.crc32(kid.encode()) % N_SHARD


def kata(s):
    return set(re.findall(r"[a-z0-9]+", str(s).split(" | ")[0]))


def rp(v):
    return "Rp " + f"{int(v):,}".replace(",", ".")


SINGKATAN = {"jrs", "japel", "bhp", "jp", "jm", "bbm", "bakhp"}      # judul kolom yang di PDF memang singkatan


def rincian_scan(r):
    """"jasa sarana Rp 200.000 + jasa pelayanan Rp 50.000", lalu isi kelompok bila satu harga berlaku untuk beberapa butir."""
    out = []
    if isinstance(r.rincian_komponen, str):
        out.append(" + ".join(f"{k.upper() if k in SINGKATAN else k} {rp(v)}" for k, v in json.loads(r.rincian_komponen).items()))
    if isinstance(r.isi_kelompok, str):
        out.append("isi: " + r.isi_kelompok)
    return " \u00b7 ".join(out) or None


def muat_scan(nama_gold, keluar):
    """Baris buku tarif scan yang masuk graf (kelompok siap_pakai, punya konsep), berkolom sama dengan V. -> (baris, hitungan)."""
    G = pd.read_csv(os.path.join(GRAF_SCAN, "tarif_ocr_ke_graf.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "kelompok", "konsep_id_v2", "kunci", "penanda_varian", "judul_bagian", "lapis"])
    G = G[G.lapis == "ocr_penuh"].drop(columns="lapis")
    T = pd.read_csv(os.path.join(SCAN, "tarif_tambahan.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "rs_id", "nama_asli", "kelas", "komponen", "varian", "satuan", "harga", "halaman",
                             "baris_mentah", "verifikasi_harga", "qc_masalah", "verifikasi_ocr", "rincian_komponen", "isi_kelompok"])
    X = G.merge(T, on="tarif_id", how="inner", validate="one_to_one")
    n = dict(baris_semua=len(X), perlu_dicek=int((X.kelompok != "siap_pakai").sum()))
    X = X[X.kelompok == "siap_pakai"]
    assert X.verifikasi_ocr.isin(BUKTI).all() and (X.verifikasi_harga == "terverifikasi").all()
    n["tanpa_konsep"] = int(X.konsep_id_v2.isna().sum())
    X = X[X.konsep_id_v2.notna()]
    gold = X.nama_asli.isin(nama_gold) | X.kunci.isin(keluar)
    n["nama_gold"] = int(gold.sum())
    X = X[~gold].copy()
    X["rinci_scan"] = [rincian_scan(r) for r in X.itertuples()]
    X["bukti"] = X.verifikasi_ocr.map({b: i + 1 for i, b in enumerate(BUKTI)})
    X["scan"], X["pindah_konsep"], X["catatan_label"] = True, False, None
    PD = pd.read_csv(os.path.join(ROOT, "pilot", "config", "pencilan_scan_dicek.csv"))
    X["dilihat"] = pd.MultiIndex.from_frame(X[["tarif_id", "harga"]]).isin(pd.MultiIndex.from_frame(PD[["tarif_id", "harga"]]))
    n["baris"] = len(X)
    return X.drop(columns=["kelompok", "verifikasi_ocr", "rincian_komponen", "isi_kelompok"]), n


def muat_pendek(nama_gold, keluar, dev):
    """Nama pemeriksaan pendek dari PDF teks (T3, T4, CA 125, ...; ambil_nama_pendek.py), dokumen pengembangan saja."""
    G = pd.read_csv(os.path.join(GRAF_SCAN, "tarif_ocr_ke_graf.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "kelompok", "konsep_id_v2", "kunci", "penanda_varian", "judul_bagian", "lapis"])
    P = pd.read_csv(os.path.join(ROOT, "pilot", "out", "nama_pendek", "tarif_nama_pendek.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "rs_id", "nama_asli", "kelas", "komponen", "varian", "harga", "halaman", "baris_mentah"])
    X = G[(G.lapis == "nama_pendek") & (G.kelompok == "siap_pakai") & G.konsep_id_v2.notna()].merge(P, on="tarif_id", validate="one_to_one")
    X = X[X.dokumen_id.isin(dev) & ~X.nama_asli.isin(nama_gold) & ~X.kunci.isin(keluar)]
    return X.drop(columns=["kelompok", "lapis"]).assign(verifikasi_harga="cocok_langsung", qc_masalah=False, scan=False, bukti=0, dilihat=False,
                                                        pindah_konsep=False)


def batas_dipisah(V, rsmed, nama, nrs):
    """Konsep yang sampai v1.2 satu dengan layanan berbatas ukuran lain (out_v2/pisah_batas.csv), sebatas yang tampil di penjelajah.
    -> (mitra: konsep -> [(konsep lain, batasnya, alasan)], pasangan "< N" dan "> N" untuk tabel ringkasan, dan banyaknya
    perbandingan di dokumen, RS, dan kelas yang sama: ukuran di atas batas lebih mahal, sama, lebih murah)"""
    P = pd.read_csv(os.path.join(NB, "out_v2", "pisah_batas.csv"), keep_default_na=False)
    P = P[P.konsep_id_v2.isin(set(V.konsep_id_v2))]
    mitra, pasang = {}, set()
    for _, g in P.groupby("konsep_v12"):
        isi = list(zip(g.konsep_id_v2, g.batas))
        for a, ba in isi:
            for b, bb in isi:
                if ba != bb:
                    mitra.setdefault(a, {})[b] = (bb, f"batas ukuran lain ({teks_batas(ba)}; yang ini {teks_batas(bb)}); dulu satu konsep")
                if re.fullmatch(r"<\d+(?:cm)?", ba) and bb == ">" + ba[1:]:
                    pasang.add((a, b))
    med = rsmed.groupby(["konsep_id_v2", "kelas"]).harga.agg(["median", "size"])
    tabel, serumah = [], [0, 0, 0]
    H = V[V.dasar & V.konsep_id_v2.isin({k for p in pasang for k in p})].groupby(["konsep_id_v2", "dokumen_id", "rs_id", "kelas"]).harga.median()
    for a, b in pasang:
        x = [med.loc[k] if k in med.index.get_level_values(0) else med.iloc[:0].droplevel(0) for k in (a, b)]
        j = x[0].join(x[1], lsuffix="_a", rsuffix="_b", how="inner")
        kls = j.assign(k=j[["size_a", "size_b"]].min(axis=1)).sort_values(["k", "size_a"], ascending=False).index[0] if len(j) else None
        if all(k in H.index.get_level_values(0) for k in (a, b)):
            d = (H.loc[b] - H.loc[a]).dropna()
            serumah = [serumah[0] + int((d > 0).sum()), serumah[1] + int((d == 0).sum()), serumah[2] + int((d < 0).sum())]
        tabel.append([[k, nama[k], int(nrs[k]), None if kls is None else float(j.at[kls, f"median_{s}"])] for k, s in ((a, "a"), (b, "b"))] + [kls])
    tabel.sort(key=lambda t: (-min(t[0][2], t[1][2]), -(t[0][2] + t[1][2]), t[0][1]))
    return {a: sorted(((b, bb, al) for b, (bb, al) in m.items()), key=lambda x: -nrs[x[0]]) for a, m in mitra.items()}, tabel, serumah


def main():
    os.makedirs(OUT, exist_ok=True)
    dev = set(pd.read_csv(os.path.join(ROOT, "pilot", "eval", "gold", "dokumen_dikecualikan.csv")).dokumen_id)
    V = pd.read_csv(os.path.join(NB, "out_v2", "varian_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "rs_id", "konsep_id_v2", "kunci", "nama_asli", "kelas", "komponen",
                             "varian", "penanda_varian", "satuan", "harga"])
    G = pd.read_excel(os.path.join(NB, "out", "gold_pasangan_v1.xlsx"), sheet_name="nilai_pasangan", usecols=["nama_a", "nama_b"])
    keluar = set(V[V.nama_asli.isin(set(G.nama_a) | set(G.nama_b))].kunci)
    sembunyi = set(V.loc[V.kunci.isin(keluar), "tarif_id"])          # baris bernama gold: juga tidak muncul di paket
    V = V[V.dokumen_id.isin(dev) & V.konsep_id_v2.notna() & ~V.kunci.isin(keluar)].copy()
    T = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "halaman", "baris_mentah", "verifikasi_harga", "qc_masalah", "judul_bagian"])
    V = V.merge(T, on="tarif_id", how="left")
    # lapisan turunan (label kolom + kelas dari nama); dataset v2 tidak diubah, asal perubahan dicatat per baris
    import lapisan_turunan
    V = lapisan_turunan.terapkan(V)
    V["catatan_label"] = V.catatan_turunan
    X, n_scan = muat_scan(set(G.nama_a) | set(G.nama_b), keluar)
    if "--tanpa-scan" in sys.argv:         # untuk membuktikan data PDF teks tidak berubah
        X = X.iloc[:0]
    V["scan"], V["bukti"], V["rinci_scan"], V["dilihat"] = False, 0, None, False
    Q = muat_pendek(set(G.nama_a) | set(G.nama_b), keluar, dev)
    if "--tanpa-scan" in sys.argv:
        Q = Q.iloc[:0]
    V = pd.concat([V, X, Q], ignore_index=True)
    A = pd.read_csv(os.path.join(NB, "out_v2", "anggota_v2.csv.gz"))
    V["scan"] = V.scan.astype(bool)
    # anggota baru untuk baris yang dipindah ke konsep layanannya (kelas dari nama)
    baru = V[V.pindah_konsep][["konsep_id_v2", "kunci"]].drop_duplicates()
    A = pd.concat([A, baru.assign(konsep_id=baru.konsep_id_v2 + "-KN", konsep_id_v1=baru.konsep_id_v2)], ignore_index=True)
    C = pd.read_csv(os.path.join(NB, "out_v2", "konsep_v2.csv.gz"))
    # konsep baru dari buku scan, dan nama scan yang belum ada di daftar anggota konsep lama
    NS = pd.read_csv(os.path.join(GRAF_SCAN, "nodes.csv.gz"), keep_default_na=False)
    KS = NS[NS.label == "Konsep"]
    pr = KS.props.map(json.loads)
    C = pd.concat([C, pd.DataFrame(dict(konsep_id_v2=KS.id.str.split(":", n=1).str[1], nama_tampil=KS.nama, nama_baku=pr.map(lambda p: p["nama_baku"]),
                                        kategori=pr.map(lambda p: p["kategori"]), n_konsep_v1=1))], ignore_index=True)
    XA = pd.concat([X, Q]).groupby(["konsep_id_v2", "kunci"]).size().reset_index(name="n").sort_values(["konsep_id_v2", "n", "kunci"], ascending=[True, False, True])
    XA = XA[~pd.MultiIndex.from_frame(XA[["konsep_id_v2", "kunci"]]).isin(pd.MultiIndex.from_frame(A[["konsep_id_v2", "kunci"]]))]
    pusat_baru = XA.konsep_id_v2.str.startswith("KOCR") & ~XA.duplicated("konsep_id_v2")
    XA["konsep_id"] = XA.konsep_id_v2 + np.where(pusat_baru, "", "-SC")
    A = pd.concat([A, XA[["konsep_id_v2", "kunci", "konsep_id"]].assign(konsep_id_v1=XA.konsep_id_v2)], ignore_index=True)
    RS = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset", "rumah_sakit.csv"))
    n_rs_teks = int(RS.rs_id.nunique())
    RS = pd.concat([RS, pd.read_csv(os.path.join(SCAN, "rumah_sakit_tambahan.csv"))]).drop_duplicates("rs_id")
    D = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset", "dokumen.csv"))
    n_dok_teks = int(D.dokumen_id.nunique())
    DS = pd.read_csv(os.path.join(SCAN, "dokumen_tambahan.csv"))
    DS = DS[DS.dokumen_id.isin(set(X.dokumen_id))]
    assert DS.dokumen_id.is_unique and not DS.dokumen_id.isin(set(D.dokumen_id)).any()     # satu berkas per peraturan, tidak dobel
    D = pd.concat([D.assign(scan=False), DS.assign(scan=True)], ignore_index=True)
    icd2010 = set(pd.read_csv(os.path.join(ROOT, "pilot", "ref", "icd9cm_2010", "tabel_icd9cm_2010_prosedur.csv"), dtype=str).kode)

    # ---- RS dan dokumen dalam cakupan ----
    rs_ids = sorted(V.rs_id.unique())
    rs_i = {r: i for i, r in enumerate(rs_ids)}
    R = RS.set_index("rs_id").reindex(rs_ids)
    rs_tab = [[r, str(R.at[r, "nama_rs"]), "" if pd.isna(R.at[r, "kab_kota"]) else R.at[r, "kab_kota"],
               "" if pd.isna(R.at[r, "provinsi"]) else R.at[r, "provinsi"]] for r in rs_ids]
    dok_ids = sorted(V.dokumen_id.unique())
    dok_i = {d: i for i, d in enumerate(dok_ids)}
    Dd = D.set_index("dokumen_id").reindex(dok_ids)
    dok_tab = []
    for d in dok_ids:
        r = Dd.loc[d]
        url = r.pdf_url if isinstance(r.pdf_url, str) and r.pdf_url.startswith("https://") else ""
        det = r.detail_url if isinstance(r.detail_url, str) and r.detail_url.startswith("https://") else ""
        dok_tab.append([d, str(r.nama), "" if pd.isna(r.tahun) else str(int(r.tahun)), url, det, rs_i.get(r.rs_id, -1)] + [1] * bool(r.scan))

    # ---- tanda per baris ----
    V["harga"] = V.harga.astype(float)
    V["dasar"] = (V.komponen == "total") & V.varian.isna() & V.penanda_varian.isna()
    rsmed = V[V.dasar].groupby(["konsep_id_v2", "kelas", "rs_id"]).harga.median().reset_index()
    gk = rsmed.groupby(["konsep_id_v2", "kelas"]).harga
    kel = pd.concat([gk.median().rename("med"), gk.size().rename("n_rs"), gk.quantile(.1).rename("p10"), gk.quantile(.9).rename("p90")],
                    axis=1).reset_index()
    V = V.merge(kel[["konsep_id_v2", "kelas", "med", "n_rs"]], on=["konsep_id_v2", "kelas"], how="left")
    pencilan = V.dasar & (V.n_rs >= 3) & ((V.harga > 10 * V.med) | (V.harga < V.med / 10))
    V["fb"] = (np.where(pencilan, B_PENCILAN, 0) | np.where(V.verifikasi_harga == "tidak_cocok", B_TIDAK_COCOK, 0)
               | np.where(V.qc_masalah == True, B_QC, 0)  # noqa: E712
               | np.where(pencilan & V.dilihat.astype(bool), B_DILIHAT, 0)).astype(int)
    belum = V[pencilan & V.scan.astype(bool) & ~V.dilihat.astype(bool)]
    print(f"pencilan scan: {int((pencilan & V.scan.astype(bool)).sum())}, belum dicocokkan dengan gambar: {len(belum)}", belum.tarif_id.tolist()[:20])

    # ---- anggota: pusat, asal, kemiripan, kata pembeda ----
    A = A[pd.MultiIndex.from_frame(A[["konsep_id_v2", "kunci"]]).isin(pd.MultiIndex.from_frame(V[["konsep_id_v2", "kunci"]].drop_duplicates()))].copy()
    pusat = A[A.skor_tempel.isna() & (A.konsep_id == A.konsep_id_v2)].drop_duplicates("konsep_id_v2").set_index("konsep_id_v2").kunci
    A["pusat"] = A.konsep_id_v2.map(pusat)
    A["asal"] = np.select([A.kunci == A.pusat, A.konsep_id.str.contains("-L", regex=False), A.konsep_id != A.konsep_id_v2,
                           A.skor_tempel.notna()], ["pusat", "dilepas penjaga", "gabung ejaan", "ditempel"], "pusat konsep v1")
    A.loc[A.konsep_id.str.endswith("-KN"), "asal"] = "kelas dari nama"
    A.loc[A.konsep_id.str.endswith("-SC"), "asal"] = "ejaan di buku scan"
    teks_saja = pd.MultiIndex.from_frame(A[["konsep_id_v2", "kunci"]]).isin(pd.MultiIndex.from_frame(Q[["konsep_id_v2", "kunci"]]))
    A.loc[A.konsep_id.str.endswith("-SC") & teks_saja, "asal"] = "nama pendek"
    # kemiripan huruf dihitung pada nama INTI, supaya "laboratorium sgpt alt" tidak dianggap jauh dari "sgpt alt"
    ik = A.kunci.map(lambda x: " ".join(inti(x)) or x)
    ip = A.pusat.map(lambda x: (" ".join(inti(x)) or x) if isinstance(x, str) else x)
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(pd.concat([ik, ip.dropna()]).unique())
    ok = A.pusat.notna()
    A.loc[ok, "mirip"] = np.asarray(l2(vec.transform(ik[ok])).multiply(l2(vec.transform(ip[ok]))).sum(1)).ravel()
    # nama yang hanya beda spasi (OCR terpecah, "w i d a l" = "widal") dianggap mirip penuh
    rapat = ok & (ik.str.replace(" ", "", regex=False) == ip.fillna("").str.replace(" ", "", regex=False))
    A.loc[rapat, "mirip"] = 1.0
    A["pembeda"] = [" ".join(sorted((kata(k) ^ kata(p)) & KATA_PEMBEDA)) if isinstance(p, str) else ""
                    for k, p in zip(A.kunci, A.pusat)]
    KK = ["konsep_id_v2", "kunci"]          # kunci yang sama bisa ada di dua konsep (baris scan yang tandanya berlawanan)
    st = V.groupby(KK).agg(n_baris_dev=("tarif_id", "size"), n_rs_dev=("rs_id", "nunique"))
    con = V.groupby(KK + ["nama_asli"]).size().reset_index(name="n").sort_values("n", ascending=False, kind="stable").drop_duplicates(KK)
    st["contoh"] = con.set_index(KK).nama_asli
    pen = V.dropna(subset=["penanda_varian"]).assign(p=V.penanda_varian.str.split(";")).explode("p")
    st["penanda"] = pen[pen.p != ""].groupby(KK).p.agg(lambda s: ";".join(sorted(set(s))))
    A = A.join(st, on=KK)

    # ---- tautan kode ----
    TK = pd.read_csv(os.path.join(NB, "out", "tautan_kode.csv.gz"), dtype={"kode": str})
    allA = pd.read_csv(os.path.join(NB, "out_v2", "anggota_v2.csv.gz"), usecols=["konsep_id", "konsep_id_v1", "konsep_id_v2", "skor_tempel"])
    TK = tautan_konsep(allA, TK).rename(columns={"konsep_v2": "k2"})
    TK["non2010"] = (TK.kode_sistem == "ICD-9-CM") & ~TK.kode.isin(icd2010)
    TK = TK[TK.k2.isin(set(V.konsep_id_v2))]

    # ---- pasangan mirip yang tidak digabung (di bawah ambang / ditolak penjaga) ----
    key2k = dict(zip(A.kunci, A.konsep_id_v2))
    M = pd.concat([pd.read_csv(os.path.join(NB, "out", "di_bawah_ambang.csv.gz")).assign(alasan="skor di bawah ambang 0,90"),
                   pd.read_csv(os.path.join(NB, "out", "ditolak_penjaga.csv.gz"))])
    M["ka"], M["kb"] = M.kunci.map(key2k), M.pusat.map(key2k)
    M = M.dropna(subset=["ka", "kb"])
    M = M[M.ka != M.kb]
    mirip_per = {}
    for a, b, ku, pu, sk, al in zip(M.ka, M.kb, M.kunci, M.pusat, M.skor, M.alasan):
        mirip_per.setdefault(a, []).append((b, ku, pu, sk, al))
        mirip_per.setdefault(b, []).append((a, pu, ku, sk, al))

    # ---- tanda per konsep ----
    Cd = V.groupby("konsep_id_v2").agg(n_rs=("rs_id", "nunique"), n_kunci=("kunci", "nunique"), n_baris=("tarif_id", "size"))
    Cd["fb"] = sum(((V.fb & b) > 0).groupby(V.konsep_id_v2).any() * b for b in (B_PENCILAN, B_TIDAK_COCOK, B_QC))
    Cd["semua_scan"] = V.scan.astype(bool).groupby(V.konsep_id_v2).all()
    Cd["n_rs_scan"] = V[V.scan].groupby("konsep_id_v2").rs_id.nunique().reindex(Cd.index).fillna(0).astype(int)
    kdom = rsmed.groupby(["konsep_id_v2", "kelas"]).size().reset_index(name="n").sort_values("n", ascending=False).drop_duplicates("konsep_id_v2")
    kdom = kdom.merge(kel, on=["konsep_id_v2", "kelas"])
    kdom = kdom[kdom.n_rs >= 3].set_index("konsep_id_v2")
    Cd["rasio"] = (kdom.p90 / kdom.p10).reindex(Cd.index)
    Ag = pd.DataFrame(dict(jauh=(A.mirip < 0.5).groupby(A.konsep_id_v2).any(), pembeda=(A.pembeda != "").groupby(A.konsep_id_v2).any()))
    Cd = Cd.join(Ag).join(C.set_index("konsep_id_v2")[["nama_baku", "nama_tampil", "kategori", "n_konsep_v1"]])
    for k in Cd.index[Cd.nama_baku.isin(keluar)]:     # pusat termasuk nama gold: pakai anggota terbanyak yang tersisa
        top = A[A.konsep_id_v2 == k].sort_values("n_baris_dev", ascending=False).kunci.iloc[0]
        Cd.at[k, "nama_baku"] = Cd.at[k, "nama_tampil"] = top.split(" | ")[0]
    # konsep lama yang di penjelajah hanya punya baris scan: pakai nama dari buku scan, bukan dari dokumen yang tidak ditampilkan
    sering = lambda kol: (V[V.konsep_id_v2.isin(set(Cd.index[Cd.semua_scan]))].groupby(["konsep_id_v2", kol]).size().reset_index(name="n")  # noqa: E731
                          .sort_values(["n", kol], ascending=[False, True]).drop_duplicates("konsep_id_v2").set_index("konsep_id_v2")[kol])
    hs = Cd.index[Cd.semua_scan]
    Cd.loc[hs, "nama_tampil"], Cd.loc[hs, "nama_baku"] = sering("nama_asli").reindex(hs), sering("kunci").reindex(hs).str.split(" | ", regex=False).str[0]
    idx = Cd.index
    mitra_batas, tabel_batas, serumah = batas_dipisah(V, rsmed, Cd.nama_tampil.astype(str), Cd.n_rs)
    ne = TK[TK.relasi == "exact"].groupby("k2").size()
    kinc = set(ne[ne >= 2].index)
    kn = set(TK.k2[(TK.relasi != "related") & TK.non2010])
    fl = (np.where(Cd.fb.to_numpy() & B_PENCILAN, T_PENCILAN, 0) | np.where(Cd.fb.to_numpy() & B_TIDAK_COCOK, T_TIDAK_COCOK, 0)
          | np.where(Cd.pembeda.fillna(False).to_numpy(bool), T_PEMBEDA, 0) | np.where(Cd.jauh.fillna(False).to_numpy(bool), T_JAUH, 0)
          | np.where((Cd.rasio > 10).to_numpy(), T_LEBAR, 0) | np.array([T_KODE if k in kinc else 0 for k in idx])
          | np.array([T_NON2010 if k in kn else 0 for k in idx]) | np.where((Cd.n_konsep_v1 >= 2).to_numpy(), T_GABUNG, 0)
          | np.array([T_LEPAS if "-L" in k else 0 for k in idx]) | np.array([T_BATAS if k in mitra_batas else 0 for k in idx]))
    Cd["tanda"] = fl.astype(int)
    Cd = Cd.sort_values(["n_rs", "n_baris"], ascending=False)

    kat_list = sorted(Cd.kategori.dropna().unique())
    kat_i = {k: i for i, k in enumerate(kat_list)}
    kelas_list = sorted(V.kelas.dropna().unique())
    kelas_i = {k: i for i, k in enumerate(kelas_list)}
    komp_list = sorted(V.komponen.dropna().unique())
    komp_i = {k: i for i, k in enumerate(komp_list)}
    multi, tunggal = [], []
    for k, tampil, baku, kat, nrs, nk, nb, td, ras, ns in zip(Cd.index, Cd.nama_tampil, Cd.nama_baku, Cd.kategori, Cd.n_rs, Cd.n_kunci,
                                                             Cd.n_baris, Cd.tanda, Cd.rasio, Cd.n_rs_scan):
        tampil, baku = str(tampil), str(baku)
        if nrs >= 2:
            multi.append([k, tampil, None if baku.lower() == tampil.lower() else baku, kat_i.get(kat, -1), int(nrs), int(nk), int(nb),
                          int(td), None if pd.isna(ras) else round(float(ras), 2), shard_of(k)] + [int(ns)] * bool(ns))
        else:
            tunggal.append([k, tampil, kat_i.get(kat, -1), int(nk), int(nb), int(td), shard_of(k)] + [1] * bool(ns))
    baku_of = dict(zip(Cd.index, Cd.nama_baku))
    A["tampil_kunci"] = A.kunci.map(tanpa_awalan_kode)          # kode item tidak ditampilkan, termasuk pada kunci yang kodenya ditahan
    kunci_tab = [[kk, k2] for kk, k2 in zip(A.tampil_kunci, A.konsep_id_v2) if k2 in baku_of and kk.split(" | ")[0] != baku_of[k2]]

    # ---- detail per konsep, dikelompokkan per shard (string diinternir per shard) ----
    nrs_of = dict(zip(Cd.index, Cd.n_rs))
    A = A[A.konsep_id_v2.isin(set(Cd.index))].sort_values(["konsep_id_v2", "n_rs_dev", "n_baris_dev"], ascending=[True, False, False])
    A["j"] = A.groupby("konsep_id_v2").cumcount()
    V = V.merge(A[["konsep_id_v2", "kunci", "j"]], on=["konsep_id_v2", "kunci"], how="left")
    V = V.sort_values(["konsep_id_v2", "rs_id", "dokumen_id", "halaman"]).reset_index(drop=True)
    multi_rs = V.konsep_id_v2.map(nrs_of).to_numpy() >= 2
    keep_m = multi_rs | (V.fb.to_numpy() > 0) | V.scan.to_numpy(bool)
    V["mentah"] = np.where(keep_m & V.baris_mentah.notna(), V.baris_mentah.astype(str).str.slice(0, 120), None)
    V["var"] = np.where(V.varian.notna(), V.varian, V.penanda_varian)
    # rincian komponen turunan (pilot/out/komponen_turunan): "jasa sarana Rp 4.050.000 + jasa pelayanan Rp 4.050.000"
    KP = pd.read_csv(os.path.join(ROOT, "pilot", "out", "komponen_turunan", "komponen_dari_baris.csv.gz"))
    KP["teks"] = KP.label + " " + KP.harga.map(rp)
    rinci_of = KP.sort_values(["tarif_id", "urutan"]).groupby("tarif_id").teks.agg(" + ".join)
    V["rinci"] = V.tarif_id.map(rinci_of).where(~V.scan, V.rinci_scan)
    V["rinci"] = [" · ".join(x for x in (a, b) if isinstance(x, str) and x) or None for a, b in zip(V.rinci, V.catatan_label)]
    cols = dict(rs=V.rs_id.map(rs_i).to_numpy(), dok=V.dokumen_id.map(dok_i).to_numpy(), mem=V.j.fillna(-1).astype(int).to_numpy(),
                kel=V.kelas.map(kelas_i).fillna(-1).astype(int).to_numpy(), komp=V.komponen.map(komp_i).fillna(-1).astype(int).to_numpy(),
                harga=V.harga.astype(np.int64).to_numpy(), hal=V.halaman.fillna(-1).astype(int).to_numpy(), fb=V.fb.to_numpy(),
                bukti=V.bukti.astype(int).to_numpy())
    obj = dict(var=V["var"].to_numpy(object), sat=V.satuan.where(V.scan).to_numpy(object), mentah=V.mentah.to_numpy(object),
               judul=V.judul_bagian.astype(object).where(V.judul_bagian.notna(), None).to_numpy(object),
               rinci=V.rinci.astype(object).where(V.rinci.notna(), None).to_numpy(object))
    kons = V.konsep_id_v2.to_numpy(object)
    starts = np.flatnonzero(np.r_[True, kons[1:] != kons[:-1]])
    ends = np.r_[starts[1:], len(kons)]
    # anggota dan kode per konsep sebagai daftar polos (jauh lebih cepat daripada memotong DataFrame per konsep)
    kosong = lambda s: s.astype(object).where(s.notna(), None).tolist()  # noqa: E731
    Ag2 = {}
    for k, *r in zip(A.konsep_id_v2, A.tampil_kunci, kosong(A.contoh), A.n_rs_dev, A.n_baris_dev, A.asal, kosong(A.skor_tempel), kosong(A.mirip),
                     A.pembeda, kosong(A.penanda)):
        Ag2.setdefault(k, []).append(r)
    TK["exact"] = TK.relasi == "exact"
    TK = TK[TK.exact | (TK.groupby(["k2", "exact"]).cumcount() < 5)].sort_values("exact", ascending=False, kind="stable")   # semua exact, lalu 5 teratas lainnya
    kode_per = {}
    for k, *r in zip(TK.k2, TK.kode_sistem, TK.kode, kosong(TK.nama_kode), TK.relasi, TK.skor, kosong(TK.modifier), TK.non2010):
        kode_per.setdefault(k, []).append(r)
    shards = {}
    for s0, e0 in zip(starts, ends):
        k = kons[s0]
        sh = shards.setdefault(shard_of(k), {"s": [], "si": {}, "k": {}})
        S, SI = sh["s"], sh["si"]

        def s_(x, S=S, SI=SI):
            if x is None or (isinstance(x, float) and np.isnan(x)) or x == "":
                return -1
            x = str(x)
            j = SI.get(x)
            if j is None:
                j = SI[x] = len(S)
                S.append(x)
            return j
        anggota = [[s_(kc), s_(ct), int(nr), int(nb), s_(asal), None if sk is None else round(float(sk), 3),
                    None if mr is None else round(float(mr), 2), s_(pb), s_(pv)] for kc, ct, nr, nb, asal, sk, mr, pb, pv in Ag2[k]]
        for a in anggota:                    # -1 (kosong) di ujung tidak ditulis
            while a[-1] == -1 and len(a) > 7:
                a.pop()
        sl = slice(s0, e0)
        # urutan kolom baris sama dengan urai() di app.js; nilai bawaan di ujung tidak ditulis (BAWAAN)
        baris = [list(t) for t in zip(cols["rs"][sl].tolist(), cols["dok"][sl].tolist(), cols["mem"][sl].tolist(), cols["kel"][sl].tolist(),
                                      cols["komp"][sl].tolist(), cols["harga"][sl].tolist(), cols["hal"][sl].tolist(),
                                      [s_(x) for x in obj["mentah"][sl]], [s_(x) for x in obj["judul"][sl]], cols["fb"][sl].tolist(),
                                      [s_(x) for x in obj["var"][sl]], [s_(x) for x in obj["rinci"][sl]], cols["bukti"][sl].tolist(),
                                      [s_(x) for x in obj["sat"][sl]])]
        for b in baris:
            while len(b) > 9 and b[-1] == BAWAAN[len(b) - 1]:
                b.pop()
        kode = [[sis, str(kd), s_(nm), rel, round(float(sk), 3), s_(mod if isinstance(mod, str) else None), bool(n10)]
                for sis, kd, nm, rel, sk, mod, n10 in kode_per.get(k, [])]
        lain = mitra_batas.get(k, [])[:6]          # layanan yang sama dengan batas ukuran lain, lalu konsep mirip lainnya
        mirip = [[b, s_(baku_of[k]), s_(baku_of[b]), None, s_(al), s_(teks_batas(bb))] for b, bb, al in lain]
        sudah = {b for b, *_ in lain}
        mirip += [[b, s_(ku), s_(pu), round(float(sk), 3), s_(al)]
                  for (b, ku, pu, sk, al) in sorted(mirip_per.get(k, []), key=lambda x: -x[3]) if b in nrs_of and b not in sudah][:6 - len(mirip)]
        sh["k"][k] = [anggota, baris, kode, mirip]
    ukuran = sum(tulis(f"detail/{n:03d}.json", {"s": sh["s"], "k": sh["k"]}) for n, sh in shards.items())

    # ---- paket (dari graf v3: node Paket, TERDIRI_DARI, ADALAH_PAKET, HARGA_PAKET); dokumen pengembangan saja ----
    GV = os.path.join(ROOT, "pilot", "out", "graf_v3")
    GN = pd.concat([pd.read_csv(os.path.join(GV, "nodes.csv.gz"), keep_default_na=False), NS])
    GN = GN[GN.label == "Paket"]
    ES = pd.read_csv(os.path.join(GRAF_SCAN, "edges.csv.gz"), keep_default_na=False)
    GE = pd.concat([pd.read_csv(os.path.join(GV, "edges.csv.gz"), keep_default_na=False), ES])
    GE = GE[GE.relasi.isin(["TERDIRI_DARI", "ADALAH_PAKET", "HARGA_PAKET"])]
    nama_k = dict(zip(C.konsep_id_v2, C.nama_tampil))
    nama_k.update(dict(zip(Cd.index, Cd.nama_tampil)))
    pk = {}
    for r in GN.itertuples():
        pr = json.loads(r.props)
        pk[r.id.split(":", 1)[1]] = dict(n=r.nama, isi=[[c, nama_k.get(c, c)] for c in pr["isi"]], b=[])
    n_pk_gold = 0
    for r in GE[GE.relasi == "HARGA_PAKET"].itertuples():
        pr = json.loads(r.props)
        rs, pid = r.sumber.split(":", 1)[1], r.target.split(":", 1)[1]
        if pr["dokumen_id"] not in dok_i or rs not in rs_i:
            continue
        if pr.get("sumber_harga", pr["sumber"]) == "paket di PDF":
            tids, src, fl = pr["tarif_id"], 0, int(pr["dugaan_per_item"])
            items = [[pr["nama_asli"], pr["harga"], (pr["halaman"] or [-1])[0]]]
        else:
            tids, src, fl = [d["tarif_id"] for d in pr["rincian"]], 1, int(pr["rs_juga_punya_harga_paket"])
            items = [[d["nama"], d["harga"], d["halaman"] if d["halaman"] else -1] for d in pr["rincian"]]
        if any(t in sembunyi for t in tids):
            n_pk_gold += 1
            continue
        pk[pid]["b"].append([rs_i[rs], dok_i[pr["dokumen_id"]], pr["kelas"], int(pr["harga"]), src, items, fl])
    pk = {p: v for p, v in pk.items() if v["b"]}
    for v in pk.values():
        v["b"].sort(key=lambda b: (b[2] != "Non-kelas", b[2], b[3]))
    sbg, dlm = {}, {}
    for r in GE[GE.relasi == "ADALAH_PAKET"].itertuples():
        k, p = r.sumber.split(":", 1)[1], r.target.split(":", 1)[1]
        if k in nrs_of and p in pk:
            sbg.setdefault(k, []).append(p)
    for r in GE[GE.relasi == "TERDIRI_DARI"].itertuples():
        p, k = r.sumber.split(":", 1)[1], r.target.split(":", 1)[1]
        if k in nrs_of and p in pk:
            dlm.setdefault(k, []).append(p)
    ringkas_pk = dict(paket=len(pk), baris_pdf=sum(b[4] == 0 for v in pk.values() for b in v["b"]),
                      baris_jumlah=sum(b[4] == 1 for v in pk.values() for b in v["b"]), dikeluarkan_gold=n_pk_gold,
                      konsep_paket=len(sbg), konsep_isi=len(dlm))

    # ---- meta ----
    teks = open(os.path.join(ROOT, "pilot", "out", "graf_v3", "RINGKASAN_graf_v3.md"), encoding="utf-8").read()
    to_d = lambda s: {a: int(b) for a, b in re.findall(r"'([A-Za-z_]+)': (\d+)", s)}  # noqa: E731
    tambah = lambda d, s: {k: d.get(k, 0) + int(s.get(k, 0)) for k in sorted(set(d) | set(s.index), key=lambda k: -(d.get(k, 0) + int(s.get(k, 0))))}  # noqa: E731
    meta = dict(dibuat=datetime.date.today().isoformat(), versi_konsep=VERSI,
                graf=dict(node=int(re.search(r"\| node \| ([\d,]+) \|", teks).group(1).replace(",", "")) + len(NS),
                          relasi=int(re.search(r"\| relasi \| ([\d,]+) \|", teks).group(1).replace(",", "")) + len(ES),
                          node_per_label=tambah(to_d(re.search(r"Node per label: (\{.*\})", teks).group(1)), NS.label.value_counts()),
                          relasi_per_jenis=tambah(to_d(re.search(r"Relasi per jenis: (\{.*\})", teks).group(1)), ES.relasi.value_counts())),
                cakupan=dict(dokumen=len(dok_ids), rs=len(rs_ids), baris=int(len(V)), konsep=len(Cd), kunci=int(V.kunci.nunique()),
                             konsep_2rs=len(multi), dokumen_semua=n_dok_teks, rs_semua=n_rs_teks,
                             scan=dict(n_scan, dokumen=len(DS), rs=int(X.rs_id.nunique()), konsep=int((Cd.n_rs_scan > 0).sum()),
                                       daftar=[[dok_i[d], int(n)] for d, n in X.groupby("dokumen_id").size().items()],
                                       nama_pendek=dict(baris=len(Q), rs=int(Q.rs_id.nunique()), konsep=int(Q.konsep_id_v2.nunique())), rs_baru=len(set(X.rs_id) - set(V.rs_id[~V.scan])), konsep_juga_teks=int(((Cd.n_rs_scan > 0) & ~Cd.semua_scan).sum())),
                             kunci_gold_dikeluarkan=len(keluar)),
                jumlah_tanda=[int(((Cd.tanda & (1 << i)) > 0).sum()) for i in range(N_TANDA)],
                jumlah_tanda_2rs=[int(((Cd.tanda[Cd.n_rs >= 2] & (1 << i)) > 0).sum()) for i in range(N_TANDA)],
                batas=dict(konsep=len(mitra_batas), serumah=serumah, pasangan=[[a, b, -1 if kl is None else kelas_i[kl]] for a, b, kl in tabel_batas]),
                kategori=kat_list, kelas=kelas_list, komponen=komp_list, n_shard=N_SHARD, paket=ringkas_pk)
    u = {"meta.json": tulis("meta.json", meta), "konsep.json": tulis("konsep.json", multi, True),
         "konsep_1rs.json": tulis("konsep_1rs.json", tunggal, True), "kunci.json": tulis("kunci.json", kunci_tab, True),
         "rs.json": tulis("rs.json", rs_tab, True), "dok.json": tulis("dok.json", dok_tab, True),
         "paket.json": tulis("paket.json", {"p": pk, "k": sbg, "a": dlm})}
    print(json.dumps(meta["cakupan"]), meta["jumlah_tanda"], meta["jumlah_tanda_2rs"], json.dumps(ringkas_pk))
    print({k: f"{v / 1e6:.2f} MB" for k, v in u.items()}, f"detail: {ukuran / 1e6:.1f} MB dalam {len(shards)} berkas")


if __name__ == "__main__":
    main()
