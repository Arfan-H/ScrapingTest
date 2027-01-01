"""Pemeriksaan per SEL TABEL untuk dataset tambahan OCR (dipakai bangun_tambahan_ocr.py, putaran kedua).

Garis tabel di gambar scan (garis_tabel.py) adalah bukti langsung batas baris dan kolom. Dengan garis itu:

1. Kesejajaran nama-harga (semua baris). Kata nama paling kanan dan kata harga di baris Tesseract pita harus berada di sel
   baris yang sama: tidak ada garis horizontal yang memotong segmen di antara keduanya. Bila terpotong, nama dan harga
   bisa milik baris berbeda (sel_tabel = beda_sel).
2. Baca sel harga (baris yang selnya terkurung garis atas dan bawah). Sel dipotong tepat di dalam garis (kiri/kanan:
   garis kolom, atau 12 pt dari kata harga), dari PDF ASLI 400 dpi, lalu dibaca Tesseract psm 7 dan RapidOCR.
   - Dua mesin membaca tepat satu angka yang sama dan sama dengan harga tersimpan: baca_sel = sepakat.
   - Dua mesin sepakat pada angka lain: harga dibetulkan (diperbaiki_sel, baca_sel = dibetulkan), juga untuk baris yang
     tadinya terverifikasi. Kecuali harga hasil penjumlahan komponen (selnya sel komponen) dan bacaan sel yang hanya
     kehilangan digit depan; baris itu baca_sel = lain, harga_sel menyimpan angka sel.
   - Bila sel tidak terkurung atau dua mesin tidak sepakat di sel: potongan rapat di sekitar kata harga (digabung kotak
     RapidOCR) dibaca dengan cara yang sama. Sepakat dengan harga tersimpan: potongan_sepakat. Sepakat pada angka lain:
     harga dibetulkan hanya bila nama dan harga terbukti satu sel (halaman bergaris); selain itu hanya saran
     (potongan_lain, harga_sel). Potongan yang sekadar kehilangan digit bukan bantahan.
   Cache: pilot/out/bpk_ocr/baca_sel.json.gz.
3. Baris "bertumpuk" dibantah bila nama dan harga satu sel, isi sel (RapidOCR) bernama sama (mirip >= 0,8), dan harga sel
   terbaca sama oleh dua mesin.
4. Nama dari isi sel (hanya untuk nama yang tidak terbaca). Kotak teks RapidOCR yang satu sel baris dengan harga, di kiri
   angka, dan "milik" angka harga itu (angka terdekat di kolom harga). Dipakai bila nama sel terbaca, mirip nama lama
   (>= 0,35), tidak bertentangan dengan kata yang terbaca di nama lama, dan didukung bacaan RapidOCR 300 dpi di garis
   tengah pita (mirip >= 0,6). Selain itu nama sel hanya disimpan sebagai saran_nama_sel.
"""
import gzip
import json
import multiprocessing as mp
import os
import re
import subprocess
import tempfile

import garis_tabel
import baca_ulang_ocr as BU
import kolom_banyak

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
OCR_DIR = os.path.join(ROOT, "pilot", "out", "bpk", "ocr_penuh")
CACHE_SEL = os.path.join(ROOT, "pilot", "out", "bpk_ocr", "baca_sel.json.gz")


def _kata3(s):
    return set(re.findall(r"[a-z]{3,}", str(s).lower()))


def _baris_kata(pg):
    per = {}
    for t, conf, x0, x1, top, bot, key in pg["tess"]:
        per.setdefault(tuple(key), []).append((x0, x1, top, bot, t))
    return [sorted(ws) for ws in per.values()]


def pita_kata(pg, h0, baris_mentah):
    """Kata-kata baris Tesseract pita (memuat harga h0, paling mirip teks parser) dan kata harganya; None bila pita tidak
    cocok dengan teks baris parser (kemiripan < 0,6: harga sama ada di baris lain)."""
    from turunkan_komponen import angka
    lines = [ws for ws in _baris_kata(pg) if any(h0 in angka(w[4]) or h0 in angka(w[4], True) for w in ws)]
    if not lines:
        return None
    kb = _kata3(baris_mentah)
    ws = max(lines, key=lambda ws: len(_kata3(" ".join(w[4] for w in ws)) & kb))
    if BU._mirip(" ".join(w[4] for w in ws), baris_mentah) < 0.6:
        return None
    p = [w for w in ws if h0 in angka(w[4]) or h0 in angka(w[4], True)][-1]
    return ws, p


def _pusat(w):
    return (w[0] + w[1]) / 2, (w[2] + w[3]) / 2


def batas_baris(g, P):
    """Garis horizontal tepat di atas dan di bawah titik P (membentang di x P): (y_atas, y_bawah) atau None."""
    x, y = P
    atas = [a + b * x for x0, x1, a, b in g["h"] if x0 - 2 <= x <= x1 + 2 and a + b * x < y]
    bawah = [a + b * x for x0, x1, a, b in g["h"] if x0 - 2 <= x <= x1 + 2 and a + b * x > y]
    if not atas or not bawah:
        return None
    return max(atas), min(bawah)


def kotak_sel_harga(g, p):
    """Persegi sel harga (pt) untuk kata harga p, dibatasi garis tabel; None bila tidak terkurung (tinggi sel > 60 pt)."""
    P = _pusat(p)
    bb = batas_baris(g, P)
    if not bb or bb[1] - bb[0] > 60:
        return None
    x, y = P
    kiri = [c + d * y for y0, y1, c, d in g["v"] if y0 - 2 <= y <= y1 + 2 and c + d * y < p[0] - 1]
    kanan = [c + d * y for y0, y1, c, d in g["v"] if y0 - 2 <= y <= y1 + 2 and c + d * y > p[1] + 1]
    x0 = max(kiri) + 1.5 if kiri and p[0] - max(kiri) < 120 else p[0] - 12
    x1 = min(kanan) - 1.5 if kanan and min(kanan) - p[1] < 120 else p[1] + 12
    return x0, bb[0] + 1.5, x1, bb[1] - 1.5


def kotak_kata_harga(pg, p):
    """Potongan rapat di sekitar kata harga: kotak Tesseract disatukan dengan kotak RapidOCR yang bertumpang (supaya digit
    depan yang terlewat Tesseract ikut), +-8 pt ke samping dan +-3 pt ke atas/bawah. Dipakai bila sel tidak terkurung."""
    x0, x1, y0, y1 = p[0], p[1], p[2], p[3]
    for b in pg.get("rapid") or []:
        if min(b[3], x1) - max(b[2], x0) > 0.3 * min(b[3] - b[2], x1 - x0) and min(b[5], y1) - max(b[4], y0) > 0.3 * (y1 - y0):
            x0, x1, y0, y1 = min(x0, b[2]), max(x1, b[3]), min(y0, b[4]), max(y1, b[5])
    return x0 - 8, y0 - 3, x1 + 8, y1 + 3


def _baca_sel(args):
    """(file, hal, x0, y0, x1, y1) -> key, dict(tess, rapid): sel dipotong dari PDF asli 400 dpi, diberi bingkai putih."""
    f, hal, x0, y0, x1, y1 = args
    import cv2
    import numpy as np
    import pymupdf
    cv2.setNumThreads(1)
    page = BU._buka(f)[int(hal) - 1]
    z = 400 / 72
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=pymupdf.Rect(x0, y0, x1, y1), colorspace=pymupdf.csGRAY)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    img = np.pad(img, 25, constant_values=255)
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "s.png")
        cv2.imwrite(png, img)
        env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
        tess = subprocess.run(["tesseract", png, "-", "-l", "ind+eng", "--psm", "7"], capture_output=True, text=True,
                              env=env).stdout.strip()
    bx, _ = BU._rapid()(np.ascontiguousarray(np.stack([img] * 3, axis=-1)))
    rapid = " ".join(t for _, t, _ in sorted(bx or [], key=lambda b: min(q[0] for q in b[0])))
    return f"{f}|{int(hal)}|{x0:.1f}|{y0:.1f}|{x1:.1f}|{y1:.1f}", dict(tess=tess, rapid=rapid)


def _satu_angka(t):
    n = BU.nums_ketat(t)
    return n[0] if len(n) == 1 and len(BU.nums(t)) == 1 else None


KOS6 = None


def kata_dikenal(n, kos):
    """Kata isi yang terbaca di nama lama, termasuk kata kosakata (>= 6 huruf) di dalam kata gabungan ("operasikalazion")."""
    global KOS6
    if KOS6 is None:
        KOS6 = {k for k in kos if len(k) >= 6 and k.isalpha()}
    out = set()
    for t in re.findall(r"[a-z]+", str(n).lower()):
        if len(t) >= 4 and t in kos and t not in BU.GENERIK:
            out.add(t)
        elif len(t) >= 8 and t not in kos:
            out |= {t[i:j] for i in range(len(t)) for j in range(i + 6, len(t) + 1) if t[i:j] in KOS6}
    return {w for w in out if not any(w != v and w in v for v in out)}


def nama_dari_sel(pg, g, p, ws):
    """Nama dari isi sel baris harga p (kotak RapidOCR, milik angka harga ini), atau None."""
    P = _pusat(p)
    bb = batas_baris(g, P)
    if not bb or bb[1] - bb[0] > 80:
        return None
    bx = pg.get("rapid") or []
    cy = lambda b: (b[4] + b[5]) / 2
    sebaris = [b for b in bx if abs(cy(b) - P[1]) < 60 and not garis_tabel.memotong(g, ((b[2] + b[3]) / 2, cy(b)), P)]
    num = [b for b in sebaris if BU.nums(b[0])]
    kol = [b for b in num if min(b[3], p[1]) - max(b[2], p[0]) > 0.3 * min(b[3] - b[2], p[1] - p[0])]
    if not kol:
        kol = [[p[4], 1, p[0], p[1], p[2], p[3]]]
    milik = min(kol, key=lambda b: abs(cy(b) - P[1]))
    xmin = min([b[2] for b in num if abs(cy(b) - cy(milik)) < 0.6 * max(milik[5] - milik[4], 1)] + [p[0]])
    teks = [b for b in sebaris if b[3] <= xmin + 2 and not BU.nums(b[0]) and re.search(r"[A-Za-z]{2,}", b[0])
            and min(kol, key=lambda k: abs(cy(k) - cy(b))) is milik]
    if not teks:
        return None
    teks.sort(key=lambda b: (round(cy(b) / 4), b[2]))
    n = BU.nama_sebelum_angka(" ".join(b[0] for b in teks))
    return re.sub(r"(?:\s+R[Pp]\.?)+\s*$", "", n).strip() or None


def terapkan(T, kos, pita_of):
    """Menambah kolom sel_tabel, baca_sel, harga_sel, saran_nama_sel; membetulkan harga belum terverifikasi dan nama rusak
    dengan bukti sel. Mengubah T di tempat dan mengembalikannya."""
    import pandas as pd
    hal = {(f, int(h)) for f, h in zip(T.file, T.halaman) if pd.notna(h)}
    GT = garis_tabel.garis(hal)
    kot = {}
    info = []
    for r in T.itertuples():
        if pd.isna(r.harga) or pd.isna(r.halaman):
            info.append(("-", None, None, None))
            continue
        if r.file not in kot:
            f = os.path.join(OCR_DIR, "kotak", r.file + ".json.gz")
            kot[r.file] = json.load(gzip.open(f, "rt", encoding="utf-8")) if os.path.exists(f) else {}
        pg, g = kot[r.file].get(str(int(r.halaman))), GT.get(f"{r.file}|{int(r.halaman)}")
        if not pg:
            info.append(("-", None, None, None))
            continue
        pk = pita_kata(pg, int(r.harga_ocr_awal), r.baris_mentah)
        if not pk:
            info.append(("tanpa_pita", None, None, None))
            continue
        ws, p = pk
        if not g or len(g["h"]) < 3:
            info.append(("tanpa_garis", (pg, None, p, ws), None, None))
            continue
        nw = [w for w in ws if w[1] <= p[0] and len(re.findall(r"[A-Za-z]", w[4])) >= 3]
        st = "tanpa_kata_nama" if not nw else ("beda_sel" if garis_tabel.memotong(g, _pusat(nw[-1]), _pusat(p)) else "satu_sel")
        info.append((st, (pg, g, p, ws), kotak_sel_harga(g, p), None))
    # baca sel harga
    cache = json.load(gzip.open(CACHE_SEL, "rt", encoding="utf-8")) if os.path.exists(CACHE_SEL) else {}
    kunci = []
    jobs = {}
    kunci2 = []
    for r, (st, ctx, k, _x) in zip(T.itertuples(), info):
        if k and st != "beda_sel":
            key = f"{r.file}|{int(r.halaman)}|{k[0]:.1f}|{k[1]:.1f}|{k[2]:.1f}|{k[3]:.1f}"
            kunci.append(key)
            if key not in cache:
                jobs[key] = (r.file, int(r.halaman), *k)
        else:
            kunci.append(None)
    def jalankan(jobs):
        if not jobs:
            return
        with mp.Pool(4) as pool:
            for j, (key, res) in enumerate(pool.imap_unordered(_baca_sel, list(jobs.values()), chunksize=8), 1):
                cache[key] = res
                if j % 1000 == 0:
                    print(f"  baca sel: {j}/{len(jobs)}", flush=True)
        os.makedirs(os.path.dirname(CACHE_SEL), exist_ok=True)
        tmp = CACHE_SEL + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as h:
            json.dump(cache, h)
        os.replace(tmp, CACHE_SEL)
    jalankan(jobs)
    # potongan kata harga: cadangan hanya untuk baris yang punya pita tetapi tanpa bacaan sel yang sepakat
    jobs = {}
    for r, (st, ctx, k, _x), key in zip(T.itertuples(), info, kunci):
        sepakat = bool(key and key in cache and _satu_angka(cache[key]["tess"]) is not None
                       and _satu_angka(cache[key]["tess"]) == _satu_angka(cache[key]["rapid"]))
        if ctx and st != "beda_sel" and not sepakat:
            k2 = kotak_kata_harga(ctx[0], ctx[2])
            key2 = f"{r.file}|{int(r.halaman)}|{k2[0]:.1f}|{k2[1]:.1f}|{k2[2]:.1f}|{k2[3]:.1f}"
            kunci2.append(key2)
            if key2 not in cache:
                jobs[key2] = (r.file, int(r.halaman), *k2)
        else:
            kunci2.append(None)
    jalankan(jobs)
    # bacaan ketiga (RapidOCR 300 dpi garis tengah) untuk dukungan nama sel
    c3 = json.load(gzip.open(BU.CACHE, "rt", encoding="utf-8")) if os.path.exists(BU.CACHE) else {}
    pita = [pita_of(r) for r in T.assign(harga=T.harga_ocr_awal).itertuples()]
    ver, harga, nama = T.verifikasi_ocr.to_list(), T.harga.to_list(), T.nama_asli.astype(object).to_list()
    catat = T.catatan_baca_ulang.astype(object).to_list()
    st_col, bs_col, hs_col, saran, kk_col = [], [], [], [], []

    def tambah(i, s):
        catat[i] = ((catat[i] + "; ") if isinstance(catat[i], str) else "") + s
    for i, (r, (st, ctx, k, _x), key, key2, pp) in enumerate(zip(T.itertuples(), info, kunci, kunci2, pita)):
        st_col.append(st)
        bs, hs, sn = "-", None, None
        if key and key in cache and pd.notna(r.harga):
            h = int(harga[i])
            ta, tr = _satu_angka(cache[key]["tess"]), _satu_angka(cache[key]["rapid"])
            if ta is not None and ta == tr:
                hs = ta
                if ta == h:
                    bs = "sepakat"
                    if ver[i] == "belum_terverifikasi":
                        ver[i] = "sel_sepakat"
                else:
                    bs = "lain"
                    # sel dibaca lain oleh dua mesin: harga dibetulkan, juga untuk baris yang tadinya "terverifikasi"
                    # (audit: 12 dari 12 sel benar, mis. "LENGKONG" 850.000 -> 250.000, "Kanula" 21.000 -> 27.000).
                    # Kecuali: harga hasil penjumlahan komponen (selnya sel komponen) dan bacaan sel yang hanya
                    # kehilangan digit depan (digit samar).
                    turun_digit = str(h).endswith(str(ta)) and len(str(h)) > len(str(ta))
                    if ver[i] not in ("diperbaiki_jumlah_cocok", "komponen_ganda") and not turun_digit:
                        tambah(i, f"harga dibetulkan {h:,} -> {ta:,} (sel tabel 400 dpi: Tesseract dan RapidOCR sepakat; "
                                  f"verifikasi sebelumnya {ver[i]})".replace(",", "."))
                        harga[i], ver[i], bs = ta, "diperbaiki_sel", "dibetulkan"
            else:
                bs = "tak_sepakat"
        # potongan kata harga (sel tak terkurung, atau dua mesin tak sepakat di sel): hanya konfirmasi atau saran. Harga
        # tidak diganti: tanpa garis tabel, pasangan nama-harga tidak bisa dipastikan (audit: "Teladan I" mendapat angka
        # baris "Teladan II"), dan satu "baris" ternyata tanggal dokumen.
        if bs in ("-", "tak_sepakat") and key2 and key2 in cache and pd.notna(r.harga):
            h = int(harga[i])
            ta, tr = _satu_angka(cache[key2]["tess"]), _satu_angka(cache[key2]["rapid"])
            if ta is not None and ta == tr:
                sh, st2 = str(h), str(ta)
                hilang_digit = len(st2) < len(sh) and (sh.startswith(st2) or sh.endswith(st2))
                if ta == h:
                    hs, bs = ta, "potongan_sepakat"
                    if ver[i] == "belum_terverifikasi":
                        ver[i] = "potongan_sepakat"
                elif hilang_digit:
                    bs = "tak_sepakat"          # potongan kehilangan digit ("1.576.000" terbaca "1.576"): bukan bantahan
                else:
                    hs, bs = ta, "potongan_lain"
                    # di halaman bergaris dengan nama dan harga satu sel, pasangan nama-harga terbukti: harga dibetulkan
                    if st == "satu_sel" and ver[i] not in ("diperbaiki_jumlah_cocok", "komponen_ganda"):
                        tambah(i, f"harga dibetulkan {h:,} -> {ta:,} (potongan kata harga 400 dpi: Tesseract dan RapidOCR "
                                  f"sepakat; verifikasi sebelumnya {ver[i]})".replace(",", "."))
                        harga[i], ver[i], bs = ta, "diperbaiki_potongan", "potongan_dibetulkan"
        # baris "bertumpuk" (RapidOCR melihat dua angka bertumpuk di pita): dibantah bila garis tabel menunjukkan nama dan
        # harga satu sel (st == satu_sel), isi sel itu bernama sama (mirip >= 0,8), dan harga sel terbaca sama
        if (ctx and st == "satu_sel" and isinstance(catat[i], str) and "bertumpuk" in catat[i]
                and bs in ("sepakat", "dibetulkan")):
            pg, g, p, ws = ctx
            n = nama_dari_sel(pg, g, p, ws)
            if n and BU._mirip(n, nama[i]) >= 0.8:
                tambah(i, "bertumpuk dibantah garis tabel: nama dan harga satu sel, isi sel sama")
        # nama dari sel, hanya untuk nama tak terbaca (butuh garis tabel)
        if ctx and ctx[1] is not None and not BU.nama_terbaca(nama[i], kos):
            pg, g, p, ws = ctx
            n = nama_dari_sel(pg, g, p, ws)
            if n and BU.nama_terbaca(n, kos) and BU._mirip(n, nama[i]) >= 0.35:
                b = re.sub(r"[^a-z]", "", n.lower())
                if all(w in b for w in kata_dikenal(nama[i], kos)):
                    rb = c3.get(f"{r.file}|{int(r.halaman)}|{pp[1]:.1f}|{pp[2]:.1f}") if pp else None
                    t3 = BU.nama_sebelum_angka(rb["rapid"]) if rb else ""
                    if t3 and BU._mirip(re.sub(r"\W", "", t3.lower()), re.sub(r"\W", "", n.lower())) >= 0.6:
                        tambah(i, f'nama dari sel tabel (didukung bacaan 300 dpi): "{nama[i]}" -> "{n}"')
                        nama[i] = n
                    else:
                        sn = n
        bs_col.append(bs)
        hs_col.append(hs)
        saran.append(sn)
        # tabel berkolom kelas: hanya satu kolom tercatat sebagai Non-kelas (kolom_banyak.py)
        kk = False
        if (r.kelas == "Non-kelas" and r.komponen == "total" and pd.notna(harga[i])
                and ver[i] not in ("jumlah_cocok", "diperbaiki_jumlah_cocok", "komponen_ganda")):
            kk = kolom_banyak.berkolom_kelas_baris(ctx[0] if ctx else None, ctx[3] if ctx else None, r.baris_mentah,
                                                   int(r.harga_ocr_awal))
        kk_col.append(kk)
    T["verifikasi_ocr"], T["harga"], T["nama_asli"], T["catatan_baca_ulang"] = ver, harga, nama, catat
    T["sel_tabel"], T["baca_sel"], T["harga_sel"], T["saran_nama_sel"] = st_col, bs_col, hs_col, saran
    T["kolom_kelas"] = kk_col
    T["harga_sel"] = T.harga_sel.astype("Int64")
    return T
