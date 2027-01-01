"""Rakit baris tarif dataset dari hasil struktur tabel (kumpul_baris.py), per PDF.

Untuk tiap baris tabel:
- Arti kolom harga dari judul kolomnya (arti_kolom.py). Tabel lanjutan tanpa judul memakai judul tabel sebelumnya bila
  letak kolomnya sama; tanpa judul sama sekali dipakai hitungan (kolom terakhir = jumlah kolom sebelumnya -> total).
- Nama: teks sel nama. Parser beku (parser_bersih.py) memberi kategori, konteks kelas dari judul, dan nama untuk butir
  yang bergantung pada judulnya ("Sedang" -> "Operasi Gigi - Sedang"). Baris yang hanya berisi kelas ("a) Kelas III")
  memakai judul terakhir di tabelnya sebagai nama, kelasnya dari baris itu.
- Harga: satu baris keluaran per kolom total (per kelas/varian). Kolom komponen disimpan di rincian dan dipakai memeriksa
  jumlah. Tabel yang hanya punya komponen tanpa total menghasilkan baris per komponen.
"""
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from arti_kolom import arti, kelas_dari  # noqa: E402
from baris_tabel import KELAS, KODE, SATUAN  # noqa: E402
from to_standard import COMP_NAME, FRAGMENT, clean_name, std_kelas  # noqa: E402

NOMOR_DEPAN = re.compile(r"^\s*(?:\(?\d{1,4}\s*[.)]\s*|\(?[A-Za-z]\s*[.)]\s+|\(?[ivxIVX]{1,5}\s*[.)]\s*|\d{1,3}(?:\.\d{1,3})+\.?\s+|[-–•*·+]\s*)")
FRAG2 = re.compile(r"(?i)^(ringan|sedang|berat|kecil|besar|khusus|sederhana|canggih|minor|mayor|mudah|sulit|umum|spesialis|sub\s*spesialis|dokter umum|dokter spesialis|"
                   r"(dengan|tanpa|non)[\s-]*(kontras|penyulit|komplikasi|operasi|anestesi|narkose|narcose|bius)|pagi|siang|sore|malam|dewasa|anak(-anak)?|bayi|cito|elektif|"
                   r"baru|lama|pasien (baru|lama)|i{1,3}|iv|[a-d]|\d{1,2})(\s+([a-d1-4]|i{1,3}))?$")


def nomor_rapi(no):
    t = re.sub(r"[^A-Za-z0-9.]", "", no or "").strip(".")
    if re.fullmatch(r"\d{1,4}|[A-Za-z]|[ivxIVX]{1,6}|\d{1,3}(\.\d{1,3})+|[A-Z](\.\d{1,2})+", t):
        return t + "."
    return ""


def bersih_nama(t):
    """Nama tanpa penomoran depan dan sisa tanda; isi lain dibiarkan."""
    s = re.sub(r"\s+", " ", t).strip()
    for _ in range(2):
        s2 = NOMOR_DEPAN.sub("", s)
        if len(re.sub(r"[^A-Za-z0-9]", "", s2)) < 1:
            break
        s = s2
    return s.strip(" :;,|_~")


def kode_rapi(k, nama=""):
    """Kode INA-CBG: "G-1-10-1I" -> "G-1-10-II" (I terbaca 1/l); tingkat dicocokkan dengan RINGAN/SEDANG/BERAT di namanya."""
    t = re.sub(r"\s+", "", str(k or "")).upper().replace("–", "-").replace("_", "-")
    m = re.fullmatch(r"([A-Z01])-?([\dOIL])-?([\dOIL]{2})-?([I1L|]{1,4}|0|O)", t)
    if not m:
        return re.sub(r"\s+", " ", str(k or "")).strip()
    a = {"0": "O", "1": "I"}.get(m.group(1), m.group(1))
    ang = lambda x: x.replace("O", "0").replace("I", "1").replace("L", "1")  # noqa: E731
    e = "0" if m.group(4) in ("0", "O") else "I" * min(len(m.group(4)), 3)
    t_ = {"ringan": "I", "sedang": "II", "berat": "III"}
    w = re.search(r"(?i)\b(ringan|sedang|berat)\b\W*$", nama or "")
    if w and e != "0":
        e = t_[w.group(1).lower()]
    return f"{a}-{ang(m.group(2))}-{ang(m.group(3))}-{e}"


def huruf(t):
    return re.sub(r"[^a-z0-9]", "", str(t).lower())


def hanya_kelas(t):
    """'a) Kelas III', 'VIP', 'Kls I, VIP' -> True; 'III' telanjang juga (kolom kelas)."""
    s = bersih_nama(t)
    return bool(KELAS.match(s)) and bool(re.search(r"(?i)kelas|klas|kls|vip|utama|iii|ii|\bi\b|pav|icu|hcu|isolasi|teladan|[123]", s))


def label_kelas(t):
    s = bersih_nama(t)
    k = std_kelas(s)
    if k == s.strip() or not k:
        k2 = kelas_dari(s if re.search(r"(?i)kelas|klas|kls", s) else "Kelas " + s)
        k = k2 or s
    return k


def muat_kepala(p=os.path.join(HERE, "..", "config", "kepala_manual_ocr.csv")):
    """Judul kolom yang dibaca langsung dari gambar: {awalan file: [(hal awal, hal akhir, n kolom, pola judul kiri, [[judul
    bertingkat]])]}. Judul "=Nama" berarti kolom itu sebuah layanan (tabel kelas x layanan: barisnya kelas)."""
    import csv
    out = {}
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8"), delimiter=";"):
            out.setdefault(r["file"], []).append((int(r["hal_awal"]), int(r["hal_akhir"]), int(r["n_kolom"]), r["kiri"],
                                                  [[x.strip() for x in k.split(">")] for k in r["label"].split("|")]))
    return out


def arti_manual(path):
    if path[0].startswith("="):
        return dict(arti(["TARIF"]), layanan=path[0][1:].strip(), teks=path[0][1:].strip())
    return arti(path)


def komponen_tersembunyi(A, baris):
    """Kolom berlabel lain ("CITO") yang ternyata komponen: jumlah komponen + kolom itu = total pada >= 60% baris."""
    tot = [j for j, a in enumerate(A) if a["total"] and not a["varian"]]
    for j, a in enumerate(A):
        if not (a["total"] and a["varian"]):
            continue
        t = [k for k in tot if A[k]["kelas"] == a["kelas"]]
        kom = [k for k, x in enumerate(A) if not x["total"] and x["kelas"] in ("", a["kelas"])]
        if len(t) != 1 or not kom:
            continue
        R = [b["harga"] for b in baris if b["jenis"] == "data" and str(j) in b["harga"] and str(t[0]) in b["harga"]]
        ok = sum(dekat(sum(h[str(k)]["v"] for k in kom if str(k) in h) + h[str(j)]["v"], h[str(t[0])]["v"]) for h in R)
        if R and ok >= 0.6 * len(R):
            A = [dict(x, total=False, komponen=x["varian"].lower(), varian="") if k == j else x for k, x in enumerate(A)]
    return A


class Kepala:
    """Ingatan judul kolom antar-tabel satu dokumen."""

    def __init__(self, manual=()):
        self.ingat = []          # [(pusat relatif kolom, [arti], jumlah kolom, halaman)]
        self.manual = manual

    def cari(self, t, hal):
        L = max(t["x1"] - t["x0"], 1)
        pusat = [((a + b) / 2 - t["x0"]) / L for a, b in t["kh"]]
        for a, b, n, pola, lab in self.manual:
            if a <= hal <= b and n == len(pusat) and (not pola or re.search(pola, " ".join(t.get("kiri", [])))):
                A = [arti_manual(x) for x in lab]
                self.ingat.append((pusat, A, n, hal))
                return A, "judul dibaca manual"
        sendiri = [arti(k) if k else None for k in t["kepala"]]
        ada = [a is not None and (a["kelas"] or a["komponen"] or a["varian"] or a["total"]) for a in sendiri]
        if all(ada) and ada:
            # kelas yang hilang di sebagian kolom (judul kelompok tak terbaca) diisi dari tabel sebelumnya yang susunannya sama
            if any(a["kelas"] for a in sendiri) and not all(a["kelas"] for a in sendiri):
                for p, A, n, h in reversed(self.ingat[-8:]):
                    if n == len(pusat) and max(abs(a - b) for a, b in zip(p, pusat)) < 0.03 and all(
                            x["total"] == y["total"] and x["komponen_std"] == y["komponen_std"] and x["kelas"] in ("", y["kelas"])
                            for x, y in zip(sendiri, A)):
                        sendiri = [dict(x, kelas=x["kelas"] or y["kelas"]) for x, y in zip(sendiri, A)]
                        break
            self.ingat.append((pusat, sendiri, len(pusat), hal))
            return sendiri, "judul sendiri"
        # cocokkan tiap kolom ke judul sebelumnya menurut letak relatif
        for p, A, n, h in reversed(self.ingat[-12:]):
            if hal - h > 12 and n != len(pusat):
                continue
            out, pakai = [], set()
            for i, c in enumerate(pusat):
                if ada and ada[i]:
                    out.append(sendiri[i])
                    continue
                j = min(range(len(p)), key=lambda j: abs(p[j] - c))
                if abs(p[j] - c) > 0.05 or j in pakai:
                    out = None
                    break
                pakai.add(j)
                out.append(A[j])
            if out:
                if any(ada):
                    self.ingat.append((pusat, out, len(pusat), hal))
                return out, "judul tabel sebelumnya"
        for p, A, n, h in reversed(self.ingat[-4:]):
            if n == len(pusat) and hal - h <= 3 and max(abs(a - b) for a, b in zip(p, pusat)) < 0.12:
                return A, "judul tabel sebelumnya"
        if any(ada):
            return [a or arti([]) for a in sendiri], "judul sebagian"
        return None, "tanpa judul"


def dekat(a, b):
    return abs(a - b) <= max(2, 0.002 * max(a, b))


def arti_hitungan(baris, nk):
    """Tanpa judul: kolom terakhir = jumlah kolom sebelumnya pada >= 70% baris -> komponen + total. Selain itu None."""
    R = [[b["harga"][str(j)]["v"] for j in range(nk)] for b in baris if b["jenis"] == "data" and len(b["harga"]) == nk]
    if nk == 1:
        return [arti(["TARIF"])]
    if len(R) >= 2 and nk >= 3 and sum(dekat(sum(r[:-1]), r[-1]) for r in R) >= 0.7 * len(R):
        return [dict(arti([]), total=False, komponen=f"komponen {j + 1}", komponen_std="") for j in range(nk - 1)] + [arti(["TOTAL"])]
    if len(R) >= 2 and nk >= 3 and sum(dekat(sum(r[1:]), r[0]) for r in R) >= 0.7 * len(R):
        return [arti(["TOTAL"])] + [dict(arti([]), total=False, komponen=f"komponen {j + 1}", komponen_std="") for j in range(nk - 1)]
    return None


MANUAL = os.path.join(HERE, "..", "config", "koreksi_manual_ocr.csv")


def muat_manual(p=MANUAL):
    """Koreksi hasil membaca gambar scan langsung: {(awalan file, halaman): [dict(y, nama, harga=[...], kelas, buang)]}."""
    import csv
    out = {}
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            out.setdefault((r["file"], int(r["halaman"])), []).append(
                dict(y=float(r["y"]), nama=r["nama"], kelas=r.get("kelas", ""), buang=r.get("buang", "") == "1",
                     harga=[x for x in r.get("harga", "").split(";")] if r.get("harga") else []))
    return out


def terapkan_manual(d, koreksi):
    """Pasangkan tiap koreksi ke baris terdekat (tinggi baris, toleransi 5 pt) dan ganti nama/harganya."""
    semua = [(g, b) for g in d["bagian"] for b in g["baris"]]
    for k in koreksi:
        if not semua:
            break
        g, b = min(semua, key=lambda gb: (abs(gb[1]["y0"] - k["y"]), gb[1]["jenis"] != "data"))
        if abs(b["y0"] - k["y"]) > 5:
            k["lepas"] = True
            continue
        if k["buang"]:
            b["jenis"], b["nama"], b["harga"], b["induk"] = "judul", [], {}, []
            continue
        if k["nama"]:
            b["nama"], b["induk"], b["nama_st"], b["nama_skor"] = [k["nama"]], [], "manual", 100
        if k["kelas"]:
            b["kelas"] = k["kelas"]
        if k["harga"]:
            H = {}
            for j, t in enumerate(k["harga"]):
                ragu = t.endswith("?")
                t = t.rstrip("?").strip()
                if not t:
                    continue
                lama = b.get("harga", {}).get(str(j), {})
                H[str(j)] = {**dict(i=-99, x0=0, x1=0, yc=b["y0"], m=None, l=None, s=None, calon=None), **lama, "v": int(t), "t": t, "st": "manual_ragu" if ragu else "manual"}
            b["harga"], b["jenis"] = H, "data"
            for x in ("kode", "satuan"):
                b.setdefault(x, "")


def susun(file, halaman, manual=None):
    """halaman = [dict hasil kumpul_baris] urut. -> list baris keluaran (dict)."""
    import parser_bersih as PB
    manual = muat_manual() if manual is None else manual
    for d in halaman:
        terapkan_manual(d, manual.get((file.split("_")[0], d["hal"]), []))
    kep = Kepala(muat_kepala().get(file.split("_")[0], ()))
    data, teks_parser = [], []
    judul_akhir = ""         # judul terakhir (baris tabel tanpa harga / teks bebas) untuk baris kelas dan pecahan
    for d in halaman:
        baris_p = []
        # urutan baca: bagian menurut tinggi; halaman berisi dua halaman berdampingan dibaca kiri dulu
        acara = []
        for g in d["bagian"]:
            if g["jenis"] == "tabel":
                art, cara = (None, "") if not g["kh"] else kep.cari(g, d["hal"])
                if g["kh"] and art is None:
                    art = arti_hitungan(g["baris"], len(g["kh"]))
                    cara = "hitungan" if art else "tanpa judul"
                    if art is None:
                        art = [dict(arti([]), varian="") for _ in g["kh"]]
                if art:
                    art = komponen_tersembunyi(art, g["baris"])
                g["art"], g["cara"] = art, cara
                acara.append((g["y0"], "kepala", g, None))
            for b in g["baris"]:
                acara.append((b["y0"], "baris", g, b))
        acara.sort(key=lambda e: e[0])
        for _, jenis, g, b in acara:
            if jenis == "kepala":
                if g["cara"].startswith("judul s") or any(re.search(r"(?i)jenis|uraian|pelayanan|tindakan", x) for x in g.get("kiri", [])):
                    baris_p.append(("kepala", "NO JENIS PELAYANAN TARIF", None))
                continue
            no = nomor_rapi(b.get("no", ""))
            bagian = [x for x in b.get("induk", []) + b.get("nama", []) if x.strip()]
            if b["jenis"] == "judul":
                t = " ".join(bagian).strip()
                if len(re.sub(r"[^A-Za-z0-9]", "", t)) < 2:
                    continue
                baris_p.append(("judul", f"{no} {t}", None))
                if re.search(r"[A-Za-z]{2}", t) and not hanya_kelas(t) and not re.search(r"(?i)^(catatan|keterangan|ket\b|page|halaman|bupati|walikota|gubernur|lampiran|nomor|tentang|tanggal)", t):
                    judul_akhir = bersih_nama(t)
                continue
            # baris data
            harga = {int(j): h for j, h in b["harga"].items()}
            if g["jenis"] == "bebas":
                art = arti_bebas(harga)
                cara = "bebas"
            else:
                art, cara = g["art"], g["cara"]
            kelas_sel = ""
            bg = [x for x in bagian]
            if len(bg) >= 2 and hanya_kelas(bg[-1]):
                kelas_sel, bg = label_kelas(bg[-1]), bg[:-1]
            elif b.get("kelas"):
                kelas_sel = label_kelas(b["kelas"])
            nama_sel = bersih_nama(" - ".join(bersih_nama(x) if k else x for k, x in enumerate(bg)))
            dari_judul = False
            if len(bg) == 1 and hanya_kelas(nama_sel) and judul_akhir:
                kelas_sel, nama_sel, dari_judul = label_kelas(nama_sel), judul_akhir, True
            i = len(data) + 1
            if nama_sel:
                tulis = nama_sel if (dari_judul or kelas_sel) else " - ".join(bg)
                baris_p.append(("data", f"{no} {tulis}", i))
            data.append(dict(file=file, halaman=d["hal"], tabel=round(g["y0"]), y=b["y0"], no=no, kode=b.get("kode", ""), satuan=b.get("satuan", ""),
                             sel=bagian, nama_sel=nama_sel, kelas_sel=kelas_sel, dari_judul=dari_judul, judul=judul_akhir, harga=harga, art=art, cara=cara,
                             tanda=b.get("tanda", []), rinci=b.get("rinci", []), ket=b.get("ket", []), id=i,
                             nama_st=b.get("nama_st", ""), nama_skor=b.get("nama_skor", 0), nama_i=b.get("nama_i", [])))
        teks_parser.append((d["hal"], baris_p))
    per, _ = PB.jalankan(teks_parser, file)
    keluar = []
    for r in data:
        p = per.get(r["id"])
        keluar += jadikan(r, p)
    return keluar


DASAR_SKOR = {"manual": 0.0, "manual_ragu": -2.5, "sepakat3": 0.0, "sepakat2": -1.0, "baca_angka": -1.0, "terpotong": -1.5, "beda": -2.5}


def calon_sel(h):
    """Calon nilai satu sel: nilai terbaca, bacaan tiap mesin, calon bacaan kedua, dan dua galat potong yang umum (digit
    depan hilang, ".000" hilang). -> {nilai: (skor, sebab)}"""
    out = {h["v"]: (DASAR_SKOR.get(h["st"], -1.0), "")}

    def tambah(v, s, sebab):
        if v and 100 <= v <= 500_000_000 and (v not in out or out[v][0] < s):
            out[v] = (s, sebab)
    from struktur_tabel import angka_rapi, harga_dari
    for x in (h.get("m"), h.get("s"), h.get("l")):
        if x:
            v, _ = harga_dari(angka_rapi(x[0]))
            tambah(v, -2.5, "mesin lain")
    for v, s, _ in (h.get("calon") or [])[:6]:
        tambah(int(v), -1.5 + min(0.0, s - h["calon"][0][1]), "bacaan kedua")
    n = len(str(h["v"]))
    for d in range(1, 10):
        tambah(h["v"] + d * 10 ** n, -4.0 - 0.05 * d, "digit depan terpotong")
    tambah(h["v"] * 1000, -4.0, "ribuan terpotong")
    return out


def selesaikan(H, A):
    """Pakai jumlah komponen = total untuk memilih calon yang benar. Mengubah H di tempat; menandai sel yang berubah.
    -> {kolom total: 'cocok' | 'dibetulkan' | 'beda' | ''}"""
    from itertools import product
    hasil = {}
    for t in [j for j in H if A[j]["total"]]:
        semua = [x for x in range(len(A)) if not A[x]["total"] and A[x]["kelas"] in ("", A[t]["kelas"])]
        kom = [x for x in semua if x in H]
        if len(kom) < 2 and not (len(kom) == 1 == len(semua)):
            hasil[t] = ""
            continue
        if dekat(sum(H[x]["v"] for x in kom), H[t]["v"]):
            hasil[t] = "cocok"
            continue
        C = {x: calon_sel(H[x]) for x in kom + [t]}
        best = None
        daftar = [sorted(C[x].items(), key=lambda kv: -kv[1][0])[:12 if len(kom) <= 2 else 6] for x in kom]
        if np.prod([len(d) for d in daftar]) > 60000:
            hasil[t] = "beda"
            continue
        for pil in product(*daftar):
            js = sum(v for v, _ in pil)
            for v, (s, sb) in C[t].items():
                if abs(js - v) <= 2:
                    sk = s + sum(a[1][0] for a in pil)
                    n = (v != H[t]["v"]) + sum(a[0] != H[x]["v"] for a, x in zip(pil, kom))
                    if best is None or sk - 1.0 * n > best[0]:
                        best = (sk - 1.0 * n, v, sb, pil, n)
        # diterima bila mengubah paling banyak dua sel dan skornya tidak mustahil
        if best and best[4] <= 2 and best[0] > -9.5:
            for x, (v, (s, sb)) in list(zip(kom, best[3])) + [(t, (best[1], (0, best[2])))]:
                if v != H[x]["v"]:
                    H[x].update(v_awal=H[x]["v"], v=v, st="diperbaiki_jumlah", sebab=sb)
            hasil[t] = "dibetulkan"
        else:
            hasil[t] = "beda"
    return hasil


def arti_bebas(harga):
    n = len(harga)
    vs = [harga[j]["v"] for j in sorted(harga)]
    if n >= 3 and dekat(sum(vs[:-1]), vs[-1]):
        return [dict(arti([]), total=False, komponen=f"komponen {j + 1}", komponen_std="") for j in range(n - 1)] + [arti(["TOTAL"])]
    return [arti([]) for _ in range(n)]


def pilih_nama(r, p):
    """Nama akhir: nama parser bila memuat teks sel (boleh ditambah judulnya), selain itu teks sel yang dibersihkan."""
    ns = clean_name(r["nama_sel"]) or r["nama_sel"]
    if not p:
        return ns, "sel"
    np_ = p["nama_asli"]
    a, b = huruf(ns), huruf(np_)
    if r["dari_judul"] or r["kelas_sel"]:
        return ns, "sel"
    if a and (a in b or b in a and len(b) >= 0.8 * len(a)):
        # tambahan judul oleh parser hanya diterima untuk butir pecahan ("Sedang") atau butir "-"
        if len(b) > len(a) + 2 and not (FRAGMENT.match(ns) or FRAG2.match(ns) or "nama_dari_judul" in p["_flags"]):
            return ns, "sel"
        return np_, "parser"
    if COMP_NAME.match(ns):
        return np_, "parser"
    return ns, "sel"


def jadikan(r, p):
    """Satu baris tabel -> baris keluaran per kolom total (atau per komponen bila tanpa total)."""
    A, H = r["art"], r["harga"]
    jumlah = selesaikan(H, A)
    nama, asal = pilih_nama(r, p)
    if FRAG2.match(nama) and r["judul"] and huruf(r["judul"]) not in huruf(nama) and not FRAG2.match(r["judul"]):
        nama, asal = f"{r['judul']} - {nama}", "judul"
    kelas_p = p["kelas"] if p else "Non-kelas"
    dasar = dict(file=r["file"], halaman=r["halaman"], tabel=r["tabel"], y=r["y"], id_baris=r["id"], no=r["no"], kode_pdf=kode_rapi(r["kode"], r["nama_sel"]), satuan_pdf=r["satuan"],
                 kategori_asli=p["kategori_asli"] if p else "", judul_induk=r["judul"], nama_asli=nama, nama_sel=r["nama_sel"], asal_nama=asal,
                 nama_st=r["nama_st"], nama_skor=r["nama_skor"], nama_i=r["nama_i"], cara_kolom=r["cara"], flags="|".join(sorted(set((p["_flags"] if p else []) and [f for f in p["_flags"] if f.startswith("nama_dari")]) | set(r["tanda"]))),
                 n_kolom_harga=len(H), komponen_parser=p["komponen"] if p else "total", termasuk_bhp=p.get("termasuk_bhp", "tidak_jelas") if p else "tidak_jelas",
                 sumber_bhp=p.get("sumber_bhp", "") if p else "", rinci="; ".join(r["rinci"])[:400], ket="; ".join(r["ket"])[:200],
                 baris_mentah=" ".join([r["no"]] + r["sel"] + [r["kode"], r["satuan"]] + [h["t"] for _, h in sorted(H.items())]).strip())
    jt = [j for j in H if A[j]["total"]]
    jk = [j for j in H if not A[j]["total"]]
    out = []
    for j in (jt or jk):
        a = A[j]
        k = a["kelas"] or r["kelas_sel"] or kelas_p
        if a.get("layanan"):                        # tabel kelas x layanan: nama dari judul kolom, kelas dari barisnya
            dasar = {**dasar, "nama_asli": a["layanan"], "asal_nama": "judul kolom"}
            k = r["kelas_sel"] or (label_kelas(r["nama_sel"]) if hanya_kelas(r["nama_sel"]) else k)
        if a["kelas"] and r["kelas_sel"] and a["kelas"] != r["kelas_sel"]:
            k = f"{r['kelas_sel']} / {a['kelas']}"
        # rincian komponen total ini: sekelas, atau tanpa kelas (berlaku untuk semua)
        rinc = {A[x]["komponen"]: H[x]["v"] for x in jk if A[x]["kelas"] in ("", a["kelas"])} if j in jt else {}
        cek = jumlah.get(j, "")
        h = H[j]
        out.append({**dasar, "kolom": j, "kelas": k, "varian": a["varian"], "komponen": "total" if j in jt else a["komponen"], "harga": h["v"], "teks_harga": h["t"],
                    "status_mesin": h["st"], "harga_awal": h.get("v_awal", h["v"]), "sebab_ubah": h.get("sebab", ""), "calon": h.get("calon"), "hi": h["i"], "m": h["m"], "l": h["l"], "s": h["s"], "hx0": h["x0"], "hx1": h["x1"], "hy": h["yc"], "judul_kolom": a["teks"],
                    "cek_jumlah": cek, "rincian": json.dumps(rinc, ensure_ascii=False) if rinc and j in jt else ""})
    return out


def main(folder, keluar, awalan=None):
    import multiprocessing as mp

    import pandas as pd
    per = {}
    for g in sorted(os.listdir(folder)):
        if g.endswith(".json") and (not awalan or g.startswith(tuple(awalan.split(",")))):
            d = json.load(open(os.path.join(folder, g), encoding="utf-8"))
            per.setdefault(d["file"], []).append(d)
    job = [(f, sorted(v, key=lambda d: d["hal"])) for f, v in per.items()]
    with mp.Pool(2) as pool:
        R = pool.starmap(susun, job)
    T = pd.DataFrame([r for rs in R for r in rs])
    T.to_pickle(keluar)
    print(len(T), "baris dari", len(job), "file")
    return T


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    _ = (np, SATUAN, KODE)
