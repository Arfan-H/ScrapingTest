"""Garis tabel di halaman scan: dipakai untuk memastikan nama dan harga sebuah baris tarif ada di SEL BARIS yang sama.

Pita baris Tesseract bisa condong ke baris tetangga pada scan miring, sehingga harga satu baris tercatat untuk nama baris
lain walaupun dua mesin OCR sepakat dan jumlah komponennya cocok (contoh: "PROSEDUR LUTUT ... (SEDANG)" mendapat angka
baris "(BERAT)"). Garis tabel di gambar scan adalah bukti langsung batas baris.

Per halaman (dirender dari PDF ASLI, 150 dpi abu-abu):
- Gambar dibinerkan (Otsu), lalu dibuka secara morfologi dengan elemen garis horizontal (dan vertikal) sepanjang 40 px,
  sehingga hanya goresan panjang yang tersisa. Potongan garis yang terputus atau bertangga (scan miring) disatukan dengan
  pelebaran kecil.
- Komponen yang panjangnya >= 12% lebar halaman (horizontal) atau >= 4% tinggi halaman (vertikal) dianggap garis tabel.
  Tiap garis horizontal disimpan sebagai segmen miring: x0, x1 dan y = a + b*x (satuan pt, koordinat PDF).
Hasil disimpan di pilot/out/bpk_ocr/garis_tabel.json.gz.

Dua kotak ada di baris yang sama bila tidak ada garis horizontal yang memotong segmen antara pusat keduanya.
"""
import gzip
import json
import multiprocessing as mp
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
CACHE = os.path.join(ROOT, "pilot", "out", "bpk_ocr", "garis_tabel.json.gz")
DPI = 150


def _deteksi(args):
    f, hal = args
    import cv2
    import numpy as np
    import pymupdf
    from baca_ulang_ocr import _buka
    cv2.setNumThreads(1)
    page = _buka(f)[int(hal) - 1]
    z = min(DPI / 72, 2500 / max(page.rect.width, page.rect.height))
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csGRAY)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width)
    _, bw = cv2.threshold(img, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    H, W = bw.shape
    hasil = {"h": [], "v": [], "z": z, "w": W / z, "tinggi": H / z}
    # horizontal
    hor = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1)))
    hor = cv2.dilate(hor, cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(hor, connectivity=8)
    for i in range(1, n):
        x, y, ww, hh, _a = st[i]
        if ww < 0.12 * W or hh > max(15, 0.06 * ww):
            continue
        ys, xs = np.nonzero(lab[y:y + hh, x:x + ww] == i)
        b, a = np.polyfit(xs + x, ys + y, 1)
        hasil["h"].append([round(x / z, 1), round((x + ww) / z, 1), round(a / z, 2), round(float(b), 5)])
    # vertikal
    ver = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40)))
    ver = cv2.dilate(ver, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 15)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(ver, connectivity=8)
    for i in range(1, n):
        x, y, ww, hh, _a = st[i]
        if hh < 0.04 * H or ww > max(15, 0.06 * hh):
            continue
        ys, xs = np.nonzero(lab[y:y + hh, x:x + ww] == i)
        d, c = np.polyfit(ys + y, xs + x, 1)
        hasil["v"].append([round(y / z, 1), round((y + hh) / z, 1), round(c / z, 2), round(float(d), 5)])
    return f"{f}|{int(hal)}", hasil


def garis(pasangan, proses=4):
    """{(file, hal)} -> dict "file|hal" -> garis halaman. Memakai dan mengisi cache."""
    cache = json.load(gzip.open(CACHE, "rt", encoding="utf-8")) if os.path.exists(CACHE) else {}
    jobs = [p for p in sorted(pasangan) if f"{p[0]}|{int(p[1])}" not in cache]
    if jobs:
        with mp.Pool(proses) as pool:
            for k, (key, res) in enumerate(pool.imap_unordered(_deteksi, jobs, chunksize=4), 1):
                cache[key] = res
                if k % 200 == 0:
                    print(f"  garis tabel: {k}/{len(jobs)}", flush=True)
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        tmp = CACHE + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as h:
            json.dump(cache, h)
        os.replace(tmp, CACHE)
    return cache


def memotong(g, p, q, tepi=2.0):
    """True bila ada garis horizontal halaman g yang memotong segmen dari titik p ke titik q (x, y dalam pt), yaitu p dan q
    berada di sisi garis yang berbeda dan garis itu membentang di x perpotongannya."""
    (xp, yp), (xq, yq) = p, q
    for x0, x1, a, b in g["h"]:
        dp, dq = yp - (a + b * xp), yq - (a + b * xq)
        if dp * dq >= 0 or min(abs(dp), abs(dq)) < 0.3:
            continue
        t = dp / (dp - dq)
        xc = xp + t * (xq - xp)
        if x0 - tepi <= xc <= x1 + tepi:
            return True
    return False
