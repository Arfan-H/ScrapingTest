"""Mesin OCR PP-OCR (PaddlePaddle, ONNX resmi, lisensi Apache-2.0) tanpa paket paddle: deteksi baris teks dan pembacaan.

Model (huggingface.co/PaddlePaddle, diunduh 2027-01-01; tidak disimpan di repo):
  PP-OCRv6_medium_det_onnx       sha256 eb13b44b...  deteksi baris teks
  PP-OCRv6_medium_rec_onnx       sha256 9c09abf0...  pembaca utama (19 juta parameter; teks cetak Inggris 94,1%)
  latin_PP-OCRv5_mobile_rec_onnx sha256 78881130...  pembaca kedua, kosakata huruf Latin, data latih berbeda
  PP-OCRv6_small_rec_onnx        sha256 5435fd74...  pembaca ketiga (penengah)
Folder model: variabel lingkungan PPOCR_DIR (isi: <nama repo>/inference.onnx dan inference.yml).

Dijalankan dengan OpenVINO bila terpasang (bf16 di CPU ber-AMX: 3-4 kali lebih cepat; diuji pada 363 potongan, angka dan
nama sama persis dengan f32), selain itu dengan ONNX Runtime.
"""
import os

import cv2
import numpy as np
import yaml

DIR = os.environ.get("PPOCR_DIR", "/tmp/claude-0/s/988805539483/scratchpad/model_ocr")
_CORE = None


def _sesi(nama, threads, presisi="bf16"):
    """-> fungsi (array masukan) -> array keluaran."""
    f = os.path.join(DIR, nama, "inference.onnx")
    try:
        import openvino as ov
        global _CORE
        if _CORE is None:
            _CORE = ov.Core()
        c = _CORE.compile_model(_CORE.read_model(f), "CPU", {"INFERENCE_PRECISION_HINT": presisi, "INFERENCE_NUM_THREADS": threads,
                                                           "NUM_STREAMS": 1, "ENABLE_CPU_PINNING": False,
                                                           "CPU_RUNTIME_CACHE_CAPACITY": 64})
        return lambda x: c(x)[0].copy()
    except ImportError:
        import onnxruntime as ort
        o = ort.SessionOptions()
        o.intra_op_num_threads, o.inter_op_num_threads, o.log_severity_level = threads, 1, 3
        o.add_session_config_entry("session.intra_op.allow_spinning", "0")
        s = ort.InferenceSession(f, o, providers=["CPUExecutionProvider"])
        inp = s.get_inputs()[0].name
        return lambda x: s.run(None, {inp: x})[0]


class Baca:
    """Pembaca satu baris teks (CTC). baca(list gambar BGR uint8) -> [(teks, skor rata-rata, [[huruf, skor, posisi 0..1]])]."""

    def __init__(self, nama="PP-OCRv6_medium_rec_onnx", threads=1, latin_saja=True, presisi="bf16"):
        self.f = _sesi(nama, threads, presisi)
        cfg = yaml.safe_load(open(os.path.join(DIR, nama, "inference.yml"), encoding="utf-8"))
        huruf = [str(c) for c in cfg["PostProcess"]["character_dict"]]
        self.huruf = ["", *huruf, " "]
        self.izin = None
        if latin_saja:                      # dokumen Indonesia: abaikan aksara lain (Tionghoa, Jepang, Kiril, ...)
            self.izin = np.array([i for i, c in enumerate(self.huruf) if c == "" or
                                  all(ord(x) < 0x250 or x in "–—‘’“”•≤≥±°µ×÷²³½¼¾αβγ" for x in c)])

    @staticmethod
    def _siap(im):
        h, w = im.shape[:2]
        rw = max(8, int(np.ceil(48 * w / max(h, 1))))
        im = cv2.resize(im, (rw, 48), interpolation=cv2.INTER_CUBIC if h < 48 else cv2.INTER_AREA)
        return (im.astype(np.float32) / 255 - 0.5) / 0.5

    def baca(self, ims, lebar_batch=6000):
        """Potongan diurutkan menurut lebar dan dikelompokkan sampai total lebar lebar_batch piksel."""
        if not ims:
            return []
        siap = [self._siap(im if im.ndim == 3 else cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)) for im in ims]
        urut = sorted(range(len(siap)), key=lambda i: siap[i].shape[1])
        hasil, kel = [None] * len(siap), []

        def jalan(idx):
            W = max(160, max(siap[i].shape[1] for i in idx))
            lk = 64 if W <= 640 else 128 if W <= 1280 else 256
            W = int(np.ceil(W / lk) * lk)               # lebar dibulatkan: sedikit bentuk masukan berbeda
            X = np.zeros((len(idx), 3, 48, W), np.float32)
            for k, i in enumerate(idx):
                a = siap[i].transpose(2, 0, 1)
                X[k, :, :, :a.shape[2]] = a
            P = self.f(X)
            if self.izin is not None:
                P = P[:, :, self.izin]
            arg, mx = P.argmax(2), P.max(2)
            if self.izin is not None:
                arg = self.izin[arg]
            T = P.shape[1]
            for k, i in enumerate(idx):
                frac = siap[i].shape[1] / W
                out, prev = [], 0
                for t in range(T):
                    c = int(arg[k, t])
                    if c != 0 and c != prev and c < len(self.huruf):
                        out.append([self.huruf[c], float(mx[k, t]), min(1.0, (t + 0.5) / T / frac)])
                    prev = c
                hasil[i] = ("".join(o[0] for o in out), float(np.mean([o[1] for o in out])) if out else 0.0, out)
        for i in urut:
            w = max(160, siap[i].shape[1])
            if kel and w * (len(kel) + 1) > lebar_batch:
                jalan(kel)
                kel = []
            kel.append(i)
        if kel:
            jalan(kel)
        return hasil


class Deteksi:
    """Deteksi baris teks (DB). kotak(gambar BGR) -> [(4 titik float, skor)] urut atas ke bawah."""

    def __init__(self, nama="PP-OCRv6_medium_det_onnx", threads=1, thresh=0.2, box_thresh=0.45, unclip=1.4, presisi="bf16"):
        self.f = _sesi(nama, threads, presisi)
        self.th, self.bth, self.un = thresh, box_thresh, unclip

    def peta(self, im, sisi_maks=2500):
        h, w = im.shape[:2]
        r = min(1.0, sisi_maks / max(h, w)) if sisi_maks else 1.0
        nh, nw = max(32, int(round(h * r / 32)) * 32), max(32, int(round(w * r / 32)) * 32)
        x = cv2.resize(im, (nw, nh), interpolation=cv2.INTER_AREA if r < 1 else cv2.INTER_LINEAR).astype(np.float32) / 255
        x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
        return self.f(x.transpose(2, 0, 1)[None])[0, 0], w / nw, h / nh

    def kotak(self, im, sisi_maks=2500):
        p, fx, fy = self.peta(im, sisi_maks)
        m = (p > self.th).astype(np.uint8)
        cs, _ = cv2.findContours(m, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        out = []
        for c in cs[:8000]:
            if len(c) < 4:
                continue
            (cx, cy), (bw, bh), ang = cv2.minAreaRect(c)
            if min(bw, bh) < 2:
                continue
            x, y, w, h = cv2.boundingRect(c)
            mk = np.zeros((h, w), np.uint8)
            cv2.fillPoly(mk, [c - [x, y]], 1)
            sk = float(cv2.mean(p[y:y + h, x:x + w], mk)[0])
            if sk < self.bth:
                continue
            d = bw * bh * self.un / (2 * (bw + bh))
            q = cv2.boxPoints(((cx, cy), (bw + 2 * d, bh + 2 * d), ang)) * [fx, fy]
            s, df = q.sum(1), np.diff(q, axis=1)[:, 0]
            q = np.array([q[s.argmin()], q[df.argmin()], q[s.argmax()], q[df.argmax()]], np.float32)   # kiri-atas, searah jarum jam
            out.append((q, sk))
        out.sort(key=lambda t: (t[0][:, 1].mean(), t[0][:, 0].mean()))
        return out


def potong(im, q):
    """Potongan gambar lurus dari kotak 4 titik."""
    w = int(round(max(np.linalg.norm(q[0] - q[1]), np.linalg.norm(q[2] - q[3]))))
    h = int(round(max(np.linalg.norm(q[0] - q[3]), np.linalg.norm(q[1] - q[2]))))
    w, h = max(w, 2), max(h, 2)
    M = cv2.getPerspectiveTransform(q.astype(np.float32), np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32))
    return cv2.warpPerspective(im, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
