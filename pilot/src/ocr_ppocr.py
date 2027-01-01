"""Baca ulang penuh halaman scan buku tarif dengan PP-OCRv6 (ppocr.py): teks per kotak + garis tabel, per halaman.

Kenapa dibaca ulang dari awal: hasil OCR pertama (Tesseract) rusak pada scan miring dan tabel rapat, lalu parser melebur
baris yang berdekatan (huruf dua baris terselang-seling). Selain itu 800-an halaman dilewati karena Tesseract menemukan
kurang dari 5 harga; sebagian ternyata berisi tabel (termasuk halaman yang terputar 90 derajat).

Per halaman (dirender dari PDF ASLI):
1. Render 300 dpi (sisi panjang 2.800-4.200 px).
2. Deteksi baris teks. Bila sebagian besar kotak tegak, halaman terputar: dicoba 90 dan 270 derajat, dipilih yang bacaannya
   paling yakin. Halaman terbalik (180) dicoba bila bacaan kotak terpanjang tidak yakin.
3. Diluruskan: sudut miring = median sudut kotak lebar; gambar diputar. Semua koordinat keluaran memakai halaman lurus ini.
4. Garis tabel: ambang Otsu + adaptif, dibuka dengan elemen garis 40 px, disimpan sebagai garis patah (12 titik) supaya
   garis melengkung tetap tepat.
5. Kotak yang dilintasi garis kolom (garis tegak nyata di tinggi kotak itu) dipecah di garisnya.
6. Dibaca dua mesin: PP-OCRv6 medium (m) dan PP-OCRv6 small (s). Bila berbeda (harga: digitnya berbeda), PP-OCRv5 latin
   (l, data latih dan arsitektur lain) jadi penengah.

Keluaran: <keluar>/<file>.json.gz = {"<hal>": {w, t, rot, miring, h: [[x0, x1, [y..12]]], v: [[y0, y1, [x..12]]],
  k: [[x0,y0,..,x3,y3 (0,1 pt)], [teks_m, skor], [teks_l, skor] | null, [teks_s, skor] | null, [posisi huruf m 0..1000], pecah]}}
Pemakaian: PPOCR_DIR=<model> python -I pilot/src/ocr_ppocr.py <daftar.json [[file, hal], ...]> <folder kerja> [proses]
           lalu: python -I pilot/src/ocr_ppocr.py gabung <folder kerja> <folder keluar>
"""
import gzip
import json
import multiprocessing as mp
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
ASLI = os.environ.get("OCR_ASLI") or os.path.join(ROOT, "bpk_v3", "buku_tarif", "ocr")
sys.path.insert(0, HERE)
_M = {}


def _mesin():
    if not _M:
        import cv2
        import ppocr as P
        cv2.setNumThreads(1)
        _M["P"] = P
        _M["det"] = P.Deteksi("PP-OCRv6_medium_det_onnx", threads=1)
        _M["m"] = P.Baca("PP-OCRv6_medium_rec_onnx", threads=1)
        _M["l"] = P.Baca("latin_PP-OCRv5_mobile_rec_onnx", threads=1)
        _M["s"] = P.Baca("PP-OCRv6_small_rec_onnx", threads=1)
    return _M


def kunci(t):
    """Bentuk banding dua bacaan: huruf kecil, tanpa spasi, I/l/1/| dan O/0 disamakan."""
    t = re.sub(r"[\s]", "", t).lower().replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return re.sub(r"[il|!1]", "1", t).replace("o", "0")


HARGA = re.compile(r"^\W*(?:rp)?\W*\d[\d.,:; ]*\d\W*$", re.I)


def sama(a, b):
    """Dua bacaan dianggap sama: angka dibandingkan digitnya saja, selain itu bentuk banding kunci()."""
    if HARGA.match(a) and HARGA.match(b):
        return re.sub(r"\D", "", a) == re.sub(r"\D", "", b)
    return kunci(a) == kunci(b)


def ukuran(q):
    import numpy as np
    return (max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3])), max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1])))


def garis(gray, maks=1800):
    """Garis tabel di gambar abu-abu lurus -> (h, v, mask tegak, skala). Garis = [awal, akhir, 12 posisi] piksel gambar asli."""
    import cv2
    import numpy as np
    r = min(1.0, maks / max(gray.shape))
    g = cv2.resize(gray, None, fx=r, fy=r, interpolation=cv2.INTER_AREA) if r < 1 else gray
    _, b1 = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    b2 = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 12)
    bw = cv2.bitwise_or(b1, b2)
    H, W = bw.shape
    out = {"h": [], "v": []}
    masks = {}
    for arah in ("h", "v"):
        a = bw if arah == "h" else bw.T.copy()
        h_, w_ = a.shape
        op = cv2.morphologyEx(a, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1)))
        masks[arah] = op if arah == "h" else op.T.copy()
        dl = cv2.dilate(op, cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3)))
        n, lab, st, _ = cv2.connectedComponentsWithStats(dl, connectivity=8)
        min_p = 0.05 * w_ if arah == "h" else 0.025 * w_
        for i in range(1, n):
            x, y, ww, hh, _a = st[i]
            if ww < min_p or hh > max(14, 0.05 * ww):
                continue
            sub = lab[y:y + hh, x:x + ww] == i
            xs = np.linspace(0, ww - 1, 12)
            lb = max(3, ww // 24)
            ys = []
            for c in xs:
                s0, s1 = int(max(0, c - lb)), int(min(ww, c + lb + 1))
                yy = np.nonzero(sub[:, s0:s1])[0]
                ys.append(float(yy.mean()) if len(yy) else np.nan)
            ys = np.array(ys)
            ok = ~np.isnan(ys)
            ys = np.interp(xs, xs[ok], ys[ok])
            out[arah].append([(x + 7) / r if ww > 30 else x / r, (x + ww - 7) / r if ww > 30 else (x + ww) / r,
                              [float((y + v) / r) for v in ys]])
    return out["h"], out["v"], masks["v"], r


def proses(a):
    import cv2
    import numpy as np
    import pymupdf
    f, hal, kerja = a
    tuju = os.path.join(kerja, f"{f[:60]}|{hal}.json")
    if os.path.exists(tuju):
        return f, hal, 0, 0.0
    t0 = time.time()
    M = _mesin()
    P = M["P"]
    page = pymupdf.open(os.path.join(ASLI, f))[hal - 1]
    L = max(page.rect.width, page.rect.height)
    z = min(max(300 / 72, 2800 / L), 4200 / L)
    px = page.get_pixmap(matrix=pymupdf.Matrix(z, z))
    im = np.frombuffer(px.samples, np.uint8).reshape(px.height, px.width, px.n)[:, :, :3][:, :, ::-1].copy()
    K = M["det"].kotak(im)
    dim = [ukuran(q) for q, _ in K]
    pjg = [(w, h) for w, h in dim if max(w, h) > 1.5 * min(w, h)]
    rot = 0

    def skor(img, kot, n=10):
        kk = sorted(kot, key=lambda t: -ukuran(t[0])[0])
        kk = [q for q, _ in kk if ukuran(q)[0] < 25 * ukuran(q)[1]][:n]
        H = M["m"].baca([P.potong(img, q) for q in kk])
        return float(np.mean([h[1] for h in H])) if H else 0.0
    if len(pjg) >= 5 and sum(h > w for w, h in pjg) > 0.5 * len(pjg):
        best = None
        for r_, kode in ((90, cv2.ROTATE_90_CLOCKWISE), (270, cv2.ROTATE_90_COUNTERCLOCKWISE)):
            im_ = cv2.rotate(im, kode)
            K_ = M["det"].kotak(im_)
            s_ = skor(im_, K_)
            if best is None or s_ > best[0]:
                best = (s_, r_, im_, K_)
        _, rot, im, K = best
    elif len(pjg) >= 5 and (s0 := skor(im, K)) < 0.75:
        im_ = cv2.rotate(im, cv2.ROTATE_180)
        K_ = M["det"].kotak(im_)
        if skor(im_, K_) > s0 + 0.1:
            rot, im, K = 180, im_, K_
    # luruskan
    sud = [(np.degrees(np.arctan2(*(q[1] - q[0])[::-1])), ukuran(q)[0]) for q, _ in K if ukuran(q)[0] > 4 * ukuran(q)[1]]
    miring = 0.0
    if len(sud) >= 3:
        s_ = sorted(sud)
        cum = np.cumsum([w for _, w in s_])
        miring = float(s_[int(np.searchsorted(cum, cum[-1] / 2))][0])
        if abs(miring) > 12:
            miring = 0.0
    H, W = im.shape[:2]
    if abs(miring) > 0.08:
        A = cv2.getRotationMatrix2D((W / 2, H / 2), miring, 1.0)
        im = cv2.warpAffine(im, A, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        K = [((np.c_[q, np.ones(4)] @ A.T).astype(np.float32), s) for q, s in K]
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    gh, gv, mv, r = garis(gray)
    # pecah kotak di garis kolom
    kot = []
    for q, _ in K:
        w, h = ukuran(q)
        pot = []
        if w > 1.6 * h:
            yc0, yc1 = float(q[:, 1].min()), float(q[:, 1].max())
            xa, xb = float(q[:, 0].min()), float(q[:, 0].max())
            a0, a1 = int((yc0 + 0.15 * h) * r), int((yc1 - 0.15 * h) * r) + 1
            for y0, y1, xs in gv:
                ym = (yc0 + yc1) / 2
                if not (y0 - 2 <= ym <= y1 + 2):
                    continue
                x = float(np.interp(ym, np.linspace(y0, y1, 12), xs))
                if not (xa + 0.45 * h < x < xb - 0.45 * h):
                    continue
                c0, c1 = int((x - 5) * r), int((x + 5) * r) + 2
                blok = mv[max(a0, 0):a1, max(c0, 0):c1]
                if blok.size and (blok.max(1) > 0).mean() >= 0.75:
                    pot.append(x)
        pot = sorted(pot)
        pot = [x for i, x in enumerate(pot) if i == 0 or x - pot[i - 1] > 0.3 * h]
        if not pot:
            kot.append((q, 0))
            continue
        bts = [None] + pot + [None]
        for b0, b1 in zip(bts, bts[1:]):
            t_ = lambda x: (x - float(q[0][0])) / max(float(q[1][0] - q[0][0]), 1e-6)  # noqa: E731
            u0 = 0.0 if b0 is None else t_(b0 + 0.06 * h)
            u1 = 1.0 if b1 is None else t_(b1 - 0.06 * h)
            if (u1 - u0) * w < 0.35 * h:
                continue
            q2 = np.array([q[0] + u0 * (q[1] - q[0]), q[0] + u1 * (q[1] - q[0]), q[3] + u1 * (q[2] - q[3]), q[3] + u0 * (q[2] - q[3])], np.float32)
            kot.append((q2, 1))
    cr = [P.potong(im, q) for q, _ in kot]
    m = M["m"].baca(cr)
    s_ = M["s"].baca(cr)
    beda = [i for i in range(len(cr)) if not sama(m[i][0], s_[i][0]) or min(m[i][1], s_[i][1]) < 0.6]
    l3 = dict(zip(beda, M["l"].baca([cr[i] for i in beda])))
    out = []
    for i, (q, pc) in enumerate(kot):
        if not (m[i][0].strip() or s_[i][0].strip()):
            continue
        out.append([[int(round(float(v) / z * 10)) for v in q.reshape(-1)], [m[i][0], round(m[i][1], 3)],
                    [l3[i][0], round(l3[i][1], 3)] if i in l3 else None, [s_[i][0], round(s_[i][1], 3)], [int(1000 * c[2]) for c in m[i][2]], pc])
    bl = lambda G: [[round(a_ / z, 1), round(b_ / z, 1), [round(v / z, 1) for v in vs]] for a_, b_, vs in G]  # noqa: E731
    res = dict(w=round(W / z, 1), t=round(H / z, 1), rot=rot, miring=round(miring, 3), h=bl(gh), v=bl(gv), k=out)
    with open(tuju + ".tmp", "w", encoding="utf-8") as h:
        json.dump(res, h, ensure_ascii=False)
    os.replace(tuju + ".tmp", tuju)
    return f, hal, len(out), time.time() - t0


def main(daftar, kerja, procs=4):
    os.makedirs(kerja, exist_ok=True)
    job = [(f, h, kerja) for f, h in json.load(open(daftar, encoding="utf-8")) if not os.path.exists(os.path.join(kerja, f"{f[:60]}|{h}.json"))]
    print(len(job), "halaman", flush=True)
    t = time.time()
    # pekerja diganti tiap 25 halaman: memori OpenVINO menumpuk untuk bentuk masukan yang beragam
    with mp.get_context("spawn").Pool(procs, maxtasksperchild=25) as pool:
        for k, (f, h, n, d) in enumerate(pool.imap_unordered(proses, job, chunksize=1), 1):
            if k % 50 == 0 or k == len(job):
                print(f"{k}/{len(job)} {time.time() - t:.0f} dtk", flush=True)
    print("selesai", round(time.time() - t), flush=True)


def gabung(kerja, keluar):
    """Satu berkas per PDF; halaman yang tidak ada di folder kerja dipertahankan dari berkas lama."""
    os.makedirs(keluar, exist_ok=True)
    nama = {f[:60]: f for f in os.listdir(ASLI)}
    per = {}
    for g in os.listdir(kerja):
        if g.endswith(".json"):
            f, h = g[:-5].rsplit("|", 1)
            per.setdefault(nama[f], {})[h] = json.load(open(os.path.join(kerja, g), encoding="utf-8"))
    for f, d in per.items():
        p = os.path.join(keluar, f + ".json.gz")
        lama = json.load(gzip.open(p, "rt", encoding="utf-8")) if os.path.exists(p) else {}
        lama.update(d)
        with gzip.GzipFile(p, "wb", mtime=0) as h:
            h.write(json.dumps({k: lama[k] for k in sorted(lama, key=int)}, ensure_ascii=False, separators=(",", ":")).encode())
    print(len(per), "file,", sum(len(d) for d in per.values()), "halaman")


if __name__ == "__main__":
    if sys.argv[1] == "gabung":
        gabung(sys.argv[2], sys.argv[3])
    else:
        main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
