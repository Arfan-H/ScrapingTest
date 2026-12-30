"""Baca ulang dan perbaikan berbukti untuk baris OCR yang rusak (dipakai bangun_tambahan_ocr.py).

Untuk tiap baris tarif hasil OCR, pita barisnya di halaman scan dicari. Pita itu adalah baris Tesseract yang memuat
harga tersimpan dan paling mirip dengan teks baris parser. Lalu:

1. Baris bertumpuk (untuk SEMUA baris). Bila mesin kedua (RapidOCR) melihat dua angka yang bertumpuk horizontal di
   pita itu, dua baris tabel terbaca sebagai satu, dan nama atau harga bisa tertukar antar-baris (contoh: "Fundusecopi"
   mendapat harga "Tonometri"). Baris seperti ini ditandai.
2. Bacaan ulang, hanya untuk baris yang hargannya belum terverifikasi atau mungkin komponen.
   - Pita dipotong dengan ruang 30 pt di atas dan bawahnya, dibaca lagi pada 300 dpi dengan Tesseract dan RapidOCR, dan
     hanya teks yang melintasi garis tengah pita yang diambil.
   - Angka dirapikan dulu: "1:241.520" dibaca 1.241.520.
   - Bila harga tersimpan muncul di bacaan ulang RapidOCR (mesin lain dari Tesseract yang membaca harga itu pertama kali),
     statusnya bacaan_ulang_sepakat. Tesseract yang membaca ulang dirinya sendiri tidak dihitung.
3. Perbaikan harga, hanya dengan bukti jumlah. Bila salah satu bacaan memuat >= 2 angka yang berjumlah PERSIS sama dengan
   angka terakhir di pita itu, angka terakhir itu adalah total.
   - Harga tersimpan yang berbeda diganti total itu, dan harga awal disimpan di harga_ocr_awal. Contoh: "Siswa SMK 28.000
     22.000 50.000" yang terbaca 2.200 menjadi 50.000.
   - Bila total itu sudah tercatat sebagai baris lain dari pita yang sama, baris ini hanya komponen dan ditandai
     komponen_ganda.
4. Perbaikan nama. Kandidatnya nama Tesseract, teks RapidOCR di pita sebelum angka pertama, dan bacaan ulang.
   - Dipilih yang kata-katanya paling banyak dikenal kosakata tarif. Kandidat lain hanya dipakai bila jelas lebih baik
     (>= 0,5 dan lebih tinggi >= 0,2).
   - Nama awal disimpan di nama_ocr_awal.
5. Bacaan ketiga untuk SEMUA baris (fungsi konfirmasi): konfirmasi harga dan nama oleh mesin lain, perbaikan nama rusak
   yang dibaca sama persis oleh dua mesin, dan koreksi ejaan hati-hati.
Hasil bacaan ulang disimpan di cache (pilot/out/bpk_ocr/baca_ulang_v2.json.gz) supaya bisa diulang tanpa OCR lagi.
"""
import gzip
import json
import multiprocessing as mp
import os
import re
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
OCR_DIR = os.path.join(ROOT, "pilot", "out", "bpk", "ocr_penuh")
CACHE = os.path.join(ROOT, "pilot", "out", "bpk_ocr", "baca_ulang_v2.json.gz")


def rapikan(t):
    """Rapikan angka OCR: titik dua/titik koma di antara angka -> titik ("1:241.520" -> "1.241.520")."""
    return re.sub(r"(?<=\d)[:;](?=\d)", ".", str(t))


def nums(t):
    from turunkan_komponen import angka
    t = rapikan(t)
    out = angka(t)
    for v in angka(t, True):
        if v not in out:
            out.append(v)
    return out


def total_jumlah(seq):
    """Total bila bacaan berisi tepat satu kelompok "komponen.. = total" dan total itu angka terakhir; selain itu None.
    Tabel berkolom kelas (banyak angka, beberapa kelompok jumlah) tidak dipakai."""
    if len(seq) > 6:
        return None
    hits = [j for j in range(2, len(seq)) for k in range(min(5, j), 1, -1)
            if sum(seq[j - k:j]) == seq[j] and all(x > 0 for x in seq[j - k:j])]
    return seq[-1] if hits and set(hits) == {len(seq) - 1} else None


def nama_sebelum_angka(t):
    t = rapikan(t)
    m = re.search(r"(?:Rp\.?\s*)?\d{1,3}(?:[.,]\d{3})+|\d{4,}", t)
    s = t[:m.start()] if m else t
    s = re.sub(r"^\s*(?:\d{1,3}|[a-zA-Z])[.)]?\s+", "", s)
    return re.sub(r"\s+", " ", s).strip(" .,:;-|()[]")


CACHE_V1 = os.path.join(ROOT, "pilot", "out", "bpk_ocr", "baca_ulang.json.gz")


def _baca_v1(args):
    """Bacaan ulang VERSI PERTAMA (tidak dipanggil lagi; hasilnya dibekukan di baca_ulang.json.gz untuk 2.191 pita dan
    dipakai sebagai bacaan tambahan): pita +-3 pt, Tesseract psm 7 400 dpi, RapidOCR 3x pada potongan tipis yang sama."""
    f, hal, top, bot = args
    import numpy as np
    import pymupdf
    page = pymupdf.open(os.path.join(OCR_DIR, "pdf", f))[int(hal) - 1]
    clip = pymupdf.Rect(0, max(0, top - 3), page.rect.width, min(page.rect.height, bot + 3))
    z = 400 / 72
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip, colorspace=pymupdf.csGRAY)
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "p.png")
        pix.save(png)
        env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
        tess = subprocess.run(["tesseract", png, "-", "-l", "ind+eng", "--psm", "7"], capture_output=True, text=True,
                              env=env).stdout.strip()
    p2 = page.get_pixmap(matrix=pymupdf.Matrix(3, 3), clip=clip)
    img = np.frombuffer(p2.samples, dtype=np.uint8).reshape(p2.height, p2.width, p2.n)[:, :, :3]
    bx, _ = _rapid()(img)
    rapid = " ".join(t for _, t, _ in sorted(bx or [], key=lambda b: min(p[0] for p in b[0])))
    return f"{f}|{hal}|{top:.1f}|{bot:.1f}", dict(tess=tess, rapid=rapid)


def _rapid():
    global _R
    if "_R" not in globals():
        from rapidocr_onnxruntime import RapidOCR
        _R = RapidOCR(intra_op_num_threads=1, inter_op_num_threads=1)
    return _R


def _rapid_pita(page, top, bot):
    """RapidOCR 300 dpi pada potongan pita dengan ruang 60 pt di atas dan bawah. Potongan dipecah per ubin 1.600 px yang
    bertumpang 600 px: detektor RapidOCR tidak menemukan teks apa pun pada potongan yang sangat lebar dan pendek (2.592 x
    311 px). Hanya kotak yang melintasi garis tengah pita yang diambil; kotak ganda dari ubin bertumpang dibuang (yang
    teksnya lebih panjang dipertahankan). -> (teks, [[x0, x1, teks], ...] dalam pt)"""
    import numpy as np
    import pymupdf
    clip = pymupdf.Rect(0, max(0, top - 60), page.rect.width, min(page.rect.height, bot + 60))
    z = 300 / 72
    pusat = ((top + bot) / 2 - clip.y0) * z
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
    W, UBIN, LANGKAH = img.shape[1], 1600, 1000
    seb = []
    for x0 in ([0] if W <= UBIN else range(0, W - (UBIN - LANGKAH), LANGKAH)):
        bx, _ = _rapid()(np.ascontiguousarray(img[:, x0:x0 + UBIN]))
        for b, t, _s in (bx or []):
            if min(q[1] for q in b) <= pusat <= max(q[1] for q in b):
                seb.append([min(q[0] for q in b) + x0, max(q[0] for q in b) + x0, t])
    out = []
    for a in sorted(seb, key=lambda a: a[0]):
        k = next((i for i, o in enumerate(out) if min(a[1], o[1]) - max(a[0], o[0]) > 0.5 * min(a[1] - a[0], o[1] - o[0])), None)
        if k is None:
            out.append(a)
        elif len(a[2]) > len(out[k][2]):
            out[k] = a
    out.sort(key=lambda a: a[0])
    return " ".join(a[2] for a in out), [[round(a[0] / z, 1), round(a[1] / z, 1), a[2]] for a in out]


def _baca(args):
    """Bacaan ulang satu pita: (file, halaman, top, bottom) -> dict(tess, rapid, rapid_kotak, rv=2).
    Tesseract: potongan dengan ruang 30 pt, 300 dpi, psm 6, hanya kata yang melintasi garis tengah pita.
    RapidOCR: _rapid_pita (300 dpi, ruang 60 pt, berubin)."""
    f, hal, top, bot = args
    import pymupdf
    page = pymupdf.open(os.path.join(OCR_DIR, "pdf", f))[int(hal) - 1]
    clip = pymupdf.Rect(0, max(0, top - 30), page.rect.width, min(page.rect.height, bot + 30))
    z = 300 / 72
    pusat = ((top + bot) / 2 - clip.y0) * z
    pix = page.get_pixmap(matrix=pymupdf.Matrix(z, z), clip=clip, colorspace=pymupdf.csGRAY)
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "p.png")
        pix.save(png)
        env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
        out = subprocess.run(["tesseract", png, "-", "-l", "ind+eng", "--psm", "6", "tsv"], capture_output=True, text=True,
                             env=env).stdout
    kata = []
    for ln in out.splitlines()[1:]:
        r = ln.split("\t")
        if len(r) >= 12 and r[0] == "5" and r[11].strip() and int(r[7]) <= pusat <= int(r[7]) + int(r[9]):
            kata.append((int(r[6]), r[11]))
    rapid, kotak = _rapid_pita(page, top, bot)
    return f"{f}|{hal}|{top:.1f}|{bot:.1f}", dict(tess=" ".join(t for _, t in sorted(kata)), rapid=rapid, rapid_kotak=kotak, rv=2)


def _baca_rapid(args):
    """Hanya bagian RapidOCR (untuk pita yang bacaan Tesseract-nya sudah ada di cache)."""
    f, hal, top, bot = args
    import pymupdf
    page = pymupdf.open(os.path.join(OCR_DIR, "pdf", f))[int(hal) - 1]
    rapid, kotak = _rapid_pita(page, top, bot)
    return f"{f}|{hal}|{top:.1f}|{bot:.1f}", dict(rapid=rapid, rapid_kotak=kotak, rv=2)


def _isi_cache(cache, pita, label):
    """Pastikan tiap pita (file, hal, top, bot) punya bacaan ulang versi 2 di cache; simpan cache berkala."""
    penuh, rapid_saja = {}, {}
    for a in pita:
        key = f"{a[0]}|{a[1]}|{a[2]:.1f}|{a[3]:.1f}"
        if key not in cache:
            penuh[key] = a
        elif cache[key].get("rv") != 2:
            rapid_saja[key] = a
    for fn, jobs in ((_baca, penuh), (_baca_rapid, rapid_saja)):
        if not jobs:
            continue
        with mp.Pool(4) as pool:
            for k, (key, res) in enumerate(pool.imap_unordered(fn, list(jobs.values()), chunksize=8), 1):
                cache.setdefault(key, {}).update(res)
                if k % 500 == 0 or k == len(jobs):
                    print(f"  {label}: {k}/{len(jobs)}", flush=True)
                    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
                    with gzip.open(CACHE, "wt", encoding="utf-8") as h:
                        json.dump(cache, h)


def perbaiki(T, kos, pita_of):
    """T: tabel tarif tambahan (setelah verifikasi). pita_of(r) -> (teks_tess, top, bot, kotak_rapid_sejajar) | None.
    Mengubah T di tempat: verifikasi_ocr, harga, nama_asli; menambah harga_ocr_awal, nama_ocr_awal, catatan_baca_ulang."""
    import pandas as pd

    def mutu(n):
        w = [x for x in re.findall(r"[a-z]+", str(n).lower()) if len(x) >= 3]
        return sum(x in kos for x in w) / len(w) if w else 0.0

    cache = json.load(gzip.open(CACHE, "rt", encoding="utf-8")) if os.path.exists(CACHE) else {}
    from turunkan_komponen import angka
    pita = [pita_of(r) for r in T.itertuples()]

    def bukan_terakhir(r):
        n = angka(str(r.baris_mentah))
        return (r.kelas == "Non-kelas" and r.komponen == "total" and pd.notna(r.harga) and int(r.harga) in n
                and n[-1] != int(r.harga) and max(n) > int(r.harga))
    perlu = [v in ("belum_terverifikasi", "angka_lain_di_kanan") or bukan_terakhir(r)
             for v, r in zip(T.verifikasi_ocr, T.itertuples())]
    _isi_cache(cache, {(r.file, int(r.halaman), p[1], p[2]) for i, (r, p) in enumerate(zip(T.itertuples(), pita)) if p and perlu[i]},
               "bacaan ulang")
    lama = json.load(gzip.open(CACHE_V1, "rt", encoding="utf-8")) if os.path.exists(CACHE_V1) else {}

    T["harga_ocr_awal"] = T.harga
    T["nama_ocr_awal"] = T.nama_asli
    catat = [[] for _ in range(len(T))]
    ver = T.verifikasi_ocr.to_list()
    harga = T.harga.to_list()
    nama = T.nama_asli.astype(object).to_list()
    total_per_pita = {}
    for i, (r, p) in enumerate(zip(T.itertuples(), pita)):
        if p:
            total_per_pita.setdefault((r.file, int(r.halaman), round(p[1], 1)), set()).add(int(r.harga))
    for i, (r, p) in enumerate(zip(T.itertuples(), pita)):
        if not p:
            continue
        teks, top, bot, rap = p
        # 1. baris bertumpuk: dua angka RapidOCR bertumpuk horizontal di pita yang sama. Hanya ditandai bila di kolom
        # harga tersimpan, angka yang paling dekat (vertikal) ke baris ini BUKAN harga tersimpan (nama/harga tertukar).
        h0 = int(r.harga) if pd.notna(r.harga) else None
        pusat = (top + bot) / 2
        angka_box = [b for b in rap if nums(b[0])]
        tumpuk = False
        for a in [b for b in angka_box if h0 in nums(b[0])] or angka_box:
            kol = [b for b in angka_box if min(a[3], b[3]) - max(a[2], b[2]) > 0.5 * min(a[3] - a[2], b[3] - b[2])]
            if len(kol) >= 2:
                dekat = min(kol, key=lambda b: abs((b[4] + b[5]) / 2 - pusat))
                tumpuk = h0 is None or h0 not in nums(dekat[0])
                break
        if tumpuk:
            catat[i].append("dua baris tabel terbaca bertumpuk")
        pita_tumpuk = any(min(a[3], b[3]) - max(a[2], b[2]) > 0.5 * min(a[3] - a[2], b[3] - b[2])
                          for k, a in enumerate(angka_box) for b in angka_box[k + 1:])
        # bacaan RapidOCR untuk baris ini saja: kotak yang pusat vertikalnya dekat pusat baris Tesseract
        sebaris = [b for b in rap if abs((b[4] + b[5]) / 2 - pusat) <= 0.35 * max(bot - top, 1)]
        rapid200 = " ".join(b[0] for b in sorted(sebaris if pita_tumpuk else rap, key=lambda b: b[2]))
        key = f"{r.file}|{int(r.halaman)}|{top:.1f}|{bot:.1f}"
        # bacaan ulang: Tesseract (v2 300 dpi psm 6; v1 400 dpi psm 7) dan RapidOCR (v2 300 dpi berubin; v1 potongan tipis)
        tess_ulang = [c[key]["tess"] for c in (cache, lama) if key in c]
        rapid_ulang = [c[key]["rapid"] for c in (cache, lama) if key in c]
        bacaan = [rapid200] + tess_ulang + rapid_ulang
        h = int(r.harga) if pd.notna(r.harga) else None
        # 2-3. harga
        if perlu[i] and h is not None:
            # Tesseract yang membaca ulang dirinya sendiri bisa mengulang salah baca yang sama (60.000 -> 60.002):
            # konfirmasi harus dari mesin lain (RapidOCR)
            if ver[i] == "belum_terverifikasi" and any(h in nums(x) for x in rapid_ulang) and not tumpuk:
                ver[i] = "bacaan_ulang_sepakat"
            tot = [t for t in (total_jumlah(nums(b)) for b in bacaan) if t] if r.kelas == "Non-kelas" else []
            if tot and not tumpuk:
                t = max(set(tot), key=tot.count)
                if t != h:
                    if t in total_per_pita.get((r.file, int(r.halaman), round(top, 1)), set()):
                        ver[i] = "komponen_ganda"
                        catat[i].append(f"komponen dari baris yang totalnya ({t:,}) sudah tercatat".replace(",", "."))
                    else:
                        harga[i], ver[i] = t, "diperbaiki_jumlah_cocok"
                        catat[i].append(f"harga dibetulkan {h:,} -> {t:,} (komponen berjumlah persis total)".replace(",", "."))
                elif ver[i] in ("angka_lain_di_kanan", "belum_terverifikasi"):
                    ver[i] = "jumlah_cocok"
        # harga dibetulkan bila RapidOCR (200 dpi atau bacaan ulang) DAN Tesseract yang membaca ulang sama-sama membaca
        # tepat satu angka yang sama t, dan tidak ada bacaan ulang yang membaca harga tersimpan sebagai satu-satunya angka
        if (perlu[i] and ver[i] == "belum_terverifikasi" and h is not None and not tumpuk and not pita_tumpuk
                and r.kelas == "Non-kelas" and tess_ulang and len(nums(r.baris_mentah)) <= 1):
            tunggal = lambda xs: {nums(x)[0] for x in xs if len(nums(x)) == 1}
            calon = (tunggal([rapid200] + rapid_ulang) & tunggal(tess_ulang)) - {h}
            if len(calon) == 1 and h not in tunggal(tess_ulang + rapid_ulang):
                t = calon.pop()
                harga[i], ver[i] = t, "diperbaiki_dua_bacaan"
                catat[i].append(f"harga dibetulkan {h:,} -> {t:,} (RapidOCR dan bacaan ulang Tesseract sepakat)".replace(",", "."))
        if h is not None and not tumpuk:
            for bc in [r.baris_mentah] + bacaan:
                n = nums(bc)
                if len(n) >= 3 and n[0] == sum(n[1:]) and h != n[0] and h in n[1:]:
                    catat[i].append(f"total di depan ({n[0]:,}); harga tersimpan mungkin komponen".replace(",", "."))
                    break
        # 4. nama
        # nama: hanya dari kotak RapidOCR yang sebaris dengan baris ini; potongan pita (bisa memuat baris tetangga) hanya
        # dipakai bila RapidOCR tidak memberi nama dan pita tidak bertumpuk
        kand = [nama_sebelum_angka(" ".join(b[0] for b in sorted(sebaris, key=lambda b: b[2])))]
        if not kand[0] and not pita_tumpuk:
            kand = [nama_sebelum_angka(b) for b in tess_ulang + rapid_ulang]
        best = max(kand, key=mutu) if kand else ""
        if best and mutu(best) >= 0.5 and mutu(best) >= mutu(nama[i]) + 0.2 and not tumpuk:
            catat[i].append(f'nama dibetulkan dari bacaan lain: "{nama[i]}" -> "{best}"')
            nama[i] = best
    T["verifikasi_ocr"] = ver
    T["harga"] = harga
    T["nama_asli"] = nama
    T["catatan_baca_ulang"] = ["; ".join(c) if c else None for c in catat]
    return T


def _kata(x):
    """Kata-kata huruf (>= 2 huruf, huruf kecil) sebagai urutan: pembanding nama yang mengabaikan tanda baca, angka, kapital."""
    return re.findall(r"[a-z]{2,}", str(x).lower())


def _mirip(a, b):
    import difflib
    a = re.sub(r"[^a-z0-9 ]", " ", str(a).lower())
    b = re.sub(r"[^a-z0-9 ]", " ", str(b).lower())
    a, b = " ".join(a.split()), " ".join(b.split())
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0.0


def koreksi_ejaan(nama, kos, kos_per_len):
    """Koreksi ejaan hati-hati: kata >= 5 huruf yang tak dikenal diganti kata kosakata tarif bila ada TEPAT SATU kandidat
    dengan jarak sunting 1 (atau 2 untuk kata >= 8 huruf). -> (nama baru, jumlah kata diganti)."""
    def jarak(a, b, batas):
        if abs(len(a) - len(b)) > batas:
            return batas + 1
        prev = list(range(len(b) + 1))
        for i, ca in enumerate(a, 1):
            cur = [i] + [0] * len(b)
            for j, cb in enumerate(b, 1):
                cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
            if min(cur) > batas:
                return batas + 1
            prev = cur
        return prev[-1]
    n_ganti = 0

    def ganti(m):
        nonlocal n_ganti
        w = m.group(0)
        lw = w.lower()
        if len(lw) < 5 or lw in kos:
            return w
        batas = 2 if len(lw) >= 8 else 1
        kand = {k for L in range(len(lw) - batas, len(lw) + batas + 1) for k in kos_per_len.get(L, ()) if jarak(lw, k, batas) <= batas}
        if len(kand) != 1:
            return w
        n_ganti += 1
        k = kand.pop()
        return k.upper() if w.isupper() else k.capitalize() if w[:1].isupper() else k
    return re.sub(r"[A-Za-z]+", ganti, str(nama)), n_ganti


def konfirmasi(T, kos, pita_of):
    """Bacaan ketiga untuk SEMUA baris: pita dibaca ulang 300 dpi dengan ruang 30 pt (Tesseract + RapidOCR, hanya teks yang
    melintasi garis tengah pita). Menambah kolom konfirmasi_harga (ya / konflik / tak_terbaca / -) dan konfirmasi_nama
    (ya / mirip / tak_terbaca / -). Konfirmasi hanya positif: tak terbaca BUKAN bukti salah. Lalu nama yang masih rusak
    dibetulkan bila dua mesin membacanya sama persis, atau dengan koreksi ejaan hati-hati (nama_ocr_awal menyimpan nama asli
    OCR)."""
    import pandas as pd
    cache = json.load(gzip.open(CACHE, "rt", encoding="utf-8")) if os.path.exists(CACHE) else {}
    pita = [pita_of(r) for r in T.assign(harga=T.harga_ocr_awal).itertuples()]
    _isi_cache(cache, {(r.file, int(r.halaman), p[1], p[2]) for r, p in zip(T.itertuples(), pita) if p}, "bacaan ketiga")

    def mutu(n):
        w = [x for x in re.findall(r"[a-z]+", str(n).lower()) if len(x) >= 3]
        return sum(x in kos for x in w) / len(w) if w else 0.0
    kos_per_len = {}
    for k in kos:
        if k.isalpha():
            kos_per_len.setdefault(len(k), set()).add(k)
    kh, kn, nama, catat = [], [], T.nama_asli.astype(object).to_list(), T.catatan_baca_ulang.astype(object).to_list()
    for i, (r, p) in enumerate(zip(T.itertuples(), pita)):
        key = f"{r.file}|{int(r.halaman)}|{p[1]:.1f}|{p[2]:.1f}" if p else None
        if not key or key not in cache or pd.isna(r.harga):
            kh.append("-")
            kn.append("-")
            continue
        rb = cache[key]
        # harga: bacaan ketiga = RapidOCR 300 dpi (potongan lega, teks yang melintasi garis tengah pita).
        #   ya          : harga tersimpan terbaca lagi
        #   konflik     : baris berharga tunggal; bacaan ketiga membaca SATU angka lain, dan RapidOCR 200 dpi juga tidak
        #                 pernah membaca harga ini (mesin kedua dua kali membaca lain)
        #   beda        : seperti konflik, tetapi RapidOCR 200 dpi dulu membaca harga ini (dua bacaan lawan satu)
        #   tak_terbaca : harga tidak ditemukan; BUKAN bukti salah (garis tengah bisa meleset dari sel harga)
        h = int(r.harga)
        n3 = nums(rb["rapid"])
        n2 = [v for b in (p[3] or []) for v in nums(b[0])]
        if h in n3:
            kh.append("ya")
        elif len(set(n3)) == 1 and len(nums(r.baris_mentah)) <= 1:
            kh.append("beda" if h in n2 else "konflik")
        else:
            kh.append("tak_terbaca")
        # nama: konfirmasi hanya dari mesin LAIN dari sumber nama tersimpan. Nama asli dari Tesseract -> dibandingkan dengan
        # RapidOCR (kotak sebaris 200 dpi dan potongan 300 dpi); nama yang sudah dibetulkan dari RapidOCR -> dengan Tesseract.
        # "ya" = kata-katanya sama persis (huruf saja, abaikan tanda baca/angka/huruf besar); "mirip" = kemiripan >= 0,75.
        dari_rapid = isinstance(catat[i], str) and "nama dibetulkan dari bacaan lain" in catat[i]
        sebaris = " ".join(b[0] for b in sorted(p[3] or [], key=lambda b: b[2])
                           if abs((b[4] + b[5]) / 2 - (p[1] + p[2]) / 2) <= 0.35 * max(p[2] - p[1], 1))
        lain = [nama_sebelum_angka(rb["tess"])] if dari_rapid else [nama_sebelum_angka(rb["rapid"]), nama_sebelum_angka(sebaris)]
        lain = [x for x in lain if re.search(r"[A-Za-z]{3,}", x)]
        if not re.search(r"[A-Za-z]{3,}", str(nama[i])):
            kn.append("-")
        elif any(_kata(nama[i]) == _kata(x) for x in lain):
            kn.append("ya")
        elif any(_mirip(nama[i], x) >= 0.75 for x in lain):
            kn.append("mirip")
        else:
            # nama tersimpan rusak, tetapi DUA mesin berbeda (Tesseract dan RapidOCR potongan 300 dpi) membaca nama yang sama
            # persis, dan pita hanya satu baris teks (bukan sel nama bertingkat yang bisa terpotong) -> nama itu dipakai
            a, b = nama_sebelum_angka(rb["tess"]), nama_sebelum_angka(rb["rapid"])
            if (mutu(nama[i]) < 0.5 and _kata(a) and _kata(a) == _kata(b) and p[2] - p[1] <= 18
                    and all(len(w) >= 3 for w in _kata(b))):
                catat[i] = ((catat[i] + "; ") if isinstance(catat[i], str) else "") + \
                    f'nama dibetulkan, dua mesin membaca sama: "{nama[i]}" -> "{b}"'
                nama[i] = b
                kn.append("ya")
            else:
                kn.append("tak_terbaca")
        if mutu(nama[i]) < 0.5 and kn[-1] != "ya":
            baru, n = koreksi_ejaan(nama[i], kos, kos_per_len)
            if n and mutu(baru) >= 0.5:
                catat[i] = ((catat[i] + "; ") if isinstance(catat[i], str) else "") + f'ejaan nama dikoreksi: "{nama[i]}" -> "{baru}"'
                nama[i] = baru
    T["konfirmasi_harga"] = kh
    T["konfirmasi_nama"] = kn
    T["nama_asli"] = nama
    T["catatan_baca_ulang"] = catat
    return T
