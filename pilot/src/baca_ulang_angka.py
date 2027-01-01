"""Bacaan kedua untuk sel harga yang mencurigakan (daftar "curiga" dari kumpul_baris.py), memakai baca_angka.py.

Sel dipotong dari render 300 dpi: bila ada kotak OCR dipakai kotaknya (dan satu potongan selebar sel), bila kosong dicari
tinta di dalam sel. Keputusan: calon teratas diterima bila unggul jelas (selisih skor >= 1,0 dan >= 4 dari 9 bacaan
menempatkannya teratas); selain itu hanya calonnya yang disimpan untuk dipilih lewat jumlah komponen.
Keluaran: <folder hasil>/kedua/<halaman>.json. Pemakaian: python -I pilot/src/baca_ulang_angka.py <kerja OCR> <folder hasil> [proses]
"""
import json
import multiprocessing as mp
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_A = []


def proses(a):
    import cv2
    import numpy as np
    import baca_angka as BA
    import garis_halaman as GH
    import ppocr as P
    cv2.setNumThreads(1)
    if not _A:
        _A.append(BA.PembacaAngka())
    kerja, hasil, g = a
    b = json.load(open(os.path.join(hasil, "baris", g), encoding="utf-8"))
    d = json.load(open(os.path.join(kerja, g), encoding="utf-8"))
    im, z = GH.gambar_lurus(b["file"], b["hal"], d["rot"], d["miring"], dpi=300, maks=4200)
    im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    H, W = im.shape[:2]
    pot, asal = [], []
    for n, c in enumerate(b["curiga"]):
        x0, y0, x1, y1 = c["kotak"]
        if c["i"]:
            ks = [d["k"][i] for i in c["i"] if i >= 0]
            if len(ks) == 1 or c["sebab"] == "mesin berbeda":
                for i in c["i"]:
                    if i < 0:
                        continue
                    q = np.array(d["k"][i][0], np.float32).reshape(4, 2) / 10 * z
                    pot.append(P.potong(im, q))
                    asal.append((n, i, None))
            # satu potongan selebar sel pada tinggi teksnya (kotak OCR kadang memotong digit pertama)
            qs = np.array([np.array(k[0], float).reshape(4, 2) / 10 for k in ks])
            if len(qs):
                hh = float(np.median(qs[:, 3, 1] - qs[:, 0, 1]))
                if qs[:, :, 1].max() - qs[:, :, 1].min() < 1.8 * hh:
                    a0, a1 = max(y0 + 0.5, qs[:, :, 1].min()), min(y1 - 0.5, qs[:, :, 1].max())
                    r = [int(max(0, (x0 + 1.5) * z)), int(max(0, a0 * z)), int(min(W, (x1 - 1.5) * z)), int(min(H, a1 * z))]
                    if r[2] - r[0] > 10 and r[3] - r[1] > 8:
                        pot.append(im[r[1]:r[3], r[0]:r[2]])
                        asal.append((n, c["i"][0], "sel"))
        else:
            r = [int(max(0, (x0 + 2) * z)), int(max(0, (y0 + 1.5) * z)), int(min(W, (x1 - 2) * z)), int(min(H, (y1 - 1.5) * z))]
            if r[2] - r[0] < 12 or r[3] - r[1] < 10:
                continue
            s = cv2.cvtColor(im[r[1]:r[3], r[0]:r[2]], cv2.COLOR_BGR2GRAY)
            lt = float(np.percentile(s, 80))
            tinta = (s < lt - max(25, 0.18 * lt)).astype(np.uint8)
            tinta = cv2.morphologyEx(tinta, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
            ys, xs = np.nonzero(tinta)
            if len(ys) < 0.01 * s.size:
                continue
            a0, a1, b0, b1 = np.percentile(ys, 1), np.percentile(ys, 99), np.percentile(xs, 1), np.percentile(xs, 99)
            if b1 - b0 < 1.5 * (a1 - a0) or a1 - a0 < 5 * z / 2:
                continue
            m = int(0.15 * (a1 - a0)) + 2
            k = [int(max(0, b0 - m)), int(max(0, a0 - m)), int(min(s.shape[1], b1 + m)), int(min(s.shape[0], a1 + m))]
            pot.append(im[r[1] + k[1]:r[1] + k[3], r[0] + k[0]:r[0] + k[2]])
            asal.append((n, None, [round((r[0] + k[0]) / z, 1), round((r[1] + k[1]) / z, 1), round((r[0] + k[2]) / z, 1), round((r[1] + k[3]) / z, 1)]))
    R = _A[0].baca(pot) if pot else []
    out = {"ganti": {}, "baru": []}
    per = {}
    for (n, i, kk), r in zip(asal, R):
        if i is None:
            kand = [[int(h), round(float(s), 2), int(v)] for h, s, v in r[:6]]
            ok = bool(r) and r[0][2] >= 4 and (len(r) < 2 or r[0][1] - r[1][1] >= 1.0) and r[0][1] > -8
            out["baru"].append(dict(kotak=kk, calon=kand, nilai=int(r[0][0]) if ok else None, n=n))
        else:
            per.setdefault(i, []).append((kk, r))
    for i, rs in per.items():
        gab = {}
        for _, r in rs:
            for h, s, v in r:
                g0 = gab.setdefault(h, [-99.0, 0])
                g0[0], g0[1] = max(g0[0], s), max(g0[1], v)
        kand = sorted(([int(h), round(float(s), 2), int(v)] for h, (s, v) in gab.items()), key=lambda t: -t[1])[:8]
        ok = bool(kand) and kand[0][2] >= 4 and (len(kand) < 2 or kand[0][1] - kand[1][1] >= 1.0) and kand[0][1] > -8
        out["ganti"][str(i)] = dict(calon=kand, nilai=kand[0][0] if ok else None)
    with open(os.path.join(hasil, "kedua", g), "w", encoding="utf-8") as h:
        json.dump(out, h)
    return len(pot), sum(bool(v["nilai"]) for v in out["ganti"].values()) + sum(bool(v["nilai"]) for v in out["baru"])


def main(kerja, hasil, procs=3, awalan=None):
    os.makedirs(os.path.join(hasil, "kedua"), exist_ok=True)
    job = []
    for g in sorted(os.listdir(os.path.join(hasil, "baris"))):
        if awalan and not g.startswith(tuple(awalan.split(","))):
            continue
        if os.path.exists(os.path.join(hasil, "kedua", g)):
            continue
        b = json.load(open(os.path.join(hasil, "baris", g), encoding="utf-8"))
        if b.get("curiga"):
            job.append((kerja, hasil, g))
    print(len(job), "halaman", flush=True)
    with mp.get_context("spawn").Pool(procs, maxtasksperchild=40) as pool:
        R = list(pool.imap_unordered(proses, job))
    print("potongan", sum(a for a, _ in R), "diterima langsung", sum(b for _, b in R))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3, sys.argv[4] if len(sys.argv) > 4 else None)
