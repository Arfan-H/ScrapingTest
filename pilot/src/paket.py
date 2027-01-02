"""Paket pemeriksaan untuk LAPISAN GRAF: nama layanan yang menggabungkan >= 2 tes tunggal ("SGOT, SGPT"), dan harga
gabungannya di setiap RS.

Dipakai hanya oleh bangun_graf_v3.py (node Paket + relasi TERDIRI_DARI, ADALAH_PAKET, HARGA_PAKET). Penjelajah membacanya
dari graf. Data tabular (tarif_v2, varian_v2, komponen_turunan) TIDAK diubah dan tidak diberi baris jumlahan.

Aturan:
- Nama paket: >= 2 tes laboratorium tunggal yang dipisah koma, "+", "&", ";" atau "dan" di luar kurung, atau daftar di dalam
  kurung ("Elektrolit (Na, K, Cl)").
  - Garis miring "/" BUKAN pemisah paket. 59% nama "A/B" berharga setara satu item, dan banyak yang sinonim
    ("AST/SGOT", "Urea/Ureum").
- Tes tunggal: konsep nama baku kategori Laboratorium di >= 5 RS yang namanya spesifik (bukan hanya "IgM",
  "direk", ...).
  - Bagian yang hanya penanda mewarisi kata kepala bagian pertama ("Bilirubin total, direk" -> "bilirubin direk").
- Keputusan per kunci nama: kunci dianggap paket bila >= 60% baris bernama-berpemisah di kunci itu terurai ke susunan tes
  yang sama. Kunci yang konsepnya justru salah satu tes penyusunnya dilewati.
- Harga paket di PDF: baris komponen total tanpa penanda varian, apa adanya.
  - Ditandai "mungkin harga per item" bila harganya hampir sama dengan satu item (posisi < 0,15 di antara harga satu
    item dan jumlah item, skala log).
  - Pembandingnya harga tes itu di dokumen yang sama bila ada; bila tidak, median antar-RS dikali indeks harga dokumen.
- Jumlah item terpisah: di dokumen (dan RS) yang menarifkan semua tes penyusun secara terpisah, per kelas.
  - Setiap tes harus punya tepat satu harga (komponen total, tanpa penanda varian). Bila tidak, dicoba per judul tabel
    yang sama.
  - Bila masih ganda, dilewati dan dihitung "ambigu".
"""
import math
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
NB = os.path.join(ROOT, "eksperimen", "nama_baku")
sys.path.insert(0, NB)
from batas_ukuran import tanda_baku  # noqa: E402
from gabung_ejaan import fon, inti, kata_fonetik, kunci_inti  # noqa: E402
from normalisasi import norm_name_v2  # noqa: E402

DAN = re.compile(r"\s*(?:,|\+|&|\bdan\b|\band\b)\s*", re.I)
ADA_PEMISAH = re.compile(r"[,+&]|\bdan\b|\band\b", re.I)
BUKAN_TES = re.compile(r"[/,+&]|\bdan\b|transfusi|tranfusi|pengambilan|kantong", re.I)   # nama majemuk / tindakan
GENERIK = {kata_fonetik(t) for t in
           "igm igg iga ige ig m g a total direk direct indirek indirect kuantitatif kualitatif rapid elisa darah urine urin "
           "serum plasma rutin lengkap test tes cito sewaktu puasa jam anti ab ag antibodi antigen 2 pp narkoba narkotika".split()}
MIN_RS = 5
PORSI_KUNCI = 0.6
AMBANG_PER_ITEM = 0.15
ATURAN = ("nama >= 2 tes laboratorium tunggal dipisah koma/+/&/dan atau daftar dalam kurung; '/' bukan pemisah paket; "
          "harga gabungan RS lain = jumlah harga item terpisah per dokumen dan kelas")


def pecah_atas(s):
    """Pisah s pada pemisah DAN yang berada di luar kurung."""
    out, d, cur, i = [], 0, "", 0
    while i < len(s):
        ch = s[i]
        if ch in "([":
            d += 1
        elif ch in ")]":
            d = max(0, d - 1)
        if d == 0:
            m = DAN.match(s, i)
            if m and m.end() > i:
                out.append(cur)
                cur, i = "", m.end()
                continue
        cur += ch
        i += 1
    out.append(cur)
    return [p.strip(" .-*") for p in out if p.strip(" .-*")]


class Peta:
    """Pemetaan teks bagian -> konsep tes tunggal (lewat kunci nama baku, lalu lewat inti fonetik)."""

    def __init__(self, A, C):
        self.nrs = dict(zip(C.konsep_id_v2, C.n_rs))
        self.nama = dict(zip(C.konsep_id_v2, C.nama_tampil))
        self.kmap = dict(zip(A.kunci, A.konsep_id_v2))
        self.imap = {}
        for k, c in self.kmap.items():
            f = kunci_inti(k)
            if f and (f not in self.imap or self.nrs.get(c, 0) > self.nrs.get(self.imap[f], 0)):
                self.imap[f] = c
        self.sah = {r.konsep_id_v2 for r in C.itertuples()
                    if r.kategori == "Laboratorium" and r.n_rs >= MIN_RS and isinstance(r.nama_baku, str)
                    and not self.generik(r.nama_baku) and not BUKAN_TES.search(str(r.nama_tampil))}

    @staticmethod
    def generik(teks):
        t = fon(inti(norm_name_v2(teks)[0]))
        return not t or set(t) <= GENERIK

    def tes(self, teks):
        k = norm_name_v2(tanda_baku(teks))[0]
        c = self.kmap.get(k)
        if c not in self.sah:
            c = self.imap.get(kunci_inti(k))
        return c if c in self.sah else None

    def urai(self, nama):
        """-> tuple konsep tes tunggal (urut sesuai nama) atau None."""
        s = re.sub(r"^\s*(?:\d+[.)]?|[a-z][.)]|[ivx]+[.)])\s+", "", str(nama), flags=re.I).strip(" *-")
        m = re.fullmatch(r"(.*?)\(([^()]*)\)\s*", s)
        parts = pecah_atas(m.group(2)) if m and len(pecah_atas(m.group(2))) >= 2 else pecah_atas(s)
        if len(parts) < 2:
            return None
        kepala = parts[0].split()
        ids = []
        for i, p in enumerate(parts):
            pref = [" ".join(kepala[:L]) + " " + p for L in (2, 1) if i > 0 and len(kepala) > L]
            urut = pref + [p] if self.generik(p) else [p] + pref
            c = next((x for x in map(self.tes, urut) if x), None)
            if c is None:
                return None
            ids.append(c)
        return tuple(ids) if len(set(ids)) == len(ids) else None


def rp(v):
    return "Rp " + f"{int(round(v)):,}".replace(",", ".")


def bangun(V, A, C, T):
    """V = varian_v2 (tarif_id, dokumen_id, rs_id, konsep_id_v2, kunci, nama_asli, kelas, komponen, varian, penanda_varian,
    harga); T = tarif_v2 (tarif_id, halaman, judul_bagian).
    -> (paket, baris_pdf, jumlah, ringkas) sebagai DataFrame/dict, untuk dijadikan node dan relasi graf."""
    pt = Peta(A, C)
    V = V.merge(T[["tarif_id", "halaman", "judul_bagian"]], on="tarif_id", how="left")
    V = V[V.konsep_id_v2.notna() & V.nama_asli.notna()]

    # 1. kunci paket
    cand = V[V.nama_asli.astype(str).str.contains(ADA_PEMISAH)]
    urai = {n: pt.urai(n) for n in cand.nama_asli.unique()}
    cand = cand.assign(isi=cand.nama_asli.map(urai))
    kunci_isi = {}
    for k, g in cand.groupby("kunci"):
        vc = g.isi.dropna().value_counts()
        if len(vc) and vc.iat[0] >= PORSI_KUNCI * len(g):
            isi = vc.index[0]
            kons = g.konsep_id_v2.mode().iat[0]
            if kons not in isi:
                kunci_isi[k] = isi
    # baris paket: namanya sendiri terurai, atau namanya tanpa pemisah dan tanpa "/" ("SGOT SGPT") di kunci paket.
    # Nama dengan "/" yang tidak terurai TIDAK ikut walau kuncinya sama ("Bilirubin Direk/Indirek").
    nm = V.nama_asli.astype(str)
    sendiri = nm.map(urai)
    polos = ~nm.str.contains(ADA_PEMISAH) & ~nm.str.contains("/")
    isi_baris = sendiri.where(sendiri.notna(), V.kunci.map(kunci_isi).where(polos))
    Pr = V.assign(u=isi_baris)[isi_baris.notna()].copy()
    kons_tes = Pr.apply(lambda r: r.konsep_id_v2 in r.u, axis=1)
    Pr = Pr[~kons_tes]
    Pr["kunci_isi"] = Pr.u.map(lambda t: tuple(sorted(t)))
    kunci_set = {k: tuple(sorted(v)) for k, v in kunci_isi.items()}
    urut = (Pr.groupby(["kunci_isi", "u"]).size().reset_index(name="n")
            .sort_values("n", ascending=False).drop_duplicates("kunci_isi"))
    susunan = sorted(urut.kunci_isi, key=lambda s: (-Pr[Pr.kunci_isi == s].rs_id.nunique(), s))
    pid = {s: f"P{i + 1:04d}" for i, s in enumerate(susunan)}
    tampil = dict(zip(urut.kunci_isi, urut.u))
    Pr["paket_id"] = Pr.kunci_isi.map(pid)

    # 3. harga tes tunggal: baris dasar (total, tanpa penanda varian), di luar kunci paket
    dasar = (V.komponen == "total") & V.varian.isna() & V.penanda_varian.isna()
    B = V[dasar & V.konsep_id_v2.isin(pt.sah) & ~V.tarif_id.isin(set(Pr.tarif_id))]
    nk = B[B.kelas == "Non-kelas"]
    med = nk.groupby(["konsep_id_v2", "rs_id"]).harga.median().groupby("konsep_id_v2").median()
    med = med.combine_first(B.groupby(["konsep_id_v2", "rs_id"]).harga.median().groupby("konsep_id_v2").median())
    rasio = B.assign(r=B.harga / B.konsep_id_v2.map(med)).groupby(["dokumen_id", "rs_id"]).r.agg(["median", "size"])
    indeks = rasio["median"].where(rasio["size"] >= 3, 1.0).to_dict()

    # 4. harga paket di PDF + dugaan harga per item
    Pp = Pr[(Pr.komponen == "total") & Pr.varian.isna() & Pr.penanda_varian.isna()].copy()
    own = B.groupby(["dokumen_id", "rs_id", "kelas", "konsep_id_v2"]).harga.agg(lambda s: s.iat[0] if s.nunique() == 1 else np.nan)
    pos = []
    for r in Pp.itertuples():
        isi = r.kunci_isi
        o = [own.get((r.dokumen_id, r.rs_id, r.kelas, c), np.nan) for c in isi]
        if all(not math.isnan(x) for x in o):
            satu, jml = float(np.mean(o)), float(np.sum(o))
        else:
            f = indeks.get((r.dokumen_id, r.rs_id), 1.0)
            m = [med.get(c, np.nan) for c in isi]
            if any(math.isnan(x) for x in m):
                pos.append(np.nan)
                continue
            satu, jml = f * float(np.exp(np.mean(np.log(m)))), f * float(np.sum(m))
        pos.append(math.log(r.harga / satu) / math.log(jml / satu) if r.harga > 0 and jml > satu > 0 else np.nan)
    Pp["posisi"] = pos
    Pp["per_item"] = Pp.posisi < AMBANG_PER_ITEM

    # 5. jumlah item terpisah per dokumen/RS/kelas
    tes_di = B.groupby(["dokumen_id", "rs_id"]).konsep_id_v2.agg(set)
    ada_pdf = set(zip(Pp.paket_id, Pp.dokumen_id, Pp.rs_id))
    Bi = B.set_index(["dokumen_id", "rs_id"]).sort_index()
    rows, ambigu = [], {}
    for s in susunan:
        need = set(s)
        for (dok, rs), have in tes_di.items():
            if not need <= have:
                continue
            x = Bi.loc[(dok, rs)]
            x = x[x.konsep_id_v2.isin(need)]
            for kel, g in x.groupby("kelas"):
                if set(g.konsep_id_v2) != need:
                    continue
                konteks = [(None, g)]
                if g.groupby("konsep_id_v2").harga.nunique().max() > 1:
                    konteks = [(j, h) for j, h in g.groupby(g.judul_bagian.fillna("(tanpa judul)"))
                               if set(h.konsep_id_v2) == need and h.groupby("konsep_id_v2").harga.nunique().max() == 1]
                    if not konteks:
                        ambigu[pid[s]] = ambigu.get(pid[s], 0) + 1
                        continue
                for j, h in konteks:
                    h = h.drop_duplicates("konsep_id_v2").set_index("konsep_id_v2").loc[list(tampil[s])]
                    rinci = [dict(konsep=c, nama=pt.nama.get(c), harga=int(h.at[c, "harga"]),
                                  halaman=None if pd.isna(h.at[c, "halaman"]) else int(h.at[c, "halaman"]),
                                  tarif_id=h.at[c, "tarif_id"]) for c in tampil[s]]
                    rows.append(dict(paket_id=pid[s], dokumen_id=dok, rs_id=rs, kelas=kel, judul=j,
                                     harga=int(sum(d["harga"] for d in rinci)), rincian=rinci,
                                     catatan=" + ".join(f"{d['nama']} {rp(d['harga'])}" + (f" (hlm. {d['halaman']})" if d["halaman"] else "")
                                                        for d in rinci),
                                     juga_ada_pdf=(pid[s], dok, rs) in ada_pdf))
    J = pd.DataFrame(rows)

    P = pd.DataFrame([dict(paket_id=pid[s], isi=list(tampil[s]), nama=" + ".join(pt.nama.get(c, c) for c in tampil[s]),
                           n_nama=int(Pr[Pr.kunci_isi == s].nama_asli.nunique()),
                           n_baris_pdf=int((Pp.paket_id == pid[s]).sum()),
                           n_rs_pdf=int(Pp[Pp.paket_id == pid[s]].rs_id.nunique()),
                           n_rs_jumlah=int(J[J.paket_id == pid[s]].rs_id.nunique()) if len(J) else 0,
                           n_ambigu=int(ambigu.get(pid[s], 0))) for s in susunan])
    K = (Pr.groupby(["konsep_id_v2", "paket_id"]).size().reset_index(name="n_baris")
         .merge(V.groupby("konsep_id_v2").size().rename("n_konsep").reset_index(), on="konsep_id_v2"))
    K["porsi"] = (K.n_baris / K.n_konsep).round(3)
    ringkas = dict(nama_berpemisah=len(urai), nama_terurai=int(sum(v is not None for v in urai.values())),
                   kunci_paket=len(kunci_isi), baris_paket=len(Pr), paket=len(P), baris_pdf=len(Pp), per_item=int(Pp.per_item.sum()),
                   jumlah=len(J), ambigu=int(sum(ambigu.values())))
    return P, Pp, J, K, ringkas
