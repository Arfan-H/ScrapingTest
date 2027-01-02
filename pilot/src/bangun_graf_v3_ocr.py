"""Lapisan tambahan untuk knowledge graph v3: baris SIAP PAKAI dari dataset tambahan OCR (41 buku tarif scan) dan nama pemeriksaan
pendek dari PDF teks (T3, T4, CA 125, ...; ambil_nama_pendek.py) dimasukkan ke graf. Asal tiap relasi ada di props sumber:
"ocr_penuh" atau "nama_pendek".

Graf v3 tidak diubah. Lapisan ini hanya berisi node dan relasi TAMBAHAN; muat_graf_v3_ocr() menggabungkan graf v3 dan
lapisan ini menjadi satu graf NetworkX.

Masukan (hanya dibaca): pilot/out/graf_v3/{nodes,edges}.csv.gz, pilot/out/dataset_tambahan_ocr/
{tarif_tambahan.csv.gz, dokumen_tambahan.csv, rumah_sakit_tambahan.csv}, eksperimen/nama_baku/out_v2/anggota_v2.csv.gz.
Keluaran: pilot/out/graf_v3_ocr/{nodes.csv.gz, edges.csv.gz, tarif_ocr_ke_graf.csv.gz, RINGKASAN_graf_v3_ocr.md}.

Datasetnya dibuat bangun_ocr_scan.py (baca ulang per sel tabel). Hanya baris kelompok = siap_pakai yang masuk graf; baris
perlu_dicek (digit harga pudar, atau peraturannya sudah ada di dataset utama) tidak.

Aturan yang sama dengan dataset utama, memakai fungsi yang sama:
- bagian kanonik, satuan, jenis rawat, dan layanan_kunci: pilot/src/perkaya_dataset.py (layanan_kunci = nama pendek <= 2 kata
  digabung konteks bagian). Bedanya, bagian dicari di rantai judul baris itu sendiri (kategori_asli, lalu judul_induk dari yang
  terdalam), tidak diteruskan dari baris sebelumnya, dan satuan diambil dulu dari kolom satuan;
- kunci konsep nama baku: eksperimen/nama_baku/bangun_nama_baku.py (normalisasi berkonteks SC/DC, lepas penanda varian,
  awalan modalitas, nama generik digabung konteks), lalu konsep dari anggota_v2 (kunci -> konsep_id_v2). Kunci yang
  belum ada di nama baku menjadi konsep baru KOCR; nama sangat pendek ("T4", "CA 19-9") diberi kunci berkonteks bagian.
- batas ukuran (batas_ukuran.py): ≤ ≥ di nama dijadikan < > sebelum dinormalkan, dan "< 5 cm" tidak pernah satu konsep atau satu node
  Layanan dengan "> 5 cm" atau "5 cm".

Node tambahan: Dokumen (peraturan OCR), RS baru, KabKota/Provinsi yang belum ada, Layanan baru. Semua diberi
props sumber = "ocr_penuh".
Relasi tambahan (props sumber = "ocr_penuh"):
- BERLAKU_UNTUK Dokumen -> RS; DI_WILAYAH RS -> KabKota; BAGIAN_DARI KabKota -> Provinsi (bila baru)
- MENETAPKAN_TARIF Dokumen -> Layanan (satu per baris; props seperti graf v2 ditambah verifikasi_ocr, bukti_harga, rincian
  (komponen tarif), isi_kelompok, kode_pdf)
- KATEGORI / DI_BAGIAN untuk Layanan baru
- ANGGOTA_KONSEP Layanan -> Konsep (pasangan yang belum ada di graf v3)
- MENARIFKAN RS -> Konsep dari baris OCR (komponen total, tanpa penanda varian); terpisah dari MENARIFKAN graf v3
  (dokumen berbeda), dibedakan dengan sumber = "ocr_penuh"
- HARGA_PAKET / ADALAH_PAKET / TERDIRI_DARI dengan aturan paket.py (asal harganya di props sumber_harga).
Pemakaian: python -I pilot/src/bangun_graf_v3_ocr.py
"""
import csv
import json
import multiprocessing as mp
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "nama_baku"))
import perkaya_dataset as PK  # noqa: E402
import bangun_nama_baku as NB  # noqa: E402
import gabung_ejaan as GE  # noqa: E402
from batas_ukuran import kode_batas, tanda_baku  # noqa: E402
from normalize import norm_name  # noqa: E402
from normalisasi import norm_name_v2, std_category  # noqa: E402

G3 = os.path.join(ROOT, "pilot", "out", "graf_v3")
TAM = os.path.join(ROOT, "pilot", "out", "dataset_tambahan_ocr")
NBO = os.path.join(ROOT, "eksperimen", "nama_baku", "out_v2")
OUT = os.path.join(ROOT, "pilot", "out", "graf_v3_ocr")
SUMBER = "ocr_penuh"
PENDEK = "nama_pendek"
BAGIAN_TETAP = {"Laboratorium": "laboratorium", "Rehab Medik": "rehabilitasi medik", "Kebidanan": "kebidanan"}
TANPA_KONTEKS = {"vt", "gv", "p300", "16pf"}        # artinya sama di tabel mana pun
PEMISAH_JUDUL = " > "


KATEGORI_BAGIAN = {"laboratorium": "Laboratorium", "patologi anatomi": "Laboratorium", "radiologi": "Radiologi", "usg": "Radiologi", "ct scan": "Radiologi",
                   "mri": "Radiologi", "gigi": "Gigi", "rehabilitasi medik": "Rehab Medik", "kebidanan": "Kebidanan", "mata": "Mata/THT/Kulit",
                   "tht": "Mata/THT/Kulit", "kulit kelamin": "Mata/THT/Kulit"}


def teks(v):
    """Teks sel, atau None bila kosong."""
    return v if isinstance(v, str) and v else None


def js(d):
    return json.dumps({k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in d.items()}, ensure_ascii=False,
                      default=lambda o: o.item() if hasattr(o, "item") else str(o))


def peta(f, seri):
    """seri.map(f) dengan satu hitungan per nilai unik."""
    return seri.map({u: f(u) for u in seri.unique()})


RUANG = re.compile(r"^(?:(?:super |v)?vip|utama|i{1,3}|paviliun|teladan|isolasi|icu|iccu|nicu|picu|hcu|ohdu|peristi|perinatologi)\b", re.I)


def bagian_baris(kategori, induk):
    """Bagian kanonik dari judul baris itu sendiri: kategori_asli, lalu judul_induk dari yang terdalam ke yang terluar.
    Judul yang menyebut tiga bagian atau lebih ("RUANG BEDAH, INTERNA, ICU, SARAF, MATA DAN THT") tidak menunjuk satu bagian."""
    for j in [kategori] + str(induk).split(PEMISAH_JUDUL)[::-1]:
        b = PK.bagian_dari(j)
        if b and sum(bool(rx.search(PK.norm(j))) for _, rx in PK.BAGIAN_RX) < 3:
            return b
    return ""


def satuan_baris(satuan, nama, judul):
    """Kolom satuan dulu ("Per Tindakan", "/kali", "Kali"), lalu nama, lalu judul; istilah di luar daftar baku dibiarkan."""
    s = re.sub(r"\b(?:1|satu|sekali)\s+", "", str(satuan).strip().lower())
    if s and not re.search(r"\d+\s*(?:jam|hari|menit)", s):
        return PK.satuan_dari(("satuan", s), ("satuan", "/" + s))[0] or "per " + re.sub(r"^(?:per\b|/)\s*/?\s*", "", s)
    if s:
        return s
    return PK.satuan_dari(("nama", nama), ("judul", judul))[0]


def perkaya(T):
    """Kolom dataset v2 untuk baris OCR (aturan perkaya_dataset; judulnya judul baris itu sendiri)."""
    T = T.copy()
    for c in ("nama_norm", "nama_asli", "kategori_asli", "judul_induk", "satuan"):
        T[c] = T[c].fillna("").astype(str)
    hilang = T.nama_asli.map(lambda n: tanda_baku(n) != n and bool(kode_batas(n)))          # ≤ ≥ dibuang norm_name
    T.loc[hilang, "nama_norm"] = [norm_name(tanda_baku(n)) for n in T.nama_asli[hilang]]
    T["judul_bersih"] = T["judul_bagian"] = T.kategori_asli.str.strip()
    lab = {k: bagian_baris(*k) for k in set(zip(T.kategori_asli, T.judul_induk))}
    lab_judul = pd.Series([lab[k] for k in zip(T.kategori_asli, T.judul_induk)], index=T.index)
    T["bagian_kanonik"] = np.where(lab_judul != "", lab_judul, peta(PK.bagian_dari, T.nama_norm))
    nn = T.nama_norm
    jr_nama = pd.Series("", index=T.index)
    for lab_, rx in PK.RAWAT_NAMA[::-1]:
        jr_nama = jr_nama.mask(nn.str.contains(rx), lab_)
    jr_judul = T.bagian_kanonik.map(PK.RAWAT).fillna("")
    jr_kelas = np.where(T.kelas.map(lambda k: all(RUANG.search(x) for x in str(k).split("-"))), "rawat_inap", "")
    T["jenis_rawat"] = np.where(jr_nama != "", jr_nama, np.where(jr_judul != "", jr_judul, jr_kelas))
    T["satuan"] = [satuan_baris(*x) for x in zip(T.satuan, T.nama_asli, T.judul_bersih)]
    nkata = nn.str.count(r"[a-z]{2,}")
    konteks = np.where(T.bagian_kanonik != "", T.bagian_kanonik, T.kategori_std.astype(str).str.lower())
    T["layanan_kunci"] = np.where(nkata <= 2, nn + " | " + konteks, nn)
    return T


def kunci_konsep(T):
    """Kunci konsep nama baku (aturan bangun_nama_baku.py langkah 1-2)."""
    T = T.copy()
    m = T.nama_norm.str.contains(r"\bsectio caesarea\b|\bdower kateter\b|(?:^|\s)(?:sc|dc)(?:\s|$)") | \
        T.nama_asli.fillna("").astype(str).str.lower().str.contains(r"(?:^|[^a-z])(?:sc|dc)(?:$|[^a-z])")
    T["nama_norm_v2"] = T.nama_norm
    if m.any():
        T.loc[m, "nama_norm_v2"] = [norm_name_v2(tanda_baku(n), j)[0] for n, j in zip(T.loc[m, "nama_asli"].fillna(""),
                                                                           T.loc[m, "judul_bersih"].fillna(""))]
    ch = T.nama_norm_v2 != T.nama_norm
    T["kategori_std_v2"] = T.kategori_std
    T.loc[ch, "kategori_std_v2"] = [std_category(k if isinstance(k, str) else "", n)
                                    for k, n in zip(T.loc[ch, "kategori_asli"], T.loc[ch, "nama_norm_v2"])]
    lv = peta(NB.lepas_varian, T.nama_norm_v2)
    T["nama_konsep"], T["penanda_varian"] = [x[0] for x in lv], [x[1] for x in lv]
    bag = T.bagian_kanonik.fillna("")
    nomod = ~T.nama_konsep.str.contains(NB.RX_MODAL)
    for b, pref in NB.MODALITAS.items():
        mm = (bag == b) & nomod
        T.loc[mm, "nama_konsep"] = pref + " " + T.loc[mm, "nama_konsep"]
    gen = peta(NB.generik, T.nama_konsep)
    ctx = np.where(bag != "", bag, T.kategori_std_v2.astype(str).str.lower())
    ok = T.nama_konsep.str.replace(r"[^a-z]", "", regex=True).str.len() >= 3
    T["kunci"] = np.where(gen, T.nama_konsep + " | " + ctx, T.nama_konsep)
    # nama < 3 huruf ("T4", "CA 19-9", "CD 4"): tidak ada di dataset utama karena parser PDF teks membuangnya; di buku scan dibaca
    # utuh, jadi diberi kunci rapat berkonteks ("t4 | laboratorium")
    rapat = T.nama_asli.fillna("").astype(str).str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    ctx = pd.Series(ctx, index=T.index).mask(rapat.isin(TANPA_KONTEKS), "umum")
    T.loc[~ok, "kunci"] = np.where(rapat.str.contains("[a-z]"), rapat + " | " + ctx, "")[~ok]
    return T


def pengecualian(T):
    """Keputusan tangan (pilot/config/pasangan_konsep_ocr.csv): nama yang artinya lain dari konsep bernama sama. konsep_id terisi:
    dipasang langsung. Kosong: kuncinya diberi konteks bagian ("psa | operasi") sehingga tidak jatuh ke konsep itu.
    -> (T, {kunci: konsep_id})."""
    pasti = {}
    for r in csv.DictReader(open(os.path.join(ROOT, "pilot", "config", "pasangan_konsep_ocr.csv"), encoding="utf-8"), delimiter=";"):
        m = ((T.kunci == r["kunci"]) & ((T.dokumen_id == r["dokumen_id"]) | (not r["dokumen_id"]))
             & ((T.bagian_kanonik == r["bagian"]) | (not r["bagian"])))
        assert m.any(), r
        if r["konsep_id"]:
            pasti[r["kunci"]] = r["konsep_id"]
        else:
            ctx = np.where(T.bagian_kanonik != "", T.bagian_kanonik, T.kategori_std.astype(str).str.lower())
            T.loc[m, "kunci"] = r["kunci"] + " | " + pd.Series(ctx, index=T.index)[m]
    return T, pasti


def bersih_pencocokan(k):
    """Kunci OCR untuk PENCOCOKAN saja (nama tersimpan tidak diubah): buang "rp", "page/hal", dan satu huruf penanda daftar
    (a-i) di awal nama >= 3 kata. "a ptt", "k urine", dan "t tube" bukan penanda daftar. Konteks generik (" | bagian") tetap."""
    nama, _, ctx = str(k).partition(" | ")
    toks = [t for t in nama.split() if t.strip(".,:;()[]-/") not in ("", "rp", "page", "hal") or t in "<>"]
    if len(toks) >= 3 and re.fullmatch(r"[a-i]", toks[0]) and len(toks[1]) >= 4:
        toks = toks[1:]
    b = " ".join(toks)
    if len(re.sub(r"[^a-z]", "", b)) < 3:
        return k
    return b + (" | " + ctx if ctx else "")


ROMAWI = re.compile(r"i{2,3}|iv|vi{1,3}|ix")          # satu huruf ("i", "v") sudah dibandingkan sebagai kata


def pembeda(k, kode=False):
    """Yang membedakan dua layanan tetapi luput dari perbandingan ejaan: angka ("1 posisi" dan "2 posisi"), angka Romawi
    ("derajat ii" dan "derajat iii"), batas ukuran ("< 5 cm" dan "> 5 cm"), dan banyaknya kata ingkar. kode=True: penomoran
    dan kode sisa parser di nama dataset utama dibuang dulu ("g-1-10-ii kraniotomi sedang")."""
    toks = str(k).split(" | ")[0].lower().split()
    if kode:
        toks = [toks[i] for i in GE.buang_kode(toks)]
    s = " ".join(toks)
    ingkar = len(re.findall(r"tidak|tanpa|bukan", s.replace(" ", ""))) + len(re.findall(r"\bnon\b", s))     # "tan pa" = "tanpa"
    return (tuple(sorted(re.findall(r"\d+", s))), tuple(sorted(t for t in re.findall(r"[a-z]+", s) if ROMAWI.fullmatch(t))),
            kode_batas(s), ingkar)


def sepadan(k_ocr, k_utama):
    """Pasangan ejaan (gabung_ejaan.sama) yang pembedanya juga sama. Nama utama boleh punya penomoran sisa parser."""
    return GE.sama(k_ocr, k_utama) and pembeda(k_ocr) in (pembeda(k_utama), pembeda(k_utama, kode=True))


def _kunci_blok(k):
    """Kunci blok untuk mencari pasangan ejaan (aturan gabung_ejaan): bunyi kata inti urut, tanpa spasi, dan kerangka
    tanpa vokal (kata >= 6 huruf). Kandidat selalu diverifikasi gabung_ejaan.sama()."""
    ia = GE.inti(k)
    fa = GE.fon(ia)
    return {"b:" + " ".join(sorted(fa)), "r:" + "".join(fa), "s:" + " ".join(sorted(GE.skelet(w) for w in fa))}


def _blok_bersih(k):
    return _kunci_blok(bersih_pencocokan(k))


def petakan_konsep(S, A, KON, PASTI):
    """Konsep untuk kunci OCR: 1) sama persis dengan kunci nama baku; 2) pasangan ejaan (gabung_ejaan.sama, hanya kunci
    non-generik, satu-satunya konsep kandidat, tidak bentrok di halaman yang sama); 3) selain itu konsep baru KOCR (kunci
    OCR yang sama atau sepasang ejaan digabung). -> (konsep_id, cara) per baris S, dan tabel konsep baru."""
    cara = pd.Series("", index=S.index, dtype=object)
    kon = S.kunci.map(KON)
    cara[kon.notna()] = "kunci sama"
    # indeks blok kunci nama baku (non-generik)
    idx = {}
    acuan = [(k, kid) for k, kid in zip(A.kunci, A.konsep_id_v2) if isinstance(k, str) and k and " | " not in k]
    belum = [k for k in S.loc[kon.isna() & (S.kunci != ""), "kunci"].unique() if " | " not in bersih_pencocokan(k)]
    with mp.Pool(4) as pool:
        blok_acuan = pool.map(_kunci_blok, [k for k, _ in acuan], chunksize=2000)
        BLOK = dict(zip(belum, pool.map(_blok_bersih, belum, chunksize=500)))
    for (k, kid), bs in zip(acuan, blok_acuan):
        for b in bs:
            idx.setdefault(b, {}).setdefault(kid, k)
    cocok = {}
    for k in S.loc[kon.isna() & (S.kunci != ""), "kunci"].unique():
        kb = bersih_pencocokan(k)
        if k in PASTI:
            cocok[k] = PASTI[k]
            continue
        if kb in KON:                       # sama persis setelah sisa OCR dibuang
            cocok[k] = KON[kb]
            continue
        if " | " in kb:
            continue
        kand = {}
        for b in BLOK[k]:
            for kid, k2 in idx.get(b, {}).items():
                if kid not in kand and sepadan(kb, k2):
                    kand[kid] = k2
        if len(kand) == 1:
            cocok[k] = next(iter(kand))
    kon2 = S.kunci.map(cocok)
    # bentrok: dua kunci OCR berbeda di halaman yang sama jatuh ke konsep yang sama tanpa harga yang sama
    tmp = S.assign(kid=kon.fillna(kon2))
    tolak = set()
    for (d, h, kid), g in tmp[tmp.kid.notna()].groupby(["dokumen_id", "halaman", "kid"]):
        if g.kunci.nunique() > 1:
            per = g.groupby("kunci").harga.agg(set)
            if not set.intersection(*per.tolist()):
                tolak |= {k for k in per.index if k in cocok}
    kon2[S.kunci.isin(tolak)] = np.nan
    cara[kon.isna() & kon2.notna()] = "pasangan ejaan"
    kon = kon.fillna(kon2)
    # konsep baru untuk sisanya: kunci sama, lalu sepasang ejaan (union-find atas kunci non-generik)
    sisa = sorted(S.loc[kon.isna() & (S.kunci != ""), "kunci"].unique())
    induk = {k: k for k in sisa}

    def akar(k):
        while induk[k] != k:
            induk[k] = induk[induk[k]]
            k = induk[k]
        return k
    blok = {}
    for k in sisa:
        kb = bersih_pencocokan(k)
        if " | " in kb:
            blok.setdefault("g:" + kb, []).append(k)
            continue
        for b in BLOK[k]:
            blok.setdefault(b, []).append(k)
    for ks in blok.values():
        for a, b in zip(ks, ks[1:]):
            ka, kb = bersih_pencocokan(a), bersih_pencocokan(b)
            if akar(a) != akar(b) and pembeda(ka) == pembeda(kb) and (ka == kb or GE.sama(ka, kb)):
                induk[akar(b)] = akar(a)
    grup = sorted({akar(k) for k in sisa})
    nomor = {g: f"KOCR{i + 1:05d}" for i, g in enumerate(grup)}
    baru = S.kunci.map(lambda k: nomor.get(akar(k)) if k in induk else None)
    cara[kon.isna() & baru.notna()] = "konsep baru OCR"
    kon = kon.fillna(baru)
    return kon, cara


def paket_scan(S, C):
    """Harga paket lab ("SGOT, SGPT") untuk RS scan, dengan aturan paket.py yang sama dengan graf v3.

    Paket yang sudah ada di graf v3 hanya ditambahi harga dari dokumen scan. Susunan baru yang pertama kali muncul di buku scan
    menjadi node Paket baru (PS01, ...), lengkap dengan harga RS PDF teks yang menarifkan tes-tesnya terpisah, supaya bisa
    dibandingkan. -> (node, relasi) siap tulis."""
    import lapisan_turunan
    import paket as PM
    kol = ["tarif_id", "dokumen_id", "rs_id", "konsep_id_v2", "kunci", "nama_asli", "kelas", "komponen", "varian", "penanda_varian", "harga"]
    V = pd.read_csv(os.path.join(NBO, "varian_v2.csv.gz"), low_memory=False, usecols=kol)
    V = lapisan_turunan.terapkan(V)[kol]
    T = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "halaman", "judul_bagian"])
    O = S[S.konsep_id_v2.notna()].copy()
    O["penanda_varian"] = O.penanda_varian.replace("", np.nan)
    A = pd.read_csv(os.path.join(NBO, "anggota_v2.csv.gz"), usecols=["kunci", "konsep_id_v2"])
    PK_, PP, PJ, PKon, _ = PM.bangun(pd.concat([V, O[kol]], ignore_index=True), A, C,
                                     pd.concat([T, O[["tarif_id", "halaman", "judul_bagian"]]], ignore_index=True))
    N3 = pd.read_csv(os.path.join(G3, "nodes.csv.gz"), keep_default_na=False)
    lama = {frozenset(json.loads(x)["isi"]): i for i, x in zip(N3.id[N3.label == "Paket"], N3.props[N3.label == "Paket"])}
    scan = set(O.dokumen_id)
    pakai = set(PP.paket_id[PP.dokumen_id.isin(scan)]) | set(PJ.paket_id[PJ.dokumen_id.isin(scan)])
    pid, node, rel = {}, [], []
    for r in PK_.itertuples():
        i = lama.get(frozenset(r.isi))
        if i is None and r.paket_id in pakai and (PP.dokumen_id[PP.paket_id == r.paket_id].isin(scan)).any():
            i = f"paket:PS{len(node) + 1:02d}"
            node.append((i, "Paket", r.nama, dict(isi=r.isi, n_rs_paket_pdf=int(r.n_rs_pdf), n_rs_jumlah_item=int(r.n_rs_jumlah),
                                                  aturan=PM.ATURAN, status="otomatis, belum divalidasi")))
            rel += [(i, f"konsep:{c}", "TERDIRI_DARI", dict(urutan=j)) for j, c in enumerate(r.isi, start=1)]
        pid[r.paket_id] = i
    baru = {n[0] for n in node}
    E3 = pd.read_csv(os.path.join(G3, "edges.csv.gz"), keep_default_na=False, usecols=["sumber", "target", "relasi"])
    ada = set(zip(E3.sumber[E3.relasi == "ADALAH_PAKET"], E3.target[E3.relasi == "ADALAH_PAKET"]))
    for r in PKon.itertuples():
        p = pid[r.paket_id]
        if p and (f"konsep:{r.konsep_id_v2}", p) not in ada and (p in baru or (O.konsep_id_v2 == r.konsep_id_v2).any()):
            rel.append((f"konsep:{r.konsep_id_v2}", p, "ADALAH_PAKET", dict(n_baris=int(r.n_baris), porsi_baris_konsep=float(r.porsi))))
    masuk = lambda r: pid[r.paket_id] and (r.dokumen_id in scan or pid[r.paket_id] in baru)  # noqa: E731
    pdf = (PP.groupby(["paket_id", "rs_id", "dokumen_id", "kelas", "harga"], dropna=False)
           .agg(tarif_id=("tarif_id", list), halaman=("halaman", lambda s: sorted({int(x) for x in s.dropna()})),
                nama_asli=("nama_asli", "first"), per_item=("per_item", "any")).reset_index())
    n_tes = dict(zip(PK_.paket_id, PK_.isi.map(len)))
    for r in pdf.itertuples():
        if masuk(r):
            rel.append((f"rs:{r.rs_id}", pid[r.paket_id], "HARGA_PAKET", dict(
                sumber_harga="paket di PDF", dokumen_id=r.dokumen_id, kelas=r.kelas, harga=int(r.harga), nama_asli=r.nama_asli,
                halaman=r.halaman, tarif_id=r.tarif_id, dugaan_per_item=bool(r.per_item),
                harga_bila_per_item=int(r.harga) * n_tes[r.paket_id] if r.per_item else None)))
    for r in PJ.itertuples():
        if masuk(r):
            rel.append((f"rs:{r.rs_id}", pid[r.paket_id], "HARGA_PAKET", dict(
                sumber_harga="jumlah item terpisah", dokumen_id=r.dokumen_id, kelas=r.kelas, judul_tabel=teks(r.judul), harga=int(r.harga),
                rincian=r.rincian, catatan="dijumlahkan dari item terpisah: " + r.catatan, rs_juga_punya_harga_paket=bool(r.juga_ada_pdf))))
    return node, rel


def main():
    os.makedirs(OUT, exist_ok=True)
    N3 = pd.read_csv(os.path.join(G3, "nodes.csv.gz"), keep_default_na=False, usecols=["id", "label"])
    E3 = pd.read_csv(os.path.join(G3, "edges.csv.gz"), keep_default_na=False, usecols=["sumber", "target", "relasi"])
    ada_node = set(N3.id)
    ada_anggota = set(zip(E3[E3.relasi == "ANGGOTA_KONSEP"].sumber, E3[E3.relasi == "ANGGOTA_KONSEP"].target))
    T = pd.read_csv(os.path.join(TAM, "tarif_tambahan.csv.gz"), low_memory=False)
    D = pd.read_csv(os.path.join(TAM, "dokumen_tambahan.csv"))
    R = pd.read_csv(os.path.join(TAM, "rumah_sakit_tambahan.csv"))
    A = pd.read_csv(os.path.join(NBO, "anggota_v2.csv.gz"), usecols=["kunci", "konsep_id_v2"]).drop_duplicates("kunci")
    KON = dict(zip(A.kunci, A.konsep_id_v2))
    KB = pd.read_csv(os.path.join(NBO, "konsep_v2.csv.gz"), usecols=["konsep_id_v2", "nama_tampil", "nama_baku", "kategori", "n_rs"])

    P = pd.read_csv(os.path.join(ROOT, "pilot", "out", "nama_pendek", "tarif_nama_pendek.csv.gz"), low_memory=False)
    T = pd.concat([T.assign(lapis=SUMBER), P[[c for c in P.columns if c in T.columns]].assign(lapis=PENDEK)], ignore_index=True)
    T = perkaya(T)
    tetap = T.kategori_std.map(BAGIAN_TETAP)
    T["bagian_kanonik"] = T.bagian_kanonik.mask((T.lapis == PENDEK) & tetap.notna(), tetap)      # tabelnya sudah dipastikan saat disaring
    pendek = (T.lapis == PENDEK) & (T.nama_norm.str.count(r"[a-z]{2,}") <= 2)
    T.loc[pendek, "layanan_kunci"] = T.nama_norm[pendek] + " | " + T.bagian_kanonik.where(T.bagian_kanonik != "", T.kategori_std.astype(str).str.lower())[pendek]
    T, pasti = pengecualian(kunci_konsep(T))
    S = T[T.kelompok == "siap_pakai"].copy()
    S["konsep_id_v2"], S["cara_konsep"] = petakan_konsep(S, A, KON, pasti)
    T = T.merge(S[["tarif_id", "konsep_id_v2", "cara_konsep"]], on="tarif_id", how="left")
    latar = mp.Pool(1)                       # paket dihitung bersamaan dengan node dan relasi lain
    paket_latar = latar.apply_async(paket_scan, (S[S.lapis == SUMBER], KB))

    nodes, edges = [], []

    def node(i, lab, nama, sumber_lapis=SUMBER, **p):
        if i not in ada_node:
            ada_node.add(i)
            nodes.append((i, lab, nama, js({**p, "sumber": sumber_lapis})))

    def edge(a, b, rel, sumber_lapis=SUMBER, **p):
        edges.append((a, b, rel, js({**p, "sumber": sumber_lapis})))

    # dokumen, RS, wilayah
    D = D[D.dokumen_id.isin(S.dokumen_id)].drop_duplicates("dokumen_id")
    R = R.set_index("rs_id")
    for d in D.itertuples():
        node(f"dok:{d.dokumen_id}", "Dokumen", d.nama if isinstance(d.nama, str) else d.dokumen_id, jenis=d.jenis,
             nomor=str(d.nomor), tahun=str(d.tahun), judul=d.judul, status_bpk=d.status_bpk, pdf_url=d.pdf_url,
             detail_url=d.detail_url, jenis_scan=d.jenis_scan, file=d.file)
        rs = d.rs_id
        if rs in R.index:
            rr = R.loc[rs]
            node(f"rs:{rs}", "RS", rr.nama_rs, nama_generik=bool(rr.nama_generik), n_dokumen=int(rr.n_dokumen))
            edge(f"dok:{d.dokumen_id}", f"rs:{rs}", "BERLAKU_UNTUK", cakupan="RS disebut di judul")
            prov, kk = rr.provinsi, rr.kab_kota
            if isinstance(prov, str) and prov:
                if f"prov:{prov}" not in ada_node:
                    node(f"prov:{prov}", "Provinsi", prov)
                if isinstance(kk, str) and kk:
                    kid = f"kab:{prov}|{kk}"
                    if kid not in ada_node:
                        node(kid, "KabKota", kk)
                        edge(kid, f"prov:{prov}", "BAGIAN_DARI")
                    if not bool(rr.rs_sudah_ada):
                        edge(f"rs:{rs}", kid, "DI_WILAYAH")

    # layanan baru + kategori/bagian
    per = S.drop_duplicates("layanan_kunci").set_index("layanan_kunci")
    jml = S.groupby("layanan_kunci").agg(n_rs=("rs_id", "nunique"), n_baris=("rs_id", "size"))
    for lk, g in jml.iterrows():
        lid = f"lay:{lk}"
        if lid not in ada_node:
            r0 = per.loc[lk]
            node(lid, "Layanan", str(r0.nama_asli), sumber_lapis=r0.lapis, nama_norm=r0.nama_norm, n_rs=int(g.n_rs), n_baris=int(g.n_baris))
            if isinstance(r0.kategori_std, str) and r0.kategori_std:
                edge(lid, f"kat:{r0.kategori_std}", "KATEGORI")
            if r0.bagian_kanonik:
                bid = f"bag:{r0.bagian_kanonik}"
                if bid not in ada_node:
                    node(bid, "Bagian", r0.bagian_kanonik)
                edge(lid, bid, "DI_BAGIAN")

    # konsep baru khusus OCR (kunci yang belum ada di nama baku)
    for kid, g in S[S.cara_konsep == "konsep baru OCR"].groupby("konsep_id_v2"):
        tampil = g.nama_asli.astype(str).mode().iat[0]
        kat = g.kategori_std.mode().iat[0] if g.kategori_std.notna().any() else None
        if kat in (None, "Tindakan Lain"):                  # nama saja tidak cukup ("FT4"): pakai bagian tabelnya
            kat = KATEGORI_BAGIAN.get(g.bagian_kanonik.mode().iat[0], kat)
        node(f"konsep:{kid}", "Konsep", tampil, nama_baku=g.kunci.mode().iat[0].split(" | ")[0], kategori=kat,
             n_rs=int(g.rs_id.nunique()), n_kunci=int(g.kunci.nunique()), n_baris=len(g),
             sumber_lapis=SUMBER if (g.lapis == SUMBER).any() else PENDEK, versi="konsep baru dari buku scan atau nama pendek (otomatis, belum divalidasi)")
        if isinstance(kat, str) and kat:
            edge(f"konsep:{kid}", f"kat:{kat}", "KATEGORI")

    # satu relasi per angka tarif
    for r in S.itertuples():
        edge(f"dok:{r.dokumen_id}", f"lay:{r.layanan_kunci}", "MENETAPKAN_TARIF", sumber_lapis=r.lapis, tarif_id=r.tarif_id, kelas=r.kelas,
             varian=r.varian if isinstance(r.varian, str) and r.varian else None, komponen=r.komponen,
             satuan=r.satuan or None, jenis_rawat=r.jenis_rawat or None, harga=int(r.harga), termasuk_bhp=r.termasuk_bhp,
             halaman=int(r.halaman), qc_masalah=False, verifikasi_ocr=teks(r.verifikasi_ocr), bukti_harga=teks(r.bukti_harga),
             rincian=json.loads(r.rincian_komponen) if teks(r.rincian_komponen) else None, isi_kelompok=teks(r.isi_kelompok),
             kode_pdf=teks(r.kode_pdf), konsep_id=r.konsep_id_v2, cara_konsep=r.cara_konsep or None)

    # anggota konsep (pasangan baru)
    K = S[S.konsep_id_v2.notna()]
    for (lk, kid), pv in K.groupby(["layanan_kunci", "konsep_id_v2"]).penanda_varian.agg(list).items():
        pasangan = (f"lay:{lk}", f"konsep:{kid}")
        if pasangan not in ada_anggota:
            edge(*pasangan, "ANGGOTA_KONSEP", n_baris=len(pv), penanda_varian=";".join(sorted({p for p in pv if p})) or None)

    # RS menarifkan konsep (komponen total, tanpa penanda varian)
    M = K[(K.komponen == "total") & (K.penanda_varian == "")]
    for g in M.groupby(["lapis", "rs_id", "konsep_id_v2"]).agg(n=("harga", "size"), d=("dokumen_id", "nunique"), lo=("harga", "min"),
                                                      md=("harga", "median"), hi=("harga", "max")).reset_index().itertuples():
        edge(f"rs:{g.rs_id}", f"konsep:{g.konsep_id_v2}", "MENARIFKAN", sumber_lapis=g.lapis, n_baris=int(g.n), n_dokumen=int(g.d),
             harga_min=int(g.lo), harga_median=float(g.md), harga_maks=int(g.hi))

    # paket lab: harga gabungan
    pk_node, pk_rel = paket_latar.get()
    latar.close()
    for i, lab, nama, p in pk_node:
        node(i, lab, nama, **p)
    for a, b, rel, p in pk_rel:
        edge(a, b, rel, **p)

    NN = pd.DataFrame(nodes, columns=["id", "label", "nama", "props"])
    EE = pd.DataFrame(edges, columns=["sumber", "target", "relasi", "props"])
    # setiap ujung relasi harus ada di graf v3 atau lapisan ini
    semua = set(N3.id) | set(NN.id)
    hilang = EE[~EE.sumber.isin(semua) | ~EE.target.isin(semua)]
    assert hilang.empty, hilang.head()
    NN.to_csv(os.path.join(OUT, "nodes.csv.gz"), index=False)
    EE.to_csv(os.path.join(OUT, "edges.csv.gz"), index=False)
    cols = ["tarif_id", "dokumen_id", "rs_id", "nama_asli", "nama_norm", "kategori_std", "judul_bagian", "bagian_kanonik",
            "layanan_kunci", "kunci", "penanda_varian", "konsep_id_v2", "cara_konsep", "kelas", "komponen", "harga", "kelompok", "lapis"]
    T[cols].to_csv(os.path.join(OUT, "tarif_ocr_ke_graf.csv.gz"), index=False)

    # ringkasan
    nb = NN.label.value_counts()
    id_v3 = set(N3.id)
    m3 = E3[E3.relasi == "MENARIFKAN"].groupby("target").sumber.nunique()
    mo = EE[EE.relasi == "MENARIFKAN"].groupby("target").sumber.nunique()
    dua = pd.DataFrame({"ocr": mo, "teks": m3}).dropna().sort_values(["ocr", "teks"], ascending=False)
    nm3 = dict(zip(pd.read_csv(os.path.join(G3, "nodes.csv.gz"), keep_default_na=False, usecols=["id", "nama"]).id,
                   pd.read_csv(os.path.join(G3, "nodes.csv.gz"), keep_default_na=False, usecols=["id", "nama"]).nama))
    er = EE.relasi.value_counts()
    dapat = S.konsep_id_v2.notna()  # noqa: F841
    md = f"""# Lapisan OCR untuk graf v3 (pilot/src/bangun_graf_v3_ocr.py)

Baris siap_pakai dataset tambahan OCR dan nama pemeriksaan pendek dari PDF teks (`pilot/out/nama_pendek/`) dimasukkan ke graf sebagai
lapisan TAMBAHAN. Gabungkan dengan `muat_graf_v3_ocr()` di pilot/src/bangun_graf_v3_ocr.py. Props sumber: "{SUMBER}" atau "{PENDEK}".

- Nama pendek: {int((S.lapis == PENDEK).sum()):,} baris, {S[S.lapis == PENDEK].dokumen_id.nunique()} peraturan, {S[S.lapis == PENDEK].rs_id.nunique()} RS, {S[S.lapis == PENDEK].konsep_id_v2.nunique()} konsep.
- Baris masuk graf: {len(S):,} (siap_pakai) dari {len(T):,} baris kedua sumber; {int((T.kelompok == 'perlu_dicek').sum()):,} baris perlu_dicek TIDAK masuk.
- Peraturan: {S.dokumen_id.nunique()}; RS: {S.rs_id.nunique()} ({int(NN.label.eq('RS').sum())} RS baru di graf).
- Node baru: {', '.join(f'{k} {v:,}' for k, v in nb.items())}.
- Relasi baru: {', '.join(f'{k} {v:,}' for k, v in er.items())}.
- Layanan: {S.layanan_kunci.nunique():,} layanan_kunci; {int(S.layanan_kunci.map(lambda k: f'lay:{k}' in id_v3).sum()):,} baris jatuh ke layanan yang
  sudah ada di graf v3 (nama sama dengan PDF teks).
- Konsep: {', '.join(f'{k} {v:,} baris' for k, v in S.cara_konsep.replace('', 'tanpa konsep').value_counts().items())}.
  - "kunci sama": kunci konsep nama baku v1.4 yang sama persis dengan dataset utama (bisa dibandingkan dengan RS di PDF
    teks).
  - "pasangan ejaan": beda ejaan/spasi/vokal menurut aturan gabung_ejaan.sama (dengan penjaga). Angka, angka Romawi,
    batas ukuran (< dan >), serta kata "tidak/tanpa" harus sama ("1 posisi" tidak disatukan dengan "2 posisi"); hanya satu konsep
    kandidat, dan tidak bentrok di halaman yang sama. Pengecualian tangan: `pilot/config/pasangan_konsep_ocr.csv`.
  - "konsep baru OCR": kunci yang belum ada di nama baku; digabung antar-dokumen OCR bila kuncinya sama atau sepasang
    ejaan (KOCR*, otomatis, belum divalidasi).
- Paket lab (aturan `pilot/src/paket.py`): {sum(r[2] == "HARGA_PAKET" for r in pk_rel):,} harga gabungan, {len({r[0] for r in pk_rel if r[2] == "HARGA_PAKET" and r[3]["dokumen_id"] in set(S.dokumen_id)})} RS scan;
  {len(pk_node)} susunan paket baru dari buku scan ({"; ".join(n[2] for n in pk_node)}).
- Konsep yang punya harga dari lapisan ini DAN dari graf v3: {len(dua):,}. Terbanyak: {", ".join(f"{nm3.get(k, k)} ({int(r.ocr)} RS lapisan ini + {int(r.teks)} RS graf v3)" for k, r in dua.head(6).iterrows())}.
- MENARIFKAN dari OCR dipisah dari MENARIFKAN graf v3 (peraturan berbeda); bedakan dengan props sumber.
- Catatan: props ringkasan node lama (n_rs, n_baris pada Konsep/Layanan graf v3) tidak dihitung ulang.
"""
    open(os.path.join(OUT, "RINGKASAN_graf_v3_ocr.md"), "w", encoding="utf-8").write(md)
    print(md)


def muat_graf_v3_ocr(with_props=True):
    """Graf v3 + lapisan OCR sebagai satu NetworkX MultiDiGraph."""
    from bangun_graf_v2 import muat_graf
    G = muat_graf(G3, with_props)
    N = pd.read_csv(os.path.join(OUT, "nodes.csv.gz"), keep_default_na=False)
    E = pd.read_csv(os.path.join(OUT, "edges.csv.gz"), keep_default_na=False)
    for r in N.itertuples(index=False):
        G.add_node(r.id, label=r.label, nama=r.nama, **(json.loads(r.props) if with_props else {}))
    for r in E.itertuples(index=False):
        G.add_edge(r.sumber, r.target, relasi=r.relasi, **(json.loads(r.props) if with_props else {}))
    return G


if __name__ == "__main__":
    main()
