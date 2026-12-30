"""OCR penuh untuk buku tarif hasil scan atau berlapis teks OCR rusak (bpk_v3/buku_tarif/ocr, 41 file).

Hasilnya salinan PDF berlapis teks baru, ditambah kotak OCR dari mesin kedua untuk pemeriksaan silang angka. Parser
dan dataset v2 TIDAK diubah.

Kenapa salinan PDF: parser beku memakai OCR (ocr_ulang.py) hanya bila halaman sudah punya lapisan teks. Halaman scan
murni ia abaikan (choose_ocr membandingkan dengan teks lama yang kosong). Dengan salinan berlapis teks, parser beku
bisa membacanya tanpa diubah.

Per halaman yang punya gambar besar (>= 30% luas halaman):
- Render 300 dpi abu-abu, lalu Tesseract 5 (ind+eng, psm 6). Hasilnya kata, kotak, dan keyakinan.
- Lapisan teks lama (bila ada) dihapus; gambar scan asli dan garis tetap.
- Kata Tesseract ditulis tak terlihat (render mode 3) di posisinya, diakhiri spasi. Satu baris Tesseract memakai satu
  garis dasar dan satu ukuran huruf, supaya pembaca baris parser menyatukannya. Lebar tiap kata diregangkan agar pas
  dengan kotaknya.
  Sisa garis tabel di tepi kata ("|", "[", "}") dibuang.
- Bila halaman memuat >= 5 angka harga, mesin kedua dijalankan: RapidOCR 200 dpi, sama dengan ocr_ulang.py. Kotaknya
  disimpan untuk memeriksa harga yang dibaca parser.
Halaman tanpa gambar besar (halaman teks asli) disalin apa adanya.

Keluaran:
- <keluar>/pdf/<file>             : salinan PDF berlapis teks;
- <keluar>/kotak/<file>.json.gz   : per halaman, kata Tesseract dan kotak RapidOCR, dalam pt (koordinat PDF).
Pemakaian: python -I pilot/src/ocr_penuh.py <folder_pdf> <folder_keluar> [proses]
"""
import gzip
import json
import multiprocessing as mp
import os
import re
import statistics
import subprocess
import sys
import tempfile
import unicodedata

PRICE = re.compile(r"\d{1,3}(?:[.,]\d{3})+")
TEPI = "|[]{}«»~`^_*•·—–=<>\"'“”‘’"
DPI_T, DPI_R = 300, 200


def bersih(t):
    t = unicodedata.normalize("NFKC", t).strip(TEPI)
    return "".join(ch for ch in t if ch.encode("cp1252", "ignore"))


def tesseract(png):
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    out = subprocess.run(["tesseract", png, "-", "-l", "ind+eng", "--psm", "6", "-c", "preserve_interword_spaces=1", "tsv"],
                         capture_output=True, text=True, env=env).stdout
    words = []
    for ln in out.splitlines()[1:]:
        r = ln.split("\t")
        if len(r) < 12 or r[0] != "5" or not r[11].strip() or float(r[10]) < 0:
            continue
        words.append(dict(baris=(int(r[2]), int(r[3]), int(r[4])), left=int(r[6]), top=int(r[7]), w=int(r[8]), h=int(r[9]),
                          conf=float(r[10]), text=r[11]))
    return words


def proses_file(args):
    src, keluar = args
    nama = os.path.basename(src)
    pdf_out = os.path.join(keluar, "pdf", nama)
    kotak_out = os.path.join(keluar, "kotak", nama + ".json.gz")
    if os.path.exists(pdf_out) and os.path.exists(kotak_out):
        return nama, -1, -1
    import numpy as np
    import pymupdf
    rapid = None
    doc = pymupdf.open(src)
    simpan, n_ocr, n_rapid = {}, 0, 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, page in enumerate(doc):
            r = page.rect
            area = r.width * r.height
            if not any((b["bbox"][2] - b["bbox"][0]) * (b["bbox"][3] - b["bbox"][1]) >= 0.3 * area for b in page.get_image_info()):
                continue
            n_ocr += 1
            z = min(DPI_T / 72, 5000 / max(r.width, r.height))        # halaman berukuran salah: batasi 5.000 px
            pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), colorspace=pymupdf.csGRAY)
            png = os.path.join(tmp, "h.png")
            pix.save(png)
            words = tesseract(png)
            for w in words:
                w["x0"], w["x1"] = w["left"] / z, (w["left"] + w["w"]) / z
                w["t"], w["b"] = w["top"] / z, (w["top"] + w["h"]) / z
            # mesin kedua untuk halaman berharga (render sebelum lapisan lama dihapus)
            rboxes = None
            if len(PRICE.findall(" ".join(w["text"] for w in words))) >= 5:
                if rapid is None:
                    from rapidocr_onnxruntime import RapidOCR
                    rapid = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
                z2 = min(DPI_R / 72, 3500 / max(r.width, r.height))
                p2 = page.get_pixmap(matrix=pymupdf.Matrix(z2, z2))
                img = np.frombuffer(p2.samples, dtype=np.uint8).reshape(p2.height, p2.width, p2.n)[:, :, :3]
                bx, _ = rapid(img)
                rboxes = [[t, round(float(sc), 3), min(p[0] for p in b) / z2, max(p[0] for p in b) / z2,
                           min(p[1] for p in b) / z2, max(p[1] for p in b) / z2] for b, t, sc in (bx or [])]
                n_rapid += 1
            # lapisan teks lama dihapus; gambar dan garis dipertahankan
            page.add_redact_annot(r)
            page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE, graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                                  text=pymupdf.PDF_REDACT_TEXT_REMOVE)
            # tulis kata Tesseract per baris dengan satu garis dasar
            per = {}
            for w in words:
                per.setdefault(w["baris"], []).append(w)
            for ws in per.values():
                top, bot = min(w["t"] for w in ws), max(w["b"] for w in ws)
                h = statistics.median(w["b"] - w["t"] for w in ws)
                fs = max(3.0, min(40.0, 0.8 * h))
                base = bot - 0.15 * fs
                for w in ws:
                    t = bersih(w["text"])
                    if not t:
                        continue
                    tw = pymupdf.get_text_length(t, fontname="helv", fontsize=fs)
                    if tw <= 0:
                        continue
                    sx = max(0.3, min(4.0, (w["x1"] - w["x0"]) / tw))
                    pt = pymupdf.Point(w["x0"], base)
                    # spasi di akhir kata: pembaca teks memisah kata dengan spasi, bukan hanya dengan jarak
                    page.insert_text(pt, t + " ", fontsize=fs, fontname="helv", render_mode=3,
                                     morph=(pt, pymupdf.Matrix(sx, 0, 0, 1, 0, 0)))
            simpan[i + 1] = dict(tess=[[w["text"], w["conf"], round(w["x0"], 2), round(w["x1"], 2), round(w["t"], 2),
                                        round(w["b"], 2), list(w["baris"])] for w in words], rapid=rboxes)
    os.makedirs(os.path.dirname(pdf_out), exist_ok=True)
    os.makedirs(os.path.dirname(kotak_out), exist_ok=True)
    doc.save(pdf_out, garbage=3, deflate=True)
    with gzip.open(kotak_out, "wt", encoding="utf-8") as h:
        json.dump(simpan, h)
    return nama, n_ocr, n_rapid


def main(folder, keluar, procs=4):
    files = sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".pdf"))
    files.sort(key=lambda p: -os.path.getsize(p))       # file besar dulu supaya proses seimbang
    tot = [0, 0]
    with mp.Pool(procs) as pool:
        for k, (nama, n, nr) in enumerate(pool.imap_unordered(proses_file, [(f, keluar) for f in files]), 1):
            tot[0] += max(n, 0)
            tot[1] += max(nr, 0)
            print(f"  {k}/{len(files)} {nama[:50]}: {n} hal OCR, {nr} hal mesin kedua", flush=True)
    print("selesai", tot, flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4)
