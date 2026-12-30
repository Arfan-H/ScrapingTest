"""Data untuk penjelajah graf v3 (pilot/penjelajah/) -- hanya DOKUMEN PENGEMBANGAN.

Cakupan sengaja dibatasi pada dokumen di pilot/eval/gold/dokumen_dikecualikan.csv (dokumen yang sudah dipakai saat
pengembangan), supaya dokumen gold set ekstraksi v3 dan pool cadangan tidak terbuka untuk ditinjau. Nama yang ada di
lembar gold pasangan (eksperimen/nama_baku/out/gold_pasangan_v1.xlsx) juga dikeluarkan, supaya penilaian pasangan
tetap buta.

Masukan (hanya dibaca): eksperimen/nama_baku/out_v2/{varian_v2,anggota_v2,konsep_v2}.csv.gz,
eksperimen/nama_baku/out/{tautan_kode,di_bawah_ambang,ditolak_penjaga}.csv.gz, gold_pasangan_v1.xlsx (kolom nama saja),
pilot/out/dataset_v2/tarif_v2.csv.gz, pilot/out/dataset/{rumah_sakit,dokumen}.csv, pilot/ref/icd9cm_2010/,
pilot/out/graf_v3/RINGKASAN_graf_v3.md (angka ringkasan graf).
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
from gabung_ejaan import inti  # noqa: E402  nama inti v1.2 (tanpa pengisi, awalan kategori, kepanjangan singkatan)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
NB = os.path.join(ROOT, "eksperimen", "nama_baku")
OUT = os.path.join(ROOT, "pilot", "penjelajah", "data")
N_SHARD = 128
KATA_PEMBEDA = {"bahan", "alat", "sewa", "jasa", "bhp", "obat", "reagen", "reagensia", "kit", "baca", "bacaan",
                "ekspertise", "expertise", "interpretasi", "konsul", "konsultasi", "visite", "administrasi", "adm",
                "karcis", "film", "cetak", "cd", "pemakaian"}
# bit tanda per konsep (urutan dan arti sama dengan TANDA di app.js)
T_PENCILAN, T_TIDAK_COCOK, T_PEMBEDA, T_JAUH, T_LEBAR, T_KODE, T_NON2010, T_GABUNG, T_LEPAS = (1 << i for i in range(9))
# bit tanda per baris
B_PENCILAN, B_TIDAK_COCOK, B_QC = 1, 2, 4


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
    # label kolom turunan (pilot/out/label_kolom_turunan): "kolom k/n (judul tak terbaca)" diganti bila judul kolomnya
    # terbaca di PDF; dataset v2 tidak diubah. Asal label dicatat di kolom catatan.
    LK = pd.read_csv(os.path.join(ROOT, "pilot", "out", "label_kolom_turunan", "label_kolom.csv.gz"))
    lk = V[["tarif_id"]].merge(LK[["tarif_id", "jenis", "label", "sumber", "label_asli", "catatan"]], on="tarif_id", how="left")
    jen, lab = lk.jenis.to_numpy(object), lk.label.to_numpy(object)
    ada = lk.jenis.notna().to_numpy()
    V.loc[ada, "kelas"] = np.where(jen[ada] == "kelas", lab[ada], "Non-kelas")
    for j, kol, nilai in (("komponen", "komponen", None), ("total", "komponen", "total"), ("varian", "varian", None)):
        m = ada & (jen == j)
        V.loc[m, kol] = lab[m] if nilai is None else nilai
    V["catatan_label"] = np.where(ada, "Kelas/kolom dibaca dari " + lk.sumber.fillna("").astype(str) + " (label parser: "
                                  + lk.label_asli.fillna("").astype(str) + ")" + np.where(lk.catatan.notna(), "; " + lk.catatan.fillna("").astype(str), ""),
                                  np.where(lk.catatan.notna(), "Judul kolom tak terbaca; " + lk.catatan.fillna("").astype(str), None))
    A = pd.read_csv(os.path.join(NB, "out_v2", "anggota_v2.csv.gz"))
    C = pd.read_csv(os.path.join(NB, "out_v2", "konsep_v2.csv.gz"))
    RS = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset", "rumah_sakit.csv"))
    D = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset", "dokumen.csv"))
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
        dok_tab.append([d, str(r.nama), "" if pd.isna(r.tahun) else str(int(r.tahun)), url, det, rs_i.get(r.rs_id, -1)])

    # ---- tanda per baris ----
    V["harga"] = V.harga.astype(float)
    V["dasar"] = (V.komponen == "total") & V.varian.isna() & V.penanda_varian.isna()
    rsmed = V[V.dasar].groupby(["konsep_id_v2", "kelas", "rs_id"]).harga.median().reset_index()
    kel = rsmed.groupby(["konsep_id_v2", "kelas"]).harga.agg(med="median", n_rs="size",
                                                            p10=lambda s: s.quantile(.1), p90=lambda s: s.quantile(.9)).reset_index()
    V = V.merge(kel[["konsep_id_v2", "kelas", "med", "n_rs"]], on=["konsep_id_v2", "kelas"], how="left")
    pencilan = V.dasar & (V.n_rs >= 3) & ((V.harga > 10 * V.med) | (V.harga < V.med / 10))
    V["fb"] = (np.where(pencilan, B_PENCILAN, 0) | np.where(V.verifikasi_harga == "tidak_cocok", B_TIDAK_COCOK, 0)
               | np.where(V.qc_masalah == True, B_QC, 0)).astype(int)  # noqa: E712

    # ---- anggota: pusat, asal, kemiripan, kata pembeda ----
    A = A[A.kunci.isin(set(V.kunci))].copy()
    pusat = A[A.skor_tempel.isna() & (A.konsep_id == A.konsep_id_v2)].drop_duplicates("konsep_id_v2").set_index("konsep_id_v2").kunci
    A["pusat"] = A.konsep_id_v2.map(pusat)
    A["asal"] = np.select([A.kunci == A.pusat, A.konsep_id.str.contains("-L", regex=False), A.konsep_id != A.konsep_id_v2,
                           A.skor_tempel.notna()], ["pusat", "dilepas penjaga", "gabung ejaan", "ditempel"], "pusat konsep v1")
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
    st = V.groupby("kunci").agg(n_baris_dev=("tarif_id", "size"), n_rs_dev=("rs_id", "nunique"))
    con = V.groupby(["kunci", "nama_asli"]).size().reset_index(name="n").sort_values("n", ascending=False).drop_duplicates("kunci")
    st["contoh"] = con.set_index("kunci").nama_asli
    pen = V.dropna(subset=["penanda_varian"]).assign(p=V.penanda_varian.str.split(";")).explode("p")
    st["penanda"] = pen[pen.p != ""].groupby("kunci").p.agg(lambda s: ";".join(sorted(set(s))))
    A = A.join(st, on="kunci")

    # ---- tautan kode (v1 -> v1.2 lewat baris pusat konsep v1) ----
    TK = pd.read_csv(os.path.join(NB, "out", "tautan_kode.csv.gz"), dtype={"kode": str})
    allA = pd.read_csv(os.path.join(NB, "out_v2", "anggota_v2.csv.gz"), usecols=["konsep_id", "konsep_id_v1", "konsep_id_v2", "skor_tempel"])
    pz = allA[allA.skor_tempel.isna() & (allA.konsep_id == allA.konsep_id_v1)].drop_duplicates("konsep_id_v1")
    TK["k2"] = TK.konsep_id.map(dict(zip(pz.konsep_id_v1, pz.konsep_id_v2)))
    TK = TK.dropna(subset=["k2"]).assign(r=TK.relasi.map({"exact": 3, "broader": 2, "related": 1}))
    TK = TK.sort_values(["r", "skor"], ascending=False).drop_duplicates(["k2", "kode_sistem", "kode"])
    TK["non2010"] = (TK.kode_sistem == "ICD-9-CM") & ~TK.kode.isin(icd2010)
    kode_per = {k: g for k, g in TK.groupby("k2")}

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
    Cd = V.groupby("konsep_id_v2").agg(n_rs=("rs_id", "nunique"), n_kunci=("kunci", "nunique"), n_baris=("tarif_id", "size"),
                                      fb=("fb", lambda s: int(np.bitwise_or.reduce(s.to_numpy()))))
    kdom = rsmed.groupby(["konsep_id_v2", "kelas"]).size().reset_index(name="n").sort_values("n", ascending=False).drop_duplicates("konsep_id_v2")
    kdom = kdom.merge(kel, on=["konsep_id_v2", "kelas"])
    kdom = kdom[kdom.n_rs >= 3].set_index("konsep_id_v2")
    Cd["rasio"] = (kdom.p90 / kdom.p10).reindex(Cd.index)
    Ag = A.groupby("konsep_id_v2").agg(jauh=("mirip", lambda s: bool((s < 0.5).any())), pembeda=("pembeda", lambda s: bool((s != "").any())))
    Cd = Cd.join(Ag).join(C.set_index("konsep_id_v2")[["nama_baku", "nama_tampil", "kategori", "n_konsep_v1"]])
    for k in Cd.index[Cd.nama_baku.isin(keluar)]:     # pusat termasuk nama gold: pakai anggota terbanyak yang tersisa
        top = A[A.konsep_id_v2 == k].sort_values("n_baris_dev", ascending=False).kunci.iloc[0]
        Cd.at[k, "nama_baku"] = Cd.at[k, "nama_tampil"] = top.split(" | ")[0]
    idx = Cd.index
    kinc = {k for k, g in kode_per.items() if (g.relasi == "exact").sum() >= 2}
    kn = {k for k, g in kode_per.items() if g[g.relasi != "related"].non2010.any()}
    fl = (np.where(Cd.fb.to_numpy() & B_PENCILAN, T_PENCILAN, 0) | np.where(Cd.fb.to_numpy() & B_TIDAK_COCOK, T_TIDAK_COCOK, 0)
          | np.where(Cd.pembeda.fillna(False).to_numpy(bool), T_PEMBEDA, 0) | np.where(Cd.jauh.fillna(False).to_numpy(bool), T_JAUH, 0)
          | np.where((Cd.rasio > 10).to_numpy(), T_LEBAR, 0) | np.array([T_KODE if k in kinc else 0 for k in idx])
          | np.array([T_NON2010 if k in kn else 0 for k in idx]) | np.where((Cd.n_konsep_v1 >= 2).to_numpy(), T_GABUNG, 0)
          | np.array([T_LEPAS if "-L" in k else 0 for k in idx]))
    Cd["tanda"] = fl.astype(int)
    Cd = Cd.sort_values(["n_rs", "n_baris"], ascending=False)

    kat_list = sorted(Cd.kategori.dropna().unique())
    kat_i = {k: i for i, k in enumerate(kat_list)}
    kelas_list = sorted(V.kelas.dropna().unique())
    kelas_i = {k: i for i, k in enumerate(kelas_list)}
    komp_list = sorted(V.komponen.dropna().unique())
    komp_i = {k: i for i, k in enumerate(komp_list)}
    multi, tunggal = [], []
    for k, tampil, baku, kat, nrs, nk, nb, td, ras in zip(Cd.index, Cd.nama_tampil, Cd.nama_baku, Cd.kategori, Cd.n_rs, Cd.n_kunci,
                                                         Cd.n_baris, Cd.tanda, Cd.rasio):
        tampil, baku = str(tampil), str(baku)
        if nrs >= 2:
            multi.append([k, tampil, None if baku.lower() == tampil.lower() else baku, kat_i.get(kat, -1), int(nrs), int(nk), int(nb),
                          int(td), None if pd.isna(ras) else round(float(ras), 2), shard_of(k)])
        else:
            tunggal.append([k, tampil, kat_i.get(kat, -1), int(nk), int(nb), int(td), shard_of(k)])
    baku_of = dict(zip(Cd.index, Cd.nama_baku))
    kunci_tab = [[kk, k2] for kk, k2 in zip(A.kunci, A.konsep_id_v2) if k2 in baku_of and kk.split(" | ")[0] != baku_of[k2]]

    # ---- detail per konsep, dikelompokkan per shard (string diinternir per shard) ----
    nrs_of = dict(zip(Cd.index, Cd.n_rs))
    A = A[A.konsep_id_v2.isin(set(Cd.index))].sort_values(["konsep_id_v2", "n_rs_dev", "n_baris_dev"], ascending=[True, False, False])
    A["j"] = A.groupby("konsep_id_v2").cumcount()
    V = V.merge(A[["konsep_id_v2", "kunci", "j"]], on=["konsep_id_v2", "kunci"], how="left")
    V = V.sort_values(["konsep_id_v2", "rs_id", "dokumen_id", "halaman"]).reset_index(drop=True)
    multi_rs = V.konsep_id_v2.map(nrs_of).to_numpy() >= 2
    keep_m = multi_rs | (V.fb.to_numpy() > 0)
    V["mentah"] = np.where(keep_m & V.baris_mentah.notna(), V.baris_mentah.astype(str).str.slice(0, 120), None)
    V["var"] = np.where(V.varian.notna(), V.varian, V.penanda_varian)
    # rincian komponen turunan (pilot/out/komponen_turunan): "jasa sarana Rp 4.050.000 + jasa pelayanan Rp 4.050.000"
    KP = pd.read_csv(os.path.join(ROOT, "pilot", "out", "komponen_turunan", "komponen_dari_baris.csv.gz"))
    rp = lambda v: "Rp " + f"{int(v):,}".replace(",", ".")  # noqa: E731
    KP["teks"] = KP.label + " " + KP.harga.map(rp)
    rinci_of = KP.sort_values(["tarif_id", "urutan"]).groupby("tarif_id").teks.agg(" + ".join)
    V["rinci"] = V.tarif_id.map(rinci_of)
    V["rinci"] = [" · ".join(x for x in (a, b) if isinstance(x, str) and x) or None for a, b in zip(V.rinci, V.catatan_label)]
    cols = dict(rs=V.rs_id.map(rs_i).to_numpy(), dok=V.dokumen_id.map(dok_i).to_numpy(), mem=V.j.fillna(-1).astype(int).to_numpy(),
                kel=V.kelas.map(kelas_i).fillna(-1).astype(int).to_numpy(), komp=V.komponen.map(komp_i).fillna(-1).astype(int).to_numpy(),
                harga=V.harga.astype(np.int64).to_numpy(), hal=V.halaman.fillna(-1).astype(int).to_numpy(), fb=V.fb.to_numpy())
    obj = dict(var=V["var"].to_numpy(object), sat=V.satuan.to_numpy(object), mentah=V.mentah.to_numpy(object),
               judul=V.judul_bagian.astype(object).where(V.judul_bagian.notna(), None).to_numpy(object),
               rinci=V.rinci.astype(object).where(V.rinci.notna(), None).to_numpy(object))
    kons = V.konsep_id_v2.to_numpy(object)
    starts = np.flatnonzero(np.r_[True, kons[1:] != kons[:-1]])
    ends = np.r_[starts[1:], len(kons)]
    Ag2 = {k: g for k, g in A.groupby("konsep_id_v2", sort=False)}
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
        ag = Ag2[k]
        anggota = [[s_(r.kunci), s_(r.contoh), int(r.n_rs_dev), int(r.n_baris_dev), s_(r.asal),
                    None if pd.isna(r.skor_tempel) else round(float(r.skor_tempel), 3),
                    None if pd.isna(r.mirip) else round(float(r.mirip), 2), s_(r.pembeda), s_(r.penanda)] for r in ag.itertuples()]
        sl = slice(s0, e0)
        baris = [list(t) for t in zip(cols["rs"][sl].tolist(), cols["dok"][sl].tolist(), cols["mem"][sl].tolist(), cols["kel"][sl].tolist(),
                                      cols["komp"][sl].tolist(), [s_(x) for x in obj["var"][sl]], [s_(x) for x in obj["sat"][sl]],
                                      cols["harga"][sl].tolist(), cols["hal"][sl].tolist(), [s_(x) for x in obj["mentah"][sl]],
                                      [s_(x) for x in obj["judul"][sl]], cols["fb"][sl].tolist(), [s_(x) for x in obj["rinci"][sl]])]
        kode = []
        if k in kode_per:
            g = kode_per[k]
            g = pd.concat([g[g.relasi == "exact"], g[g.relasi != "exact"].head(5)])
            for r in g.itertuples():
                kode.append([r.kode_sistem, str(r.kode), s_(r.nama_kode), r.relasi, round(float(r.skor), 3),
                             s_(r.modifier if isinstance(r.modifier, str) else None), bool(r.non2010)])
        mirip = [[b, s_(ku), s_(pu), round(float(sk), 3), s_(al)]
                 for (b, ku, pu, sk, al) in sorted(mirip_per.get(k, []), key=lambda x: -x[3]) if b in nrs_of][:6]
        sh["k"][k] = [anggota, baris, kode, mirip]
    ukuran = sum(tulis(f"detail/{n:03d}.json", {"s": sh["s"], "k": sh["k"]}) for n, sh in shards.items())

    # ---- paket (dari graf v3: node Paket, TERDIRI_DARI, ADALAH_PAKET, HARGA_PAKET); dokumen pengembangan saja ----
    GV = os.path.join(ROOT, "pilot", "out", "graf_v3")
    GN = pd.read_csv(os.path.join(GV, "nodes.csv.gz"), keep_default_na=False)
    GN = GN[GN.label == "Paket"]
    GE = pd.read_csv(os.path.join(GV, "edges.csv.gz"), keep_default_na=False)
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
        if pr["sumber"] == "paket di PDF":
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
    meta = dict(dibuat=datetime.date.today().isoformat(), versi_konsep="nama baku v1.2 (awal, belum divalidasi)",
                graf=dict(node=int(re.search(r"\| node \| ([\d,]+) \|", teks).group(1).replace(",", "")),
                          relasi=int(re.search(r"\| relasi \| ([\d,]+) \|", teks).group(1).replace(",", "")),
                          node_per_label=to_d(re.search(r"Node per label: (\{.*\})", teks).group(1)),
                          relasi_per_jenis=to_d(re.search(r"Relasi per jenis: (\{.*\})", teks).group(1))),
                cakupan=dict(dokumen=len(dok_ids), rs=len(rs_ids), baris=int(len(V)), konsep=len(Cd), kunci=int(V.kunci.nunique()),
                             konsep_2rs=len(multi), dokumen_semua=int(D.dokumen_id.nunique()), rs_semua=int(RS.rs_id.nunique()),
                             kunci_gold_dikeluarkan=len(keluar)),
                jumlah_tanda=[int(((Cd.tanda & (1 << i)) > 0).sum()) for i in range(9)],
                jumlah_tanda_2rs=[int(((Cd.tanda[Cd.n_rs >= 2] & (1 << i)) > 0).sum()) for i in range(9)],
                kategori=kat_list, kelas=kelas_list, komponen=komp_list, n_shard=N_SHARD, paket=ringkas_pk)
    u = {"meta.json": tulis("meta.json", meta), "konsep.json": tulis("konsep.json", multi, True),
         "konsep_1rs.json": tulis("konsep_1rs.json", tunggal, True), "kunci.json": tulis("kunci.json", kunci_tab, True),
         "rs.json": tulis("rs.json", rs_tab, True), "dok.json": tulis("dok.json", dok_tab, True),
         "paket.json": tulis("paket.json", {"p": pk, "k": sbg, "a": dlm})}
    print(json.dumps(meta["cakupan"]), meta["jumlah_tanda"], meta["jumlah_tanda_2rs"], json.dumps(ringkas_pk))
    print({k: f"{v / 1e6:.2f} MB" for k, v in u.items()}, f"detail: {ukuran / 1e6:.1f} MB dalam {len(shards)} berkas")


if __name__ == "__main__":
    main()
