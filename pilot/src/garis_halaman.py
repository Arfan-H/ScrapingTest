"""Deteksi garis tabel di halaman scan, termasuk garis pudar atau putus-putus (dipakai setelah ocr_ppocr.py).

Halaman dirender dari PDF asli, lalu diputar dan diluruskan persis seperti saat OCR (rot dan miring dari cache), 150 dpi.
Garis = piksel yang lebih gelap dari latar setempat (kontras kecil pun dihitung), tipis, dan RAPAT sepanjang jendela
panjang: >= 70% piksel jendela 61 px bertinta. Huruf tidak lolos karena pada satu baris piksel tintanya jarang rapat.
Potongan garis lalu dipanjangkan ke kiri dan kanan selama masih ada bukti tinta tipis di jalurnya (>= 45%).
Hasil per halaman: {"<ambang>": {h: [[x0, x1, [y..12]]], v: [[y0, y1, [x..12]]]}} dalam pt halaman lurus, untuk tiga kepekaan.
Pemakaian: python -I pilot/src/garis_halaman.py <folder kerja OCR> <keluaran.json.gz> [proses]
"""
import gzip
import json
import multiprocessing as mp
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
ASLI = os.environ.get("OCR_ASLI") or os.path.join(ROOT, "bpk_v3", "buku_tarif", "ocr")
DPI = 150
AMBANG = (0, 30, 70)       # beberapa kepekaan; yang menghasilkan sel paling rapi dipilih di tahap struktur


def gambar_lurus(f, hal, rot, miring, dpi=DPI, maks=2400):
    """Gambar abu-abu halaman dalam koordinat halaman lurus -> (array, piksel per pt)."""
    import cv2
    import numpy as np
    import pymupdf
    page = pymupdf.open(os.path.join(ASLI, f))[int(hal) - 1]
    L = max(page.rect.width, page.rect.height)
    z = min(max(dpi / 72, 1500 / L), maks / L)
    px = page.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csGRAY)
    im = np.frombuffer(px.samples, np.uint8).reshape(px.height, px.width).copy()
    if rot:
        im = cv2.rotate(im, {90: cv2.ROTATE_90_CLOCKWISE, 270: cv2.ROTATE_90_COUNTERCLOCKWISE, 180: cv2.ROTATE_180}[rot])
    if abs(miring) > 0.08:
        H, W = im.shape
        im = cv2.warpAffine(im, cv2.getRotationMatrix2D((W / 2, H / 2), miring, 1.0), (W, H), flags=cv2.INTER_CUBIC,
                            borderMode=cv2.BORDER_REPLICATE)
    return im, z


def deteksi(im, ambang=0.0, min_h=0.05, min_v=0.02, jendela=61):
    """-> (h, v) garis patah [awal, akhir, [12 posisi]] dalam piksel. ambang: kontras minimum tinta garis (0 = otomatis)."""
    import cv2
    import numpy as np
    bg = cv2.medianBlur(cv2.dilate(im, np.ones((5, 5), np.uint8)), 31)
    C = bg.astype(np.int16) - im.astype(np.int16)
    derau = float(np.percentile(np.abs(C), 50))
    t_lemah = max(9.0, 3.0 * derau, ambang)
    hasil = []
    for arah in ("h", "v"):
        # garis tegak palsu (kaki huruf baris-baris rapat yang sejajar) dibuang di tahap struktur memakai kotak teks OCR
        rapat, rapat_ulur = (0.70, 0.45) if arah == "h" else (0.75, 0.60)
        A = C if arah == "h" else C.T
        H, W = A.shape
        M = (A > t_lemah).astype(np.uint8)
        # tipis: buang daerah bertinta yang tebalnya > 8 px tegak lurus garis
        tebal = cv2.morphologyEx(M, cv2.MORPH_OPEN, np.ones((9, 1), np.uint8))
        T = cv2.subtract(M, tebal)
        T3 = cv2.dilate(T, np.ones((3, 1), np.uint8))                 # toleransi 1 px tegak (miring sisa)
        D = cv2.boxFilter(T3.astype(np.float32), -1, (jendela, 1))
        kand = ((D >= rapat) & (T3 > 0)).astype(np.uint8)
        kand = cv2.morphologyEx(kand, cv2.MORPH_CLOSE, np.ones((1, 25), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(kand, np.ones((3, 9), np.uint8)), connectivity=8)
        seg = []
        min_p = (min_h if arah == "h" else min_v) * W
        for i in range(1, n):
            x, y, w, h, _a = st[i]
            if w < min_p or h > max(12, 0.05 * w):
                continue
            sub = (lab[y:y + h, x:x + w] == i) & (kand[y:y + h, x:x + w] > 0)
            kol = np.nonzero(sub.any(0))[0]
            if len(kol) < 0.5 * min_p:
                continue
            a, b = int(kol[0]), int(kol[-1])
            xs = np.linspace(a, b, 12)
            lb = max(4, (b - a) // 20)
            ys = []
            for c in xs:
                yy = np.nonzero(sub[:, int(max(0, c - lb)):int(c + lb + 1)])[0]
                ys.append(float(np.median(yy)) if len(yy) else np.nan)
            ys = np.array(ys)
            ok = ~np.isnan(ys)
            if ok.sum() < 2:
                continue
            ys = np.interp(xs, xs[ok], ys[ok])
            seg.append([x + a, x + b, ys + y])
        # panjangkan selama ada bukti tinta tipis
        LM = cv2.dilate((A > max(6.0, 2.0 * derau, 0.6 * ambang)).astype(np.uint8), np.ones((3, 1), np.uint8))
        out = []
        for a, b, ys in seg:
            p = np.polyfit(np.linspace(a, b, 12), ys, 1)
            P = [(a, ys[0]), (b, ys[-1])]
            for tanda in (-1, 1):
                x0, y0 = P[0] if tanda < 0 else P[1]
                x = x0
                while True:
                    x2 = x + tanda * 24
                    if not 0 <= x2 < W:
                        break
                    rng = np.arange(min(x, x2), max(x, x2))
                    best = (0.0, y0)
                    for dy in (-1, 0, 1):
                        yy = np.clip(np.round(y0 + p[0] * (rng - x) + dy).astype(int), 0, H - 1)
                        f = float(LM[yy, rng].mean())
                        if f > best[0] + 0.05:
                            best = (f, y0 + dy)
                    if best[0] < rapat_ulur:
                        break
                    x, y0 = x2, best[1] + p[0] * (x2 - x)
                if tanda < 0:
                    P.insert(0, (x, y0))
                else:
                    P.append((x, y0))
            xs_ = np.r_[P[0][0], np.linspace(a, b, 12), P[-1][0]]
            ys_ = np.r_[P[0][1], ys, P[-1][1]]
            q = np.linspace(P[0][0], P[-1][0], 12)
            out.append([float(q[0]), float(q[-1]), [float(v) for v in np.interp(q, xs_, ys_)]])
        # buang kembar (garis yang hampir berimpit dan tumpang tindih)
        out.sort(key=lambda g: -(g[1] - g[0]))
        akhir = []
        for g in out:
            xm = np.linspace(g[0], g[1], 12)
            if any(k[0] - 3 <= g[0] and g[1] <= k[1] + 3 and
                   np.median(np.abs(np.interp(xm, np.linspace(k[0], k[1], 12), k[2]) - g[2])) < 3.0 for k in akhir):
                continue
            akhir.append(g)
        hasil.append(akhir)
    return hasil


def proses(a):
    import cv2
    cv2.setNumThreads(1)
    f, hal, rot, miring = a
    im, z = gambar_lurus(f, hal, rot, miring)
    r = lambda G: [[round(g[0] / z, 1), round(g[1] / z, 1), [round(x / z, 1) for x in g[2]]] for g in G]  # noqa: E731
    out = {}
    for t in AMBANG:
        h, v = deteksi(im, t)
        out[str(t)] = dict(h=r(h), v=r(v))
    return f"{f}|{hal}", out


def main(kerja, keluar, procs=4):
    nama = {f[:60]: f for f in os.listdir(ASLI)}
    hasil = json.load(gzip.open(keluar, "rt", encoding="utf-8")) if os.path.exists(keluar) else {}
    job = []
    for g in sorted(os.listdir(kerja)):
        if g.endswith(".json"):
            f, h = g[:-5].rsplit("|", 1)
            if f"{nama[f]}|{h}" not in hasil:
                d = json.load(open(os.path.join(kerja, g), encoding="utf-8"))
                job.append((nama[f], int(h), d["rot"], d["miring"]))
    print(len(job), "halaman", flush=True)
    with mp.Pool(procs) as pool:
        for k, (key, r) in enumerate(pool.imap_unordered(proses, job, chunksize=4), 1):
            hasil[key] = r
    tmp = keluar + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as h:
        json.dump(hasil, h, separators=(",", ":"))
    os.replace(tmp, keluar)
    print("selesai", len(hasil), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
