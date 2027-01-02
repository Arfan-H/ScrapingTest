"""Dataset tambahan dari 41 buku tarif scan, dibangun ulang dari bacaan per sel tabel (menggantikan hasil bangun_tambahan_ocr.py).

Parser, dataset v2, dan dataset utama TIDAK diubah. Keluarannya tetap di pilot/out/dataset_tambahan_ocr/.

Masukan (semua ada di repo, tidak perlu OCR ulang):
- pilot/out/bpk/ocr_ppocr_baris/<file>.json.gz    baris tabel per halaman (kumpul_baris.py dari bacaan ocr_ppocr.py)
- pilot/config/transkrip_ocr/*.txt                dokumen/halaman kabur yang dibaca langsung dari gambar
- pilot/config/koreksi_manual_ocr.csv, kepala_manual_ocr.csv, abaikan_judul_ocr.csv   koreksi dari gambar (dipakai susun_ocr.py)
- pilot/config/halaman_ganda_ocr.csv              halaman lampiran yang tercetak dua kali di PDF (salinannya dibuang)
- pilot/config/jumlah_pdf_beda.csv                baris yang komponennya memang tidak berjumlah = total di PDF
- pilot/config/ejaan_ocr.csv, kamus_inacbg*.csv   ejaan dan nama INA-CBG
- pilot/out/bpk_ocr/uji_silang_harga.csv.gz       bukti kedua tiap harga (Tesseract/RapidOCR di letak yang sama, baca ulang per
                                                  sel, atau dilihat di gambar)
Langkah: susun baris (susun_ocr) -> INA-CBG (cbg_ocr) -> ejaan (rapikan_nama) -> transkrip -> buang halaman ganda -> label bukti
-> kelompok siap_pakai / perlu_dicek.
Pemakaian: python -I pilot/src/bangun_ocr_scan.py
"""
import collections
import csv
import glob
import gzip
import json
import multiprocessing as mp
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
import cbg_ocr  # noqa: E402
import susun_ocr as SO  # noqa: E402
import transkrip_ocr as TR  # noqa: E402
from normalize import norm_name, std_category  # noqa: E402
import judul_ocr  # noqa: E402
from rapikan_nama import Ejaan  # noqa: E402

BARIS = os.path.join(ROOT, "pilot", "out", "bpk", "ocr_ppocr_baris")
CFG = os.path.join(ROOT, "pilot", "config")
OUT = os.path.join(ROOT, "pilot", "out", "dataset_tambahan_ocr")
SILANG = os.path.join(ROOT, "pilot", "out", "bpk_ocr", "uji_silang_harga.csv.gz")
BHP = os.path.join(ROOT, "pilot", "out", "bpk_ocr", "bhp_pasal.csv")
KOLOM = ["tarif_id", "dokumen_id", "rs_id", "tahun", "status_bpk", "file", "halaman", "kategori_asli", "judul_induk", "nama_asli", "nama_norm", "kategori_std",
         "kelas", "varian", "komponen", "harga", "satuan", "rincian_komponen", "isi_kelompok", "kode_pdf", "nomor_pdf", "termasuk_bhp", "sumber_bhp",
         "n_kolom_harga", "sumber_harga", "metode_ekstraksi", "flag_qc", "qc_masalah", "verifikasi_harga", "verifikasi_ocr", "bukti_harga", "mutu_nama",
         "kelompok", "alasan_dicek", "harga_ocr_awal", "nama_ocr_awal", "catatan_baca_ulang", "dokumen_sudah_ada", "posisi_y", "baris_mentah"]


def konfig(nama, pemisah=";"):
    return list(csv.DictReader(open(os.path.join(CFG, nama), encoding="utf-8"), delimiter=pemisah))


def transkrip():
    """{awalan file: (lengkap, [baris transkrip])}"""
    return {os.path.basename(p)[:-4]: (TR.lengkap(p), TR.baca(p)) for p in sorted(glob.glob(os.path.join(CFG, "transkrip_ocr", "*.txt")))}


def susun_semua(tr):
    penuh = tuple(a for a, (l, _) in tr.items() if l)
    job = []
    for g in sorted(glob.glob(os.path.join(BARIS, "*.json.gz"))):
        f = os.path.basename(g)[:-8]
        if not f.startswith(penuh):
            d = json.load(gzip.open(g, "rt", encoding="utf-8"))
            job.append((f, [d[h] for h in sorted(d, key=int)]))
    job.sort(key=lambda j: -len(j[1]))
    with mp.Pool(min(4, os.cpu_count() or 1)) as pool:
        R = pool.starmap(SO.susun, job, chunksize=1)
    return pd.DataFrame([r for rs in R for r in rs])


def baris_transkrip(tr, berkas):
    """Transkrip -> baris berkolom sama dengan susun_ocr. Baris tanpa jumlah di PDF: tiap komponennya menjadi baris sendiri."""
    out = []
    for a, (_, R) in tr.items():
        f = next(x for x in berkas if x.startswith(a))
        for r in R:
            nama = f"{r['judul']} - {r['nama']}" if r["judul"] else r["nama"]
            if r["judul"] and re.fullmatch(r"(?i)(?:jumlah|total)(?:\s+(?:total|tarif))?", r["nama"].strip()):
                nama = r["judul"]                                       # baris jumlah paket bernama paketnya
            kom = {k: x["v"] for k, x in r["komponen"].items()}
            mentah = " | ".join([r["nama"]] + [f"{v:,}".replace(",", ".") for v in kom.values()] + ([f"{r['total']['v']:,}".replace(",", ".")] if r["total"] else []))
            nilai = [("total", r["total"], kom)] if r["total"] else [(k, x, {}) for k, x in r["komponen"].items()]
            for k, x, rinc in nilai:
                if not x["v"]:
                    continue
                out.append(dict(file=f, halaman=r["halaman"], y=float(r["baris"]), no="", kode_pdf="", satuan_pdf="", kategori_asli=r["kategori"],
                                judul_induk=" > ".join(t for t in (r["kategori"], r["judul"]) if t), kelas=r["kelas"] or "Non-kelas", varian="", komponen=k, harga=x["v"],
                                nama_asli=nama, nama_sel=r["nama"], asal_nama="transkrip", nama_st="manual", flags="", n_kolom_harga=max(1, len(kom) + bool(r["total"])),
                                termasuk_bhp="tidak_jelas", sumber_bhp="", rinci="", ket="", baris_mentah=mentah, teks_harga=f"{x['v']:,}".replace(",", "."),
                                status_mesin="manual_ragu" if x["ragu"] else "manual", harga_awal=x["v"], sebab_ubah="sebagian digit pudar, nilainya dari jumlah/pola kelas" if x["pudar"] else "",
                                cek_jumlah={"cocok": "cocok", "beda": "beda"}.get(TR.cek_jumlah(r), "") if k == "total" else "",
                                rincian=json.dumps(rinc, ensure_ascii=False) if rinc else "", pola_kelas="", hx1=None, hy=None))
    return pd.DataFrame(out)


SATUAN = re.compile(r"(?i)(?:/\s*|\bper\s*)((?:sekali\s+)?(?:kali|hari|jam|menit|liter|ltr|km|kg|kilo|orang|org|lembar|lokasi|gigi|elemen|rahang|regio|film|bulan|minggu|kunjungan|tindakan|"
                    r"kantong|kolf|buah|set|unit|paket|sesi|tabung|m3|meter)(?:\s*/\s*(?:menit|jam|hari|orang))?)\b")


def satuan(pdf, teks, nama):
    if isinstance(pdf, str) and re.search(r"[A-Za-z]{3}", pdf):
        return pdf.strip()
    m = SATUAN.search(str(teks)) or SATUAN.search(str(nama))
    return m.group(0).strip() if m else ""


def ejaan(T):
    """nama_asli, kategori_asli, judul_induk dirapikan; bacaan sebelumnya disimpan di nama_ocr_awal."""
    D = collections.defaultdict(set)
    N = T[T.nama_st == "sepakat3"].drop_duplicates(["file", "nama_asli"])
    for f, n in zip(N.file, N.nama_asli):
        for w in re.findall(r"[a-z]{3,}", n.lower()):
            D[w].add(f)
    E = Ejaan({w for w, d in D.items() if len(d) >= 2})
    T["nama_ocr_awal"] = T.nama_asli
    for k in ("nama_asli", "kategori_asli", "judul_induk"):
        M = {(f, t): E.nama(t, f) if isinstance(t, str) else t for f, t in set(zip(T.file, T[k].fillna("")))}
        T[k] = [M[(f, t)] for f, t in zip(T.file, T[k].fillna(""))]
    return T


def bukti(T):
    """Label verifikasi tiap harga: yang terkuat lebih dulu. -> (verifikasi_ocr, bukti_harga)"""
    U = pd.read_csv(SILANG, dtype=dict(lama=str, ulang=str, gambar=str)).fillna("")
    kunci = lambda f, h, y, x, v: (f, int(h), round(float(y)), round(float(x)), int(v))  # noqa: E731
    B = {kunci(r.file, r.halaman, r.hy, r.hx1, r.harga): r for r in U.itertuples() if r.hy != "" and r.hx1 != ""}
    PB = {(r["file"], int(r["halaman"]), round(float(r["y"]), 1), r["kelas"], int(r["harga"])) for r in konfig("jumlah_pdf_beda.csv")}
    V, W = [], []
    for r in T.itertuples():
        b = []
        u = B.get(kunci(r.file, r.halaman, r.hy, r.hx1, r.harga)) if pd.notna(r.hy) and pd.notna(r.hx1) else None
        if r.cek_jumlah == "cocok":
            b.append("jumlah komponen = total")
        elif r.cek_jumlah == "dibetulkan":
            b.append("dibetulkan dari jumlah komponen")
        elif r.cek_jumlah == "beda" and ((r.file[:6], int(r.halaman), round(float(r.y), 1), r.kelas, int(r.harga)) in PB or r.asal_nama == "transkrip"):
            b.append("jumlah komponen di PDF memang tidak sama dengan total (angka dicocokkan dengan gambar)")
        if r.pola_kelas == "cocok":
            b.append("pola antar-kelas INA-CBG")
        if r.file.startswith("108282") and 24 <= r.halaman <= 28:
            b.append("nisbah tetap terhadap tarif INA-CBG peraturan lain")
        if r.status_mesin == "manual":
            b.append("dibaca langsung dari gambar")
        elif r.status_mesin == "sepakat3":
            b.append("tiga bacaan PP-OCR sama")
        elif r.status_mesin == "sepakat2":
            b.append("dua bacaan PP-OCR sama")
        if u is not None:
            b += [x for x, ada in ((f"{u.lama.replace('+', ' dan ')} di letak yang sama", u.lama), ("tesseract per sel", u.ulang), ("dilihat di gambar", u.gambar)) if ada]
        W.append("; ".join(b))
        V.append("ragu" if r.status_mesin == "manual_ragu" else
                 "diperbaiki_jumlah_cocok" if r.cek_jumlah == "dibetulkan" or r.status_mesin == "diperbaiki_jumlah" else
                 "jumlah_cocok" if r.cek_jumlah == "cocok" else
                 "pola_kelas_cocok" if r.pola_kelas == "cocok" else
                 "jumlah_pdf_tidak_konsisten" if r.cek_jumlah == "beda" else
                 "dibaca_manual" if r.status_mesin == "manual" else
                 "mesin_lain_sepakat" if u is not None and (u.lama or u.ulang) else
                 "dibaca_manual" if u is not None and u.gambar else
                 "peraturan_lain_cocok" if r.file.startswith("108282") and 24 <= r.halaman <= 28 else
                 "satu_mesin")
    return V, W


def main():
    tr = transkrip()
    T = susun_semua(tr)
    print("baris mesin:", len(T))
    T = cbg_ocr.terapkan(T)
    berkas = sorted(os.path.basename(g)[:-8] for g in glob.glob(os.path.join(BARIS, "*.json.gz")))
    X = baris_transkrip(tr, berkas)
    # transkrip per halaman menggantikan baris mesin halaman itu
    ganti = set(zip(X.file, X.halaman))
    buang = pd.Series([k in ganti for k in zip(T.file, T.halaman)], index=T.index)
    n_ganti = int(buang.sum())
    T = pd.concat([T[~buang], X], ignore_index=True)
    # lampiran yang tercetak dua kali
    GANDA = [(r["file"], int(r["hal_awal"]), int(r["hal_akhir"])) for r in konfig("halaman_ganda_ocr.csv")]
    ganda = pd.Series([any(f.startswith(a) and h0 <= h <= h1 for a, h0, h1 in GANDA) for f, h in zip(T.file, T.halaman)], index=T.index)
    n_ganda = int(ganda.sum())
    T, n_judul = judul_ocr.terapkan(ejaan(T[~ganda].reset_index(drop=True)))

    D = pd.read_csv(os.path.join(OUT, "dokumen_tambahan.csv"))
    per = D.drop_duplicates("file").set_index("file")
    for k in ("dokumen_id", "rs_id", "tahun", "status_bpk", "dokumen_sudah_ada"):
        T[k] = T.file.map(per[k])
    inacbg = T.file.str.startswith("108282") & (T.halaman <= 28)
    T.loc[inacbg, "kategori_asli"] = "Tarif INA-CBG"
    kosong = T.kategori_asli.str.strip() == ""
    T.loc[kosong, "kategori_asli"] = T.loc[kosong, "nama_asli"]                # bagian yang hanya berisi satu layanan: judulnya nama layanan itu
    T["nama_norm"] = [norm_name(SO.clean_name_parser(n) or n) for n in T.nama_asli]
    T["kategori_std"] = [std_category(k, n) for k, n in zip(T.kategori_asli, T.nama_norm)]
    T["satuan"] = [satuan(a, b, c) for a, b, c in zip(T.satuan_pdf, T.teks_harga, T.nama_asli)]
    T["isi_kelompok"] = [x if isinstance(x, str) else "; ".join(map(str, x)) if isinstance(x, (list, tuple)) else "" for x in T.rinci]
    T["rincian_komponen"], T["nomor_pdf"], T["posisi_y"] = T.rincian.fillna(""), T.no.fillna(""), T.y.round(1)

    # BHP dari pasal (aturan terapkan_bhp.py)
    B = pd.read_csv(BHP, dtype=str).fillna("").set_index("file")
    doc, kt = T.file.map(B.bhp_auto).fillna("tidak_jelas"), T.file.map(B.kategori_tidak).fillna("")
    buka = T.termasuk_bhp == "tidak_jelas"
    sebagian = buka & pd.Series([bool(k) and c in k.split("|") for c, k in zip(T.kategori_std, kt)], index=T.index)
    T.loc[sebagian, ["termasuk_bhp", "sumber_bhp"]] = ["tidak", "pasal_bagian"]
    sisa = buka & ~sebagian & (doc != "tidak_jelas")
    T.loc[sisa, "termasuk_bhp"] = doc[sisa]
    T.loc[sisa, "sumber_bhp"] = "pasal_dokumen"

    T["verifikasi_ocr"], T["bukti_harga"] = bukti(T)
    T["verifikasi_harga"] = T.verifikasi_ocr.map(lambda v: "belum" if v in ("ragu", "satu_mesin") else "terverifikasi")
    T["harga_ocr_awal"] = T.harga_awal.fillna(T.harga).astype(int)
    T["catatan_baca_ulang"] = T.sebab_ubah.fillna("")
    T["sumber_harga"], T["metode_ekstraksi"] = "ocr", [("transkrip_gambar" if a == "transkrip" else "ocr_sel_tabel") for a in T.asal_nama]
    kos = SO_kosakata()
    T["mutu_nama"] = [mutu(n, kos) for n in T.nama_norm]
    T = T.sort_values(["dokumen_id", "file", "halaman", "y"], kind="stable").reset_index(drop=True)

    # tanda masalah
    k = ["dokumen_id", "kategori_asli", "nama_asli", "kelas", "varian", "komponen"]
    kembar = T.groupby(k, dropna=False).harga.transform("nunique") > 1
    dup = T.duplicated(k + ["harga"], keep="first")
    fl, al = [], []
    for v, n, kb, d, ada, kom in zip(T.verifikasi_ocr, T.nama_asli, kembar, dup, T.dokumen_sudah_ada, T.komponen):
        f, a = [], []
        if v == "ragu":
            f.append("harga_ragu")
            a.append("sebagian digit harga pudar di scan, bacaannya belum pasti")
        elif v == "satu_mesin":
            f.append("harga_satu_bacaan")
            a.append("harga belum punya bukti kedua")
        if not re.search(r"[A-Za-z]", n):                       # "K", "T3", "C4" nama yang sah
            f.append("nama_kosong")
            a.append("nama layanan tidak tercetak atau tidak terbaca")
        if kom != "total":
            f.append("komponen_tanpa_total")
        if kb:
            f.append("nama_sama_harga_beda")                  # memang tercetak begitu di PDF; tetap siap pakai
        if d:
            f.append("duplikat")
        if ada:
            a.append("peraturan sudah ada di dataset utama")
        fl.append(";".join(f) or "ok")
        al.append("; ".join(a))
    T["flag_qc"], T["alasan_dicek"] = fl, al
    T["qc_masalah"] = T.verifikasi_ocr.isin(["ragu", "satu_mesin"]) | T.flag_qc.str.contains("nama_kosong")
    T["kelompok"] = ["siap_pakai" if not a else "perlu_dicek" for a in al]
    T["tarif_id"] = T.dokumen_id + "-S" + (T.groupby("dokumen_id").cumcount() + 1).map("{:06d}".format)
    T["baris_mentah"] = T.baris_mentah.fillna("").str.replace(r"\s+", " ", regex=True)
    T[KOLOM].to_csv(os.path.join(OUT, "tarif_tambahan.csv.gz"), index=False, compression=dict(method="gzip", mtime=0))

    per_f = T.groupby("file").agg(n_baris=("tarif_id", "size"), n_terverifikasi=("verifikasi_harga", lambda s: int((s == "terverifikasi").sum())),
                                  n_siap_pakai=("kelompok", lambda s: int((s == "siap_pakai").sum())))
    for c in per_f:
        D[c] = D.file.map(per_f[c]).fillna(0).astype(int)
    D.to_csv(os.path.join(OUT, "dokumen_tambahan.csv"), index=False)
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write(laporan(T, D, n_ganti, n_ganda, n_judul))
    print("halaman transkrip mengganti", n_ganti, "baris mesin; halaman ganda dibuang", n_ganda, "baris; hasil", len(T))
    print(T.kelompok.value_counts().to_dict(), T.verifikasi_ocr.value_counts().to_dict())
    return T


LABEL = {
    "mesin_lain_sepakat": "dibaca sama oleh mesin OCR lain (Tesseract/RapidOCR) di letak yang sama",
    "jumlah_cocok": "jumlah komponennya tepat sama dengan total yang tercetak",
    "dibaca_manual": "dibaca langsung dari gambar",
    "pola_kelas_cocok": "INA-CBG: nisbah antar-kelasnya tetap",
    "jumlah_pdf_tidak_konsisten": "komponen dan total di PDF memang tidak berjumlah; angkanya sudah dicocokkan dengan gambar",
    "ragu": "sebagian digit pudar, belum pasti",
    "diperbaiki_jumlah_cocok": "salah baca yang dibetulkan dari jumlah komponennya",
    "peraturan_lain_cocok": "nisbahnya tetap terhadap tarif INA-CBG peraturan lain",
    "satu_mesin": "belum punya bukti kedua"}


def laporan(T, D, n_ganti, n_ganda, n_judul):
    n = lambda x: f"{x:,}".replace(",", ".")  # noqa: E731
    sp, pd_ = T[T.kelompok == "siap_pakai"], T[T.kelompok != "siap_pakai"]
    ver = "\n".join(f"| {LABEL.get(k, k)} | {n(v)} |" for k, v in T.verifikasi_ocr.value_counts().items())
    als = "\n".join(f"  - {k}: {n(v)}" for k, v in pd_.alasan_dicek.value_counts().items())
    dok = T.groupby("dokumen_id").agg(b=("tarif_id", "size"), s=("kelompok", lambda x: int((x == "siap_pakai").sum())), h=("halaman", "nunique")).reset_index()
    nm = D.drop_duplicates("dokumen_id").set_index("dokumen_id").nama_rs
    tab = "\n".join(f"| {r.dokumen_id} | {nm.get(r.dokumen_id, '')} | {r.h} | {n(r.b)} | {n(r.s)} |" for r in dok.itertuples())
    return f"""# Dataset tambahan dari 41 buku tarif scan (dibaca ulang per sel tabel)

Versi ini menggantikan hasil OCR yang lama (11.947 baris). Parser beku, dataset v2, dan dataset utama tidak diubah.
Dibuat oleh `pilot/src/bangun_ocr_scan.py`; semua masukannya ada di repo, jadi bisa dibangun ulang tanpa OCR lagi.

## Ringkasan
- {T.file.nunique()} file PDF, {T.dokumen_id.nunique()} peraturan, {T.rs_id.nunique()} RS, {n(T.drop_duplicates(['file', 'halaman']).shape[0])} halaman bertarif.
- **{n(len(T))} baris tarif.** {n(len(sp))} siap pakai, {n(len(pd_))} perlu dicek:
{als}

## Kenapa versi lama rusak
- Parser beku bekerja per baris teks. Di scan yang miring atau rapat, dua baris tabel bercampur, jadi nama dan harga tertukar.
- Tesseract salah membaca banyak nama dan angka di tabel bergaris; 301 halaman tabel belum pernah dibaca.
- Dari 6.419 baris yang dulu berlabel siap pakai (di luar halaman ganda): 5.491 sama, 796 harganya benar tetapi namanya kurang
  lengkap atau rusak, 123 ternyata komponen (misalnya jasa sarana) dan bukan tarifnya, 9 bukan tarif atau salah baca.

## Cara yang sekarang
1. Halaman diluruskan, garis tabelnya dicari, lalu setiap sel dibaca dua mesin (PP-OCRv6 medium dan small). Bila bacaannya
   berbeda, PP-OCRv5 latin jadi penengah. Sel harga yang meragukan dibaca lagi khusus sebagai angka (`baca_angka.py`).
2. Baris disusun dari garis tabel, bukan dari baris teks. Arti tiap kolom (total, komponen, kelas, Executive, CITO) diambil
   dari kepala tabel dan, bila tidak terbaca, dari gambar (`kepala_manual_ocr.csv`).
3. Judul bagian dan butir induk ikut menjadi nama bila nama barisnya tidak berarti sendiri ("Sedang", "a. < 5 cm", "Kepala").
   Semua judul kelompok juga dibaca satu per satu: {n(n_judul)} baris yang hanya menyebut objek atau pesertanya dilengkapi judulnya
   (`judul_ikut_nama.csv`), misalnya "IgE RAST - Susu", "Parkir Mobil", "Sterilisasi - Set Hernia".
4. Tujuh dokumen dan beberapa halaman yang kabur ditulis ulang langsung dari gambar (`transkrip_ocr/`).
   Halaman transkrip menggantikan {n(n_ganti)} baris mesin.
5. {n(len(konfig('koreksi_manual_ocr.csv', ',')))} koreksi dari gambar dicatat satu per satu di `koreksi_manual_ocr.csv`.

## Bukti tiap harga (kolom verifikasi_ocr, rinciannya di bukti_harga)
| bukti terkuat | baris |
|---|---|
{ver}

Selisih antar-mesin tidak dipilih dengan suara terbanyak: 362 harga yang dibaca lain oleh mesin lama dan 221 yang dibaca lain
oleh Tesseract per sel dilihat satu per satu di gambar. Bacaan baru yang benar, kecuali satu (Palembang hal. 26, sudah dibetulkan).

## Uji ke gambar (2 Januari 2027)
- 55 halaman acak dari hasil akhir: satu per dokumen (35), lalu 20 lagi. Isinya 1.610 baris dan 2.452 harga. Semua harganya
  sama dengan gambar, kecuali 18 harga Bombana dan Banyumas yang memang sudah ditandai ragu.
- Yang ditemukan hanya soal nama dan kategori (misalnya tujuan ambulans tanpa judul kendaraannya), dan sudah dibetulkan untuk
  semua dokumen.
- Uji silang dengan dataset utama (PDF teks): 25.335 harga layanannya juga ada di sana. Median nisbahnya 1,0 dan separuhnya di antara
  0,74 dan 1,45. Dari 13.632 harga yang pembandingnya sedikitnya 5 RS, 120 jauh di luar kisaran RS lain (38 di antaranya dari
  peraturan tahun 2000-2006). 21 potongan yang paling janggal dilihat di gambar, dan semuanya memang tercetak begitu
  (misalnya Palopo "Ganti Verband / Luka" 556.000).
- Kata di nama yang beda satu huruf dari istilah umum (sekitar 80, misalnya "Befibrilator", "Tendor Transfer") juga dilihat di
  gambar. Hampir semuanya memang salah ketik di PDF-nya dan dibiarkan; dua yang salah baca dibetulkan ("Warna", "harm").
- Ini uji sampel oleh pembuat data, bukan pemeriksaan semua baris oleh orang kedua.

## Yang masih perlu diketahui
- **{n(int((T.verifikasi_ocr == 'ragu').sum()))} harga masih ragu** karena digitnya pudar (Bombana, Banyumas, dan beberapa lainnya). Semuanya masuk perlu dicek.
- Harga yang janggal tetapi memang tercetak begitu dibiarkan, misalnya Jombang hal. 63 (355.555), Lamandau "Pelvis" (total 100.000
  padahal komponennya 170.000), dan total check up Palopo.
- Salah ketik yang maksudnya jelas dibaca sesuai maksudnya: Palembang hal. 26 "3.9375.00" menjadi 3.937.500, Maros hal. 66 "80.00"
  menjadi 80.000, Lamandau hal. 16 "20 0.000" menjadi 200.000. Sen dibuang (8.126.315,79 menjadi 8.126.315).
- Purworejo 2015: bagian bawah hal. 27, 30, 34, dan 42 terpotong di PDF, jadi beberapa baris tidak bisa diambil.
- Dua harga tidak punya nama di PDF dan tidak dimasukkan: Sibolga hal. 22 (110.000) dan Pinrang 2020 hal. 24 (20.000).
- Gianyar: satu halaman hilang di antara hal. 65 dan 66; butir 39-46 memakai judul umum "Layanan Patologi Klinik".
- Palembang: hal. PDF 25/26 dan 43/44 tertukar urutannya. Nomor halaman di data tetap nomor halaman PDF.
- Lampiran yang tercetak dua kali hanya dipakai sekali ({n(n_ganda)} baris salinan dibuang): Palopo hal. 54-85, Rejang Lebong 2019
  hal. 40, Mojokerto hal. 39.
- Judul yang tidak tercetak tetapi ditambahkan supaya barisnya jelas: Sumba Tengah hal. 11 "Tindakan Operatif", Lamandau hal. 39
  "Persalinan".
- Nama INA-CBG Kutai Kartanegara yang terpotong dilengkapi dari peraturan lain (Lahat 41/2017, Kampar 42/2017, Jombang 40/2019,
  Singkawang 2/2016). Nama yang tidak ada padanannya dibiarkan seperti tercetak.
- Magelang 2000 menulis tarifnya di pasal-pasal, sebagian besar hanya untuk kelas III A. Kelas lain dihitung dengan rumus di
  peraturannya (Pasal 24 dan 26), jadi tidak dijadikan baris.
- Catatan kaki berisi tarif (misalnya tambahan perawat ambulans Gresik hal. 38) tidak dijadikan baris.
- Nama ditulis seperti di PDF, termasuk salah ketiknya. Hanya spasi yang hilang dan salah baca mesin yang dirapikan
  (`ejaan_ocr.csv`), ditambah "02" untuk oksigen yang ditulis O2 dan huruf L di tempat I ("Lnstalasi"). Bacaan aslinya di
  nama_ocr_awal.

## Kolom baru
- `judul_induk`: judul-judul di atas baris itu, dari yang paling luar. Disusun mesin; yang ketahuan salah sudah dibuang
  (`judul_induk_ocr.csv`), tetapi yang menjadi pegangan adalah `kategori_asli`.
- `rincian_komponen`: komponen tarif (jasa sarana, jasa pelayanan, BHP, dr. Bedah, ...) dalam JSON.
- `isi_kelompok`: tindakan yang tercakup satu harga, misalnya "Tindakan Kecil, terdiri dari ...".
- `satuan`, `kode_pdf`, `nomor_pdf`, `bukti_harga`, `posisi_y` (tinggi baris di halaman, dalam pt).
- `flag_qc`: `nama_sama_harga_beda` dan `duplikat` artinya memang tercetak begitu di PDF; `komponen_tanpa_total` artinya PDF tidak
  mencantumkan jumlahnya.
- `tarif_id` memakai huruf S. Nomor lama berhuruf O tidak dipakai lagi.

## Per dokumen
| dokumen | RS | halaman | baris | siap pakai |
|---|---|---|---|---|
{tab}
"""


def SO_kosakata():
    return {ln.strip() for ln in open(os.path.join(CFG, "kosakata_tarif.txt"), encoding="utf-8") if ln.strip() and not ln.startswith("#")}


def mutu(n, kos):
    w = [x for x in re.findall(r"[a-z]+", str(n).lower()) if len(x) >= 3]
    return round(sum(x in kos for x in w) / len(w), 2) if w else None


if __name__ == "__main__":
    main()
