"""Bacaan kedua khusus sel harga: pembacaan dibatasi pada angka, beberapa mesin dan varian gambar digabung peluangnya.

Mesin OCR umum memilih huruf bebas ("2S.0o0", "15:00"), padahal sel di kolom harga pasti berisi angka. Di sini:
- matriks peluang CTC tiap mesin diringkas ke angka 0-9 + pemisah; peluang huruf yang mirip angka (O, o, D -> 0; l, I, | -> 1;
  S -> 5; B -> 8; Z -> 2; G, b -> 6; g, q -> 9) dijumlahkan ke angkanya;
- pencarian berkas (beam search) menghasilkan daftar calon harga berformat benar (kelompok tiga digit) beserta peluangnya;
- skor calon = rata-rata log-peluang dari semua mesin x varian gambar (asli, kontras dikuatkan, dipertajam).
Hasil: [(harga, skor)] urut terbaik, dipakai bersama hitungan komponen + total (verifikasi_struktur.py).
"""
import re

import cv2
import numpy as np

import ppocr as P

MIRIP = {"O": "0", "o": "0", "Q": "0", "D": "0", "U": "0", "u": "0", "C": "0", "c": "0", "l": "1", "I": "1", "|": "1", "i": "1", "!": "1", "]": "1", "[": "1", "J": "1",
         "S": "5", "s": "5", "$": "5", "B": "8", "Z": "2", "z": "2", "G": "6", "b": "6", "g": "9", "q": "9", "T": "7", "A": "4", "é": "6", "à": "0", "ó": "0", "ô": "0"}
PEMISAH = ".,:;'· `’"


class PembacaAngka:
    def __init__(self, mesin=("PP-OCRv6_medium_rec_onnx", "PP-OCRv6_small_rec_onnx", "latin_PP-OCRv5_mobile_rec_onnx")):
        self.m = []
        for n in mesin:
            b = P.Baca(n, threads=1, latin_saja=False)
            kel = [[] for _ in range(12)]                # 0-9, 10 = pemisah, 11 = kosong (blank)
            for i, c in enumerate(b.huruf):
                if i == 0:
                    kel[11].append(0)
                elif c.isdigit() and len(c) == 1 and c in "0123456789":
                    kel[int(c)].append(i)
                elif c in MIRIP:
                    kel[int(MIRIP[c])].append(i)
                elif c in PEMISAH and c:
                    kel[10].append(i)
            self.m.append((b, [np.array(k) for k in kel], [1.0 if j > 9 else None for j in range(12)]))

    @staticmethod
    def varian(im):
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) if im.ndim == 3 else im
        a = np.percentile(g, 1), np.percentile(g, 85)
        k = np.clip((g.astype(np.float32) - a[0]) / max(a[1] - a[0], 12) * 255, 0, 255).astype(np.uint8)
        h = max(1, im.shape[0])
        bl = cv2.GaussianBlur(k, (0, 0), max(0.8, h / 24))
        t = np.clip(k.astype(np.float32) * 1.9 - bl * 0.9, 0, 255).astype(np.uint8)
        return [im if im.ndim == 3 else cv2.cvtColor(im, cv2.COLOR_GRAY2BGR), cv2.cvtColor(k, cv2.COLOR_GRAY2BGR), cv2.cvtColor(t, cv2.COLOR_GRAY2BGR)]

    def matriks(self, ims):
        """-> per gambar, daftar matriks log-peluang (T x 12) dari semua mesin dan varian."""
        V = [self.varian(im) for im in ims]
        out = [[] for _ in ims]
        for b, kel, _ in self.m:
            for v in range(3):
                X = [b._siap(x[v]) for x in V]
                urut = sorted(range(len(X)), key=lambda i: X[i].shape[1])
                for s in range(0, len(urut), 24):
                    idx = urut[s:s + 24]
                    W = int(np.ceil(max(160, max(X[i].shape[1] for i in idx)) / 64) * 64)
                    Z = np.zeros((len(idx), 3, 48, W), np.float32)
                    for k, i in enumerate(idx):
                        Z[k, :, :, :X[i].shape[1]] = X[i].transpose(2, 0, 1)
                    Q = b.f(Z)
                    for k, i in enumerate(idx):
                        T = max(1, int(np.ceil(Q.shape[1] * min(1.0, (X[i].shape[1] + 8) / W))))
                        q = Q[k, :T]
                        R = np.stack([q[:, c].sum(1) if len(c) else np.zeros(T, np.float32) for c in kel], 1)
                        out[i].append(np.log(np.maximum(R, 1e-5)))
        return out

    @staticmethod
    def calon(L, lebar=10):
        """Beam search CTC pada matriks (T x 12) -> {teks angka+pemisah: log-peluang}."""
        B = {(): (0.0, -np.inf)}                # prefiks -> (log p akhir blank, log p akhir bukan blank)
        la = np.logaddexp
        for t in range(L.shape[0]):
            lt = L[t]
            N = {}
            aktif = [c for c in range(11) if lt[c] > -6.0]
            if not aktif:                       # langkah kosong: semua prefiks tetap
                B = {pr: (la(pb, pn) + lt[11], -np.inf) for pr, (pb, pn) in B.items()}
                continue
            for pr, (pb, pn) in B.items():
                a = N.get(pr, (-np.inf, -np.inf))
                N[pr] = (la(a[0], la(pb, pn) + lt[11]), a[1])
                for c in aktif:
                    if pr and pr[-1] == c:
                        a = N.get(pr, (-np.inf, -np.inf))
                        N[pr] = (a[0], la(a[1], pn + lt[c]))
                        if c != 10:
                            q = pr + (c,)
                            a = N.get(q, (-np.inf, -np.inf))
                            N[q] = (a[0], la(a[1], pb + lt[c]))
                    else:
                        q = pr + (c,)
                        a = N.get(q, (-np.inf, -np.inf))
                        N[q] = (a[0], la(a[1], la(pb, pn) + lt[c]))
            B = dict(sorted(N.items(), key=lambda kv: -la(*kv[1]))[:lebar])
        return {"".join("." if c == 10 else str(c) for c in k): float(la(*v)) for k, v in B.items()}

    def baca(self, ims):
        """-> per gambar [(harga int, skor rata-rata log-peluang, jumlah bacaan yang menempatkannya teratas)] urut terbaik."""
        M = self.matriks(ims)
        hasil = []
        for mats in M:
            semua, atas = {}, {}
            for L in mats:
                c = {}
                for t, s in self.calon(L).items():
                    t = t.strip(".")
                    t = re.sub(r"\.00$", "", t) if re.fullmatch(r"\d{1,3}(?:\.\d{3})+\.00", t) else t
                    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+|\d{4,8}", t) and not t.startswith("0"):
                        h = int(t.replace(".", ""))
                        c[h] = np.logaddexp(c.get(h, -np.inf), s)
                if c:
                    b = max(c, key=c.get)
                    atas[b] = atas.get(b, 0) + 1
                semua_h = c
                for h, s in semua_h.items():
                    semua.setdefault(h, []).append(s)
            n = len(mats)
            sk = [(h, (sum(max(s, -14.0) for s in v) + -14.0 * (n - len(v))) / n, atas.get(h, 0)) for h, v in semua.items()]
            hasil.append(sorted(sk, key=lambda a: -a[1])[:8])
        return hasil
