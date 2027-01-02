"""Jalankan struktur_tabel + baris_tabel untuk semua halaman hasil ocr_ppocr.py -> satu berkas JSON per halaman berisi
baris tarif terstruktur, plus ukuran cakupan (berapa kotak harga yang masuk baris bernama).

Pemakaian: python -I pilot/src/kumpul_baris.py <folder kerja OCR> <folder keluar> [proses] [awalan file,...]
"""
import json
import multiprocessing as mp
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def _rapi(o):
    import numpy as np
    if isinstance(o, dict):
        return {str(k): _rapi(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [_rapi(v) for v in o]
    if isinstance(o, np.floating):
        return round(float(o), 1)
    if isinstance(o, float):
        return round(o, 1)
    if isinstance(o, np.integer):
        return int(o)
    return o


def sel_curiga(t, H, d, BT, ST):
    """Sel di kolom harga yang perlu dibaca ulang khusus angka: isinya bukan harga, mesin berbeda, atau kosong di baris yang
    punya nama. -> [dict(i=[indeks kotak], kotak=(x0, y0, x1, y1) di gambar lurus, alasan)]"""
    out = []
    W, T = d["w"], d["t"]
    for x0, x1 in t["kh"]:
        for s in t["sel"]:
            if s["b0"] < t["b_data"] or min(s["x1"], x1) - max(s["x0"], x0) < 0.7 * (x1 - x0) or s["x1"] - s["x0"] > 1.6 * (x1 - x0):
                continue
            bs = [b for g in s["bar"] for b in g["b"]]
            if s["jenis"] == "harga":
                sebab = "mesin berbeda" if any(b["st"] == "beda" or (b["st"] == "sepakat2" and min(b["m"][1] if b["m"] else 0, 1) < 0.9) for b in bs) else ""
            elif s["jenis"] == "teks":
                sebab = "bukan harga"
            else:
                sebab = "kosong" if any(a["jenis"] == "teks" and a["x1"] <= x0 + 2 and a["b0"] < s["b1"] and a["b1"] > s["b0"] for a in t["sel"]) else ""
            if not sebab:
                continue
            a0, a1 = ST.balik(s["x0"], s["y0"], H["par"], W, T), ST.balik(s["x1"], s["y1"], H["par"], W, T)
            out.append(dict(i=[b["i"] for b in bs], kotak=[round(v, 1) for v in (*a0, *a1)], sebab=sebab, t=" / ".join(b["t"] for b in bs)[:60]))
    return out


# dokumen yang angka di selnya terpotong tepi kanan (Kutai Kartanegara 22/2018, Gianyar 9/2020)
POTONG_KANAN = ("108282", "148304")
# halaman yang garis tabelnya rusak: disusun menurut baris teks (awalan file, halaman) -> jumlah kolom harga
BARIS_TEKS = {("242238", h): 2 for h in (12, 13, 20, 21, 24, 37)}


def proses(a):
    import cv2
    import baris_tabel as BT
    import garis_halaman as GH
    import struktur_tabel as ST
    cv2.setNumThreads(1)
    kerja, keluar, g = a
    f60, hal = g[:-5].rsplit("|", 1)
    nama = next(f for f in os.listdir(GH.ASLI) if f[:60] == f60)
    d = json.load(open(os.path.join(kerja, g), encoding="utf-8"))
    d["potong"] = nama.startswith(POTONG_KANAN)
    kp = os.path.join(keluar, "kedua", g)
    if os.path.exists(kp):                              # bacaan kedua khusus angka (baca_ulang_angka.py)
        d["kedua"] = json.load(open(kp, encoding="utf-8"))
    gp = os.path.join(keluar, "garis", g)
    if os.path.exists(gp):
        G = json.load(open(gp, encoding="utf-8"))
    else:
        _, G = GH.proses((nama, int(hal), d["rot"], d["miring"]))
        with open(gp, "w", encoding="utf-8") as h:
            json.dump(G, h)
    # himpunan garis terpilih disimpan: penyusunan ulang berikutnya tidak perlu mencoba semuanya lagi (hapus folder "pilih"
    # bila aturan skor tabel berubah)
    pp = os.path.join(keluar, "pilih", g)
    if os.path.exists(pp) and "kedua" not in d:
        h_, v_ = json.load(open(pp, encoding="utf-8"))
        H = ST.halaman({**d, "h": h_, "v": v_}, ST.kotak(d))
    else:
        H = BT.pilih(d, G)
        with open(pp, "w", encoding="utf-8") as h:
            json.dump(_rapi(H["garis"]), h)
    out = dict(file=nama, hal=int(hal), rot=d["rot"], miring=d["miring"], w=d["w"], t=d["t"], bagian=[])
    pakai = {}

    def baris_json(b, x0=0.0):
        r = {k: v for k, v in b.items() if k not in ("harga", "kn", "kno")}
        # letak kiri tulisan baris ini terhadap tepi kiri tabel (indentasi): pembeda bab "B. Bedah Anak" dan butir "B. Herniotomi"
        for kol, ks in (("xn", b.get("kno", [])), ("x", b.get("kn", []))):
            kiri = [k["x0"] for k in ks if re.search(r"[A-Za-z0-9]", k["t"])]
            r[kol] = round(min(kiri) - x0, 1) if kiri else None
        # bukti bacaan nama: indeks kotak, status terburuk, skor mesin terendah
        kn = b.get("kn", [])
        r["nama_i"] = [k["i"] for k in kn]
        r["nama_st"] = "beda" if any(k["st"] == "beda" for k in kn) else "sepakat2" if any(k["st"] == "sepakat2" for k in kn) else "sepakat3" if kn else ""
        r["nama_skor"] = min((k["m"][1] for k in kn), default=0.0) * 100
        r["harga"] = {}
        for j, (v, kb) in sorted(b.get("harga", {}).items()):
            r["harga"][j] = dict(v=v, t=kb["t"], st=kb["st"], i=kb["i"], x0=kb["x0"], x1=kb["x1"], yc=kb["yc"],
                                 m=kb["m"], l=kb["l"], s=kb["s"], calon=kb.get("calon"))
            pakai[kb["i"]] = bool(re.search(r"[A-Za-z]{2}", " ".join(b.get("induk", []) + b.get("nama", []))))
        return r
    curiga = []
    nk = BARIS_TEKS.get((nama.split("_")[0], int(hal)))
    bt = BT.baca_baris_teks(d, ST.kotak(d), nk) if nk else None
    if bt:
        H = dict(H, tabel=[], bebas=[])
        out["bagian"].append(dict(jenis="tabel", x0=bt["x0"], x1=bt["x1"], y0=bt["y0"], y1=bt["y1"], kh=bt["kh"], kepala=bt["kepala"], kiri=[], X=[], n_baris=len(bt["baris"]),
                                  baris=[baris_json(b, bt["x0"]) for b in bt["baris"]]))
    for t in H["tabel"]:
        B = BT.baca_tabel(t)
        curiga += sel_curiga(t, H, d, BT, ST)
        out["bagian"].append(dict(jenis="tabel", x0=t["x0"], x1=t["x1"], y0=t["y0"], y1=t["y1"], kh=t["kh"], kepala=t["kepala"],
                                  kiri=t["kepala_kiri"], X=t["X"], n_baris=len(t["Y"]) - 1, baris=[baris_json(b, t["x0"]) for b in B]))
    if H["bebas"]:
        out["bagian"].append(dict(jenis="bebas", y0=min(b["y0"] for b in H["bebas"]), baris=[baris_json(b) for b in BT.baca_bebas(H["bebas"])]))
    # cakupan: kotak yang jelas berupa harga (pemisah ribuan) vs yang masuk baris
    n = nm = 0
    lolos = []
    for b in ST.kotak(d):
        h, sisa = ST.harga_dari(ST.angka_rapi(b["t"]))
        if h is not None and h >= 500 and re.search(r"\d[.,]\s?\d{3}", b["t"]) and len(re.sub(r"[^A-Za-z]", "", sisa)) <= 8:
            n += 1
            if pakai.get(b["i"]):
                nm += 1
            elif b["i"] not in pakai:
                lolos.append(b["t"])
    out["n_harga"], out["n_masuk"], out["n_bernama"], out["lolos"], out["curiga"] = n, len(pakai), nm, lolos[:30], curiga
    with open(os.path.join(keluar, "baris", g), "w", encoding="utf-8") as h:
        json.dump(_rapi(out), h, ensure_ascii=False)
    return nama, int(hal), n, len(pakai), nm


def main(kerja, keluar, procs=4, awalan=None, baru_saja=False):
    os.makedirs(os.path.join(keluar, "garis"), exist_ok=True)
    os.makedirs(os.path.join(keluar, "baris"), exist_ok=True)
    os.makedirs(os.path.join(keluar, "pilih"), exist_ok=True)
    job = [(kerja, keluar, g) for g in sorted(os.listdir(kerja)) if g.endswith(".json") and (not awalan or g.startswith(tuple(awalan.split(","))))]
    if baru_saja:                                       # lewati halaman yang sudah punya hasil
        job = [j for j in job if not os.path.exists(os.path.join(keluar, "baris", j[2]))]
    per = {}
    with mp.Pool(procs) as pool:
        for nama, hal, n, k, nm in pool.imap_unordered(proses, job, chunksize=2):
            p = per.setdefault(nama, [0, 0, 0, 0, []])
            p[0] += 1
            p[1] += n
            p[2] += k
            p[3] += nm
            if n >= 5 and nm < 0.8 * n:
                p[4].append((hal, n, nm))
    for f, p in sorted(per.items()):
        print(f"{f[:44]:44} hal {p[0]:3} harga {p[1]:6} masuk {p[2]:6} bernama {p[3]:6} ({100 * p[3] / max(p[1], 1):.0f}%) kurang: {sorted(p[4])[:12]}")
    print("TOTAL harga", sum(p[1] for p in per.values()), "bernama", sum(p[3] for p in per.values()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4, sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "-" else None,
         len(sys.argv) > 5 and sys.argv[5] == "baru")
