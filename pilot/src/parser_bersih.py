"""Jalankan parser beku (to_standard.extract_doc) pada baris bersih hasil struktur tabel, tanpa mengubah parser.

Parser hanya dipakai untuk NAMA, kategori, dan konteks kelas dari judul. Harga tidak pernah lewat parser: di tempat harga
ditulis nomor identitas unik (1.000.001, 1.000.002, ...), sehingga tiap baris keluaran pasti kembali ke baris asalnya.
Baris data selalu ditulis "<nomor>. <nama> : <identitas>"; judul ditulis lebih ke kiri supaya tidak dikira lanjutan nama.
"""
import os
import re
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
DASAR = 1_000_000


def _kata(teks, x, y, lebar=3.6):
    out = []
    for w in teks.split():
        out.append(dict(text=w, x0=x, x1=x + lebar * len(w), top=y, bottom=y + 8.0))
        x += lebar * len(w) + 2.5
    return out


class _Hal:
    def __init__(self, baris):
        self.baris, self.images, self.width, self.height = baris, [], 800.0, 20.0 * len(baris) + 100


class _Pdf:
    def __init__(self, pages):
        self.pages = pages

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def jalankan(halaman, dok="x"):
    """halaman = [(nomor halaman asli, [(jenis, teks, id | None)])]; jenis = judul | data | kepala.
    -> {id: dict baris parser}, daftar semua baris parser."""
    import to_standard as TS
    pages, no = [], []
    for hal, baris in halaman:
        out, y = [], 30.0
        for jenis, teks, i in baris:
            teks = re.sub(r"\s+", " ", teks).strip()
            if jenis == "data":
                ws = _kata(teks, 40.0, y) + _kata(":", 460.0, y)
                px = max(500.0, ws[-2]["x1"] + 20 if len(ws) > 1 else 500.0)
                ws[-1]["x0"], ws[-1]["x1"] = px - 12, px - 9
                ws += _kata(f"{DASAR + i:,}".replace(",", "."), px, y)
            else:
                ws = _kata(teks, 5.0, y)
            if ws:
                out.append((" ".join(w["text"] for w in ws), ws))
            y += 16.0
        pages.append(_Hal(out))
        no.append(hal)
    simpan = TS.pdfplumber, TS.page_lines, TS.load_ocr
    try:
        TS.pdfplumber = SimpleNamespace(open=lambda p: _Pdf(pages))
        TS.page_lines = lambda pg: pg.baris
        TS.load_ocr = lambda p: {}
        rows = TS.extract_doc("bersih", dok, start_page=1)
    finally:
        TS.pdfplumber, TS.page_lines, TS.load_ocr = simpan
    per = {}
    for r in rows:
        r["halaman"] = no[r["halaman"] - 1]
        i = int(r["harga"]) - DASAR
        if i > 0:
            per.setdefault(i, r)
    return per, rows
