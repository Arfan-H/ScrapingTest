"""Lembar periksa: potongan gambar scan per baris tarif, bernomor, untuk dicocokkan mata dengan bacaan mesin.

lembar(baris, keluar): baris = list dict(file, hal, y0, y1, x0, x1, kiri (teks kecil di kiri)) -> gambar PNG berisi
potongan yang ditumpuk; nomor urut dicetak di kiri. Halaman dirender lurus (garis_halaman.gambar_lurus); y memakai koordinat
halaman rata dan dikembalikan ke gambar dengan parameter pelurusan bila ada.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def lembar(baris, keluar, kerja, lebar=1500, dpi=220, per=34, tinggi_maks=1900, kuat=False):
    import cv2
    import numpy as np
    import garis_halaman as GH
    gbr, hasil, kanvas, tinggi = {}, [], [], 0
    hal_no = 0

    def simpan():
        nonlocal kanvas, tinggi, hal_no
        if kanvas:
            p = f"{keluar}_{hal_no:02d}.png"
            cv2.imwrite(p, np.vstack(kanvas))
            hasil.append(p)
            kanvas, tinggi, hal_no = [], 0, hal_no + 1
    for n, b in enumerate(baris, 1):
        k = (b["file"], b["hal"])
        if k not in gbr:
            d = json.load(open(os.path.join(kerja, f"{b['file'][:60]}|{b['hal']}.json"), encoding="utf-8"))
            gbr.clear()
            gbr[k] = GH.gambar_lurus(b["file"], b["hal"], d["rot"], d["miring"], dpi=dpi, maks=4200)
        im, z = gbr[k]
        H, W = im.shape
        y0, y1, x0, x1 = int(max(0, (b["y0"] - 1.5) * z)), int(min(H, (b["y1"] + 1.5) * z)), int(max(0, b["x0"] * z)), int(min(W, b["x1"] * z))
        if y1 - y0 < 4 or x1 - x0 < 4:
            continue
        c = im[y0:y1, x0:x1]
        if kuat:
            lo, hi = np.percentile(c, 2), np.percentile(c, 80)
            c = np.clip((c.astype(np.float32) - lo) / max(hi - lo, 15) * 255, 0, 255).astype(np.uint8)
        s = min((lebar - 90) / c.shape[1], 2.2)
        c = cv2.resize(c, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        k_ = np.full((c.shape[0] + 3, lebar, 3), 255, np.uint8)
        k_[1:1 + c.shape[0], 86:86 + c.shape[1]] = cv2.cvtColor(c, cv2.COLOR_GRAY2BGR)
        k_[-1] = (200, 200, 255)
        cv2.putText(k_, str(n), (4, min(c.shape[0], 22) if c.shape[0] > 14 else 12), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (0, 0, 220), 2)
        if tinggi + k_.shape[0] > tinggi_maks or len(kanvas) >= per:
            simpan()
        kanvas.append(k_)
        tinggi += k_.shape[0]
    simpan()
    return hasil
