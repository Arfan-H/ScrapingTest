"""Dari sel tabel (struktur_tabel.py) menjadi baris tarif: nama utuh, nomor, kode, satuan, dan harga per kolom.

- pilih(): beberapa himpunan garis dicoba (garis_halaman.py, tiga kepekaan, tegak dan datar boleh berbeda); dipakai yang
  menghasilkan baris paling rapi (sel harga berisi tepat satu harga, punya nama di baris yang sama).
- baca_tabel(): kolom harga = kolom yang isinya harga; kolom lain dikenali dari isinya (nomor, kode, satuan, kelas, nama).
  Baris = rentang baris dengan sel-sel harga yang sama. Sel nama gabungan dipakai bersama; sel harga gabungan di atas
  beberapa baris kelas (III, II, I) berlaku untuk tiap kelas itu.
- Sel berisi beberapa harga (tabel tanpa garis baris) dipecah menurut tinggi tiap harga.
- baca_bebas(): teks di luar tabel disusun per baris menurut tingginya (daftar tanpa garis).
"""
import re

import numpy as np

import struktur_tabel as ST

NOMOR = re.compile(r"^[\W_]*(?:\d{1,4}|[IVXLivxl1]{1,5}|[A-Za-z]|[A-Za-z]?\d{0,2}(?:\.\d{1,3})+)[\W_]*$")
KODE = re.compile(r"^[A-Z0-9]{1,5}[-.\s]{0,2}[\dOIl]{1,3}(?:[-.\s]{1,2}[\dA-Za-z]{1,4}){0,4}$")
KELAS = re.compile(r"(?i)^\W*(?:(?:kelas|klas|kls|kl|ruang)\.?\s*[(\[{]?\s*)?(?:iii|ii|i|1|2|3|vvip|vip|v\.?\s?i\.?\s?p|utama|super\s*vip|svip|paviliun|pavil?|icu|iccu|hcu|nicu|"
                   r"picu|isolasi|igd|semua kelas|non\s*kelas|[a-c]|teladan|perinat\w*|peristi|suite room|rawat jalan|poli\w*)"
                   r"(?:\s*[ab])?(?:\s*[/,&+\-]?\s*(?:dan\s*)?(?:(?:kelas|klas|kls)\s*)?(?:iii|ii|i|vvip|vip|utama|icu|iccu|hcu|nicu|picu|igd|rawat jalan|poli\w*|(?<=[,&/ ])[123])(?:\s*[ab])?)*\W*$")
SATUAN = re.compile(r"(?i)^\W*(?:(?:per|/)\s*)?(?:tindakan|kali|hari|jam|pemeriksaan|paket|orang|lembar|sesi|unit|kunjungan|pasien|expertise|foto|film|item|test|tes|"
                    r"kantong|bag|buah|bulan|tahun|minggu|km|liter|sekali|visit\w*|konsul\w*|gigi|rahang|regio|lokasi|elemen|set|sample|sampel|resep|lbr|org|x|"
                    r"kg|lt|cc|ampul|vial|tabung|botol|alat|mata|sisi|kasus|menit|shift|24 jam|m2?|hr|penggunaan|pemakaian|tindak|rit|pcs)"
                    r"(?:\s*(?:/|&|,|per|dan|\+)\s*(?:per\s*)?[a-z0-9]+){0,3}\W*$")
KOSONG = re.compile(r"^[\W_]*$")


def teks_baris(g):
    return " ".join(b["t"] for b in g["b"]).strip()


def kotak_sel(ss):
    """Semua kotak teks di sel-sel ss (untuk bukti bacaan nama)."""
    return [b for s in ss for g in s["bar"] for b in g["b"]]


def harga_baris(g):
    """Semua harga pada satu baris teks sel harga -> [(nilai, kotak)] ; None bila ada teks lain yang berarti."""
    out = []
    bs = [b for b in g["b"] if not re.fullmatch(r"(?i)[\W_]*(?:rp|r p|bp)?[\W_]*", b["t"])]
    if not bs:
        return []
    if len(bs) == 1 and bs[0].get("kecil"):             # tarif di bawah 1.000 rupiah di kolom harga (mis. O2 per liter)
        return [(bs[0]["kecil"], bs[0])]
    for b in bs:
        h, sisa = ST.harga_dari(ST.angka_rapi(b["t"]))
        if h is None or len(re.sub(r"[^A-Za-z]", "", sisa)) > 14:
            # coba gabungan seluruh baris ("1" + "250.000", "4" + "500")
            h2, sisa2 = ST.harga_dari(ST.angka_rapi(" ".join(x["t"] for x in bs)))
            if h2 is not None and len(re.sub(r"[^A-Za-z]", "", sisa2)) <= 14:
                # kotak bukti: yang memuat angka harganya ("750.000" | "maksimal 15/klp"), bukan yang terlebar
                return [(h2, next((x for x in bs if ST.harga_dari(ST.angka_rapi(x["t"]))[0] == h2), max(bs, key=lambda x: sum(c.isdigit() for c in x["t"]))))]
            return None
        out.append((h, b))
    return out


def satukan_lipatan(s):
    """Angka yang melipat ke baris berikutnya di selnya: "10.109.88" / "0" -> satu baris "10.109.880"."""
    bar = s["bar"]
    # satuan yang melipat di bawah harganya: "Rp.15.000,00" / "/hari"; "Rp.36.000,00/" / "kemasan"
    if 2 <= len(bar) <= 3:
        h = harga_baris(bar[0])
        ekor = [teks_baris(g).strip() for g in bar[1:]]
        if h and len(h) == 1 and all(re.fullmatch(r"(?i)\W*(?:/|per\b)?\s*[a-z][a-z /.()]{1,28}\W*", t) for t in ekor) and (
                re.match(r"(?i)^\W*(?:/|per\b)", ekor[0]) or re.search(r"[/(]\W*$", teks_baris(bar[0])) or re.search(r"/\s*[A-Za-z]{2,}", teks_baris(bar[0])) or SATUAN.match(ekor[0])):
            k = h[0][1]
            k["satuan"] = " ".join(ekor)
            s["bar"] = [bar[0]]
            return
    if len(bar) != 2:
        return
    a, b = teks_baris(bar[0]).strip(), teks_baris(bar[1]).strip()
    k0 = bar[0]["b"][0]
    if len(bar[0]["b"]) == 1 and k0["st"] == "terpotong" and k0.get("m"):
        a = k0["m"][0].strip()                          # bacaan mentah sebelum dilengkapi nol ("11.349.79", bukan "11.349.790")
    if re.fullmatch(r"(?i)(?:rp\.?\s*)?\d{1,3}(?:[.,]\d{3})*[.,]\d{0,2}", a) and re.fullmatch(r"\d{1,3}", b) and re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", re.sub(r"(?i)^rp\.?\s*", "", a) + b):
        k = dict(bar[0]["b"][0])
        k.update(t=re.sub(r"(?i)^rp\.?\s*", "", a) + b, x0=bar[0]["x0"], x1=bar[0]["x1"], m=None if k["st"] == "terpotong" else k.get("m"),
                 st="sepakat2" if k["st"] == "terpotong" else k["st"])
        s["bar"] = [{**bar[0], "t": k["t"], "b": [k]}]


def jenis_sel(s):
    """'harga' (semua baris berisi harga), 'strip' (-, kosong), 'teks', atau '' bila kosong."""
    satukan_lipatan(s)
    if not s["bar"]:
        return ""
    hs = [harga_baris(g) for g in s["bar"]]
    if all(h is not None for h in hs) and any(hs):
        return "harga"
    # sel tanpa garis baris berisi deretan harga dengan sedikit tarif di bawah 1.000 ("500" / "2,000" / "2,000"): tetap sel harga
    if len(hs) >= 3 and sum(bool(h) for h in hs) >= 0.5 * len(hs):
        kecil = [g for g, h in zip(s["bar"], hs) if h is None]
        if all(len(g["b"]) == 1 and re.fullmatch(r"\W*\d{2,3}\W*", teks_baris(g)) for g in kecil):
            for g in kecil:
                g["b"][0]["kecil"] = int(re.sub(r"\D", "", teks_baris(g)))
            return "harga"
    if all(KOSONG.match(teks_baris(g)) or re.fullmatch(r"(?i)[\W_]*(rp|on[\s-]*faktur|gratis|nihil)?[\W_]*", teks_baris(g)) for g in s["bar"]):
        return "strip"
    return "teks"


def kolom_harga(t):
    """Kolom harga tabel: kelompok rentang-x sel harga. -> [(x0, x1, n sel harga)] urut kiri ke kanan."""
    P = [s for s in t["sel"] if s["jenis"] == "harga"]
    kol = []
    for s in sorted(P, key=lambda s: s["x0"]):
        for k in kol:
            ov = min(k["x1"], s["x1"]) - max(k["x0"], s["x0"])
            if ov > 0.6 * min(k["x1"] - k["x0"], s["x1"] - s["x0"]) and abs(k["k0"] - s["k0"]) + abs(k["k1"] - s["k1"]) <= 1:
                k["s"].append(s)
                k["x0"], k["x1"] = float(np.median([a["x0"] for a in k["s"]])), float(np.median([a["x1"] for a in k["s"]]))
                break
        else:
            kol.append(dict(x0=s["x0"], x1=s["x1"], k0=s["k0"], k1=s["k1"], s=[s]))
    # kolom dengan isi harga minoritas dibanding teks di rentang itu bukan kolom harga (mis. tahun di kolom nama)
    out = []
    for k in kol:
        teks = [s for s in t["sel"] if s["jenis"] == "teks" and s["k0"] >= k["k0"] and s["k1"] <= k["k1"] and s["b0"] >= min(a["b0"] for a in k["s"])]
        if len(k["s"]) >= 0.5 * len(teks):
            out.append(k)
    out.sort(key=lambda k: k["x0"])
    # kolom tumpang-tindih yang tidak pernah terisi di baris yang sama = satu kolom (dua tabel yang letaknya bergeser)
    i = 0
    while i < len(out):
        j = i + 1
        while j < len(out):
            a, b = out[i], out[j]
            ov = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
            bersama = any(s["b0"] < r["b1"] and r["b0"] < s["b1"] for s in a["s"] for r in b["s"])
            if ov >= 0.6 * min(a["x1"] - a["x0"], b["x1"] - b["x0"]) and not bersama:
                a["s"] += b["s"]
                big = a if len(a["s"]) >= 2 * len(b["s"]) else None
                if big is None:
                    a["x0"], a["x1"] = float(np.median([s["x0"] for s in a["s"]])), float(np.median([s["x1"] for s in a["s"]]))
                del out[j]
            else:
                j += 1
        i += 1
    return sorted(out, key=lambda k: k["x0"])


def tarif_kecil(t, kh):
    """Sel di kolom harga yang hanya berisi 2-3 digit, pada baris yang semua sel harganya sekecil itu -> harga."""
    for k in kh:
        for s in t["sel"]:
            if s["jenis"] != "teks" or len(s["bar"]) != 1 or min(s["x1"], k["x1"]) - max(s["x0"], k["x0"]) < 0.7 * (k["x1"] - k["x0"]):
                continue
            m = re.fullmatch(r"(?i)\W*(?:rp\.?\s*)?(\d{2,3})(?:,-|,00|\.-|-)?\W*", teks_baris(s["bar"][0]))
            if m and int(m.group(1)) >= 20 and len(s["bar"][0]["b"]) == 1:
                s["bar"][0]["b"][0]["kecil"] = int(m.group(1))
                s["jenis"] = "harga"
                k["s"].append(s)


def pulihkan_harga(t, kh):
    """Harga yang terjebak di sel teks padahal letaknya di kolom harga: garis tegak yang terputus menyatukan sel nama dengan sel
    harganya ("Gizi Klinis 20.000"), atau harga diikuti keterangan di sel yang sama ("750.000 maksimal 15/klp"). Kotak harganya
    dipindahkan menjadi sel harga kolom itu; sisanya tetap teks."""
    Y = t["Y"]
    # satu sel harga memuat harga beberapa kolom karena garis tegaknya terputus ("300.000 270.000 245.000 225.000")
    for s in [s for s in t["sel"] if s["jenis"] == "harga" and sum(s["x0"] - 3 < (k["x0"] + k["x1"]) / 2 < s["x1"] + 3 for k in kh) >= 2]:
        bagi = []
        for g in s["bar"]:
            for v, b in harga_baris(g) or []:
                k = next((k for k in kh if k["x0"] - 3 < (b["x0"] + b["x1"]) / 2 < k["x1"] + 3), None)
                bagi.append((g, b, k))
        if len(bagi) < 2 or any(k is None for _, _, k in bagi) or len({id(k) for _, _, k in bagi}) < 2 or len(s["bar"]) > 1 and len({(id(k), round(g["yc"])) for g, _, k in bagi}) < len(bagi):
            continue
        t["sel"].remove(s)
        for k in kh:
            k["s"] = [a for a in k["s"] if a is not s]
        for g, b, k in bagi:
            r = next((r for r in range(s["b0"], s["b1"]) if Y[r] <= b["yc"] < Y[r + 1]), s["b0"]) if len(s["bar"]) > 1 else None
            a = {**s, "x0": k["x0"], "x1": k["x1"], "k0": k["k0"], "k1": k["k1"], "bar": [{**g, "b": [b], "x0": b["x0"], "x1": b["x1"], "t": b["t"]}]}
            if r is not None:
                a.update(b0=r, b1=r + 1, y0=Y[r], y1=Y[r + 1])
            t["sel"].append(a)
            k["s"].append(a)
    for s in [s for s in t["sel"] if s["jenis"] == "teks" and s["bar"]]:
        diambil = False
        for g in list(s["bar"]):
            for b in list(g["b"]):
                h, sisa = ST.harga_dari(ST.angka_rapi(b["t"]))
                if h is None or h < 500 or len(re.sub(r"[^A-Za-z]", "", sisa)) > 14 or not re.search(r"\d[.,]\s?\d{3}", b["t"]):
                    continue
                xc = (b["x0"] + b["x1"]) / 2
                k = next((k for k in kh if k["x0"] - 3 < xc < k["x1"] + 3), None)
                if k is None or b["x1"] - b["x0"] > 1.15 * (k["x1"] - k["x0"]):
                    continue
                r = next((r for r in range(s["b0"], s["b1"]) if Y[r] <= b["yc"] < Y[r + 1]), s["b0"])
                if any(a["jenis"] == "harga" and a["b0"] <= r < a["b1"] and min(a["x1"], k["x1"]) - max(a["x0"], k["x0"]) > 0.5 * (k["x1"] - k["x0"]) for a in t["sel"]):
                    continue
                g["b"].remove(b)
                a = {**s, "x0": k["x0"], "x1": k["x1"], "k0": k["k0"], "k1": k["k1"], "b0": r, "b1": r + 1, "y0": Y[r], "y1": Y[r + 1], "jenis": "harga",
                     "bar": [{**g, "b": [b], "x0": b["x0"], "x1": b["x1"], "t": b["t"]}]}
                t["sel"].append(a)
                k["s"].append(a)
                diambil = True
        if diambil:
            for g in s["bar"]:
                if g["b"]:
                    g["t"] = teks_baris(g)
                    g["x0"], g["x1"] = min(b["x0"] for b in g["b"]), max(b["x1"] for b in g["b"])
            s["bar"] = [g for g in s["bar"] if g["b"]]
            if s["x0"] < kh[0]["x0"] - 4 < s["x1"]:
                s["x1"], s["k1"] = kh[0]["x0"], kh[0]["k0"]
            if not s["bar"]:
                s["jenis"] = ""


def skor_tabel(H):
    """Mutu himpunan garis: +1 tiap sel berisi tepat satu harga yang punya teks nama sebaris; harga dalam sel bertumpuk
    dihitung sedikit, pecahan sel kosong mengurangi."""
    n = 0.0
    kosong = 0
    for t in H["tabel"]:
        for s in t["sel"]:
            s["jenis"] = jenis_sel(s)
        for s in t["sel"]:
            if s["jenis"] != "harga":
                continue
            nh = sum(len(harga_baris(g) or []) for g in s["bar"])
            nama = [a for a in t["sel"] if a["x1"] <= s["x0"] + 2 and a["jenis"] == "teks" and a["b0"] < s["b1"] and a["b1"] > s["b0"]
                    and not NOMOR.match(teks_baris(a["bar"][0]))]
            if nh == 1:
                n += 1.0 if nama else 0.3
                # kolom nomor/kode/satuan yang terpisah dari nama = struktur lebih lengkap
                kiri = {a["k0"] for a in t["sel"] if a["x1"] <= s["x0"] + 2 and a["jenis"] == "teks" and a["b0"] < s["b1"] and a["b1"] > s["b0"]}
                n += 0.1 * min(3, max(0, len(kiri) - 1))
            else:
                n += 0.15 * nh
        kosong += sum(not s["bar"] for s in t["sel"])
    return n - 0.01 * kosong


def saring_garis(B, h, v):
    """Buang garis palsu memakai kotak teks: garis tabel yang benar tidak menembus bagian dalam tulisan.
    Tegak: dibuang bila menembus tengah > 25% kotak yang setinggi jangkauannya (judul gabungan boleh ditembus sesekali).
    Datar: dibuang bila melewati tengah tinggi tulisan sepanjang > 35% panjangnya."""
    vb = []
    for g in v:
        kena = lewat = 0
        for b in B:
            if not (g[0] - 1 <= b["yc"] <= g[1] + 1):
                continue
            x = ST._y(g, b["yc"])
            if b["x0"] - 60 < x < b["x1"] + 60:
                lewat += 1
                # sisa 0,5 tinggi huruf di tepi kotak diabaikan: kotak OCR sering menyentuh garis
                if b["x0"] + 0.5 * b["h"] < x < b["x1"] - 0.5 * b["h"]:
                    kena += 1
        if kena >= 2 and kena > 0.25 * max(lewat, 1):
            continue
        vb.append(g)
    hb = []
    for g in h:
        tembus = 0.0
        for b in B:
            a, c = max(b["x0"], g[0]), min(b["x1"], g[1])
            if c - a < 0.3 * (b["x1"] - b["x0"]):
                continue
            if abs(ST._y(g, (a + c) / 2) - b["yc"]) < 0.22 * b["h"]:
                tembus += c - a
        if tembus > 0.35 * (g[1] - g[0]):
            continue
        hb.append(g)
    return hb, vb


def pilih(d, garis=None):
    """Struktur halaman dengan himpunan garis terbaik. garis = {"<ambang>": {h, v}} dari garis_halaman.py.
    Garis datar dipilih dulu (garis tegak dari OCR), lalu garis tegak dengan garis datar terpilih."""
    B = ST.kotak(d)
    hs, vs = [d["h"]], [d["v"]]
    for g in (garis or {}).values():
        if g["h"] not in hs:
            hs.append(g["h"])
        if g["v"] not in vs:
            vs.append(g["v"])
    hs = [saring_garis(B, h, [])[0] for h in hs]
    vs = [saring_garis(B, [], v)[1] for v in vs]
    vs += [vs[0] + w for w in vs[1:]]                   # gabungan garis tegak dua cara
    best = None

    def coba(h, v):
        nonlocal best
        H = ST.halaman({**d, "h": h, "v": v}, B)
        sk = skor_tabel(H)
        if best is None or sk > best[0] + 0.3:
            best = (sk, H, h, v)
    for h in hs:
        coba(h, vs[0])
    h = best[2]
    for v in vs[1:]:
        coba(h, v)
    best[1]["garis"] = [best[2], best[3]]
    return best[1]


def peran_kolom(t, kh):
    """Peran sel bukan harga menurut kolomnya: {(k0, k1): 'no' | 'kode' | 'satuan' | 'kelas' | 'nama'}."""
    grup = {}
    for s in t["sel"]:
        if s["jenis"] == "teks":
            grup.setdefault((s["k0"], s["k1"]), []).append(s)
    px = min((k["x0"] for k in kh), default=1e9)
    out = {}
    for g, ss in grup.items():
        isi = [ST.gabung_teks(s["bar"]) for s in ss if s["b0"] >= t["b_data"]]
        kep = [ST.gabung_teks(s["bar"]) for s in ss if s["b0"] < t["b_data"]]
        judul = " ".join(kep)
        if not isi:
            out[g] = "nama"
            continue
        f = lambda rx: sum(bool(rx.match(x)) for x in isi) / len(isi)  # noqa: E731
        lebar = np.median([s["x1"] - s["x0"] for s in ss])
        if (re.search(r"(?i)\bkode\b|\bcode\b", judul) and f(KODE) >= 0.4) or (f(KODE) >= 0.7 and not f(NOMOR) >= 0.7):
            out[g] = "kode"
        elif f(KELAS) >= 0.7 and len(isi) >= 2 and not (re.search(r"(?i)\bno\b", judul) or ss[0]["k0"] == 0 and lebar < 45):
            out[g] = "kelas"
        elif f(NOMOR) >= 0.7 and lebar < 70:
            out[g] = "no"
        elif (re.search(r"(?i)\bsatuan\b|\bunit\b|\bket", judul) or f(SATUAN) >= 0.7) and ss[0]["x0"] > t["x0"] + 0.2 * (px - t["x0"]):
            out[g] = "satuan"
        else:
            out[g] = "nama"
    # kolom satuan selalu di kanan kolom nama; tanpa kolom nama, kolom teks terlebar adalah nama
    if not any(p == "nama" for p in out.values()):
        calon = [g for g, p in out.items() if p in ("satuan", "kode", "kelas")]
        if calon:
            out[max(calon, key=lambda g: np.median([s["x1"] - s["x0"] for s in grup[g]]))] = "nama"
    kiri_nama = min((g[0] for g, p in out.items() if p == "nama"), default=0)
    for g, p in list(out.items()):
        if p == "satuan" and g[0] <= kiri_nama:
            out[g] = "nama"
        # kolom angka di kanan nama (jarak km, jumlah tempat tidur) bukan kolom nomor
        if p == "no" and g[0] > kiri_nama and any(q == "nama" for q in out.values()):
            out[g] = "angka"
    return out


KEPALA = re.compile(r"(?i)\b(no|nomor|jenis|uraian|pelayanan|tindakan|pemeriksaan|tarif|tarip|jasa|sarana|jumlah|total|kelas|klas|satuan|kode|biaya|bhp|bahan|"
                    r"komponen|nama|layanan|deskripsi|keterangan|harga|besaran|rp|retribusi|kegiatan|vip|reguler|eksekutif|executive)\b")


def bagi_sel_harga(t):
    """Sel harga yang memuat beberapa harga karena garis datarnya pudar, padahal kolom lain punya garis di antaranya: dipecah
    menurut baris kolom lain (tiap harga jatuh di baris yang berbeda)."""
    Y = t["Y"]
    for s in [s for s in t["sel"] if s["jenis"] == "harga" and len(s["bar"]) >= 2 and s["b1"] - s["b0"] >= 2]:
        per = {}
        for g in s["bar"]:
            r = next((r for r in range(s["b0"], s["b1"]) if Y[r] <= g["yc"] < Y[r + 1]), None)
            per.setdefault(r, []).append(g)
        if None in per or any(len(v) > 1 for v in per.values()):
            continue
        t["sel"].remove(s)
        R = sorted(per)
        for i, r in enumerate(R):                       # baris kosong di antaranya ikut harga di atasnya
            b1 = R[i + 1] if i + 1 < len(R) else s["b1"]
            b0 = s["b0"] if i == 0 else r
            # baris kosong yang punya teks sendiri di kolom lain tidak ditelan
            b1 = next((b for b in range(r + 1, b1) if any(a is not s and a["bar"] and a["b0"] == b for a in t["sel"])), b1)
            b0 = r if i == 0 and any(a is not s and a["bar"] and b0 < a["b0"] <= r for a in t["sel"]) else b0
            t["sel"].append({**s, "b0": b0, "b1": b1, "y0": Y[b0], "y1": Y[b1], "bar": per[r]})


def bagi_sel_nama(t, P, b_data, px, milik):
    """Sel nama/nomor yang mencakup beberapa baris harga karena garis di antaranya tak terbaca: bila tiap baris harga punya
    baris teksnya sendiri di sel itu (dan tidak ada sel teks lain di kanannya), selnya dipecah per baris harga."""
    blok = sorted({(s["b0"], s["b1"]) for s in P})
    if not blok:
        return
    Y = t["Y"]
    # sel yang membentang sepanjang tabel tetapi isinya daftar bernomor beberapa baris saja ("157 Sediaan Jamur", "158 Sedimen",
    # ...): tiap butir dikembalikan ke baris harganya sendiri, bukan menjadi induk baris-baris di atasnya
    for s in [s for s in t["sel"] if s["jenis"] == "teks" and id(s) not in milik and s["x1"] <= px + 4 and len(s["bar"]) >= 2 and s["b1"] - s["b0"] >= 4 and s["b0"] >= b_data]:
        n = [re.match(r"^\W*(\d{1,3})\W+\S", teks_baris(g)) for g in s["bar"]]
        if not all(n) or any(int(b.group(1)) != int(a.group(1)) + 1 for a, b in zip(n, n[1:])):
            continue
        per = {}
        for g in s["bar"]:
            per.setdefault(next((b for b in blok if Y[b[0]] <= g["yc"] < Y[b[1]]), None), []).append(g)
        if None in per or len(per) < 2:
            continue
        t["sel"].remove(s)
        t["sel"] += [{**s, "b0": a, "b1": b, "y0": Y[a], "y1": Y[b], "bar": v} for (a, b), v in per.items()]
    # sel yang memuat hampir semua baris tabel (garis datar di kolom nama pudar): dipecah mengikuti garis baris kolom harga
    for s in [s for s in t["sel"] if s["jenis"] == "teks" and id(s) not in milik and s["x0"] < px and s["x1"] <= px + 4 and len(s["bar"]) >= 3 and s["b1"] - s["b0"] >= 3]:
        per = {}
        for g in s["bar"]:
            r = next((r for r in range(s["b0"], s["b1"]) if Y[r] <= g["yc"] < Y[r + 1]), None)
            if r is not None:
                per.setdefault(r, []).append(g)
        n_baris = s["b1"] - s["b0"]
        hr = [b for b in blok if b[0] >= s["b0"] and b[1] <= s["b1"]]
        luput = sum(not any(b[0] <= r < b[1] for r in per) for b in hr)
        if len(per) < 0.5 * n_baris or luput > 0.25 * max(len(hr), 1) or len(hr) < 2:
            continue
        t["sel"].remove(s)
        for r, v in per.items():
            a = {**s, "b0": r, "b1": r + 1, "y0": Y[r], "y1": Y[r + 1], "bar": v}
            a["jenis"] = jenis_sel(a) if r < b_data else "teks"
            t["sel"].append(a)
    for s in [s for s in t["sel"] if s["jenis"] == "teks" and id(s) not in milik and s["x1"] <= px + 4 and len(s["bar"]) >= 2 and s["b1"] - s["b0"] >= 2
              and s["b0"] >= b_data]:
        # baris harga di dalam rentang sel ini (blok terhalus, tidak tumpang-tindih)
        dalam = [b for b in blok if b[0] >= s["b0"] and b[1] <= s["b1"]]
        dalam = [b for b in dalam if not any(c != b and c[0] >= b[0] and c[1] <= b[1] for c in dalam)]
        if len(dalam) < 2:
            continue
        if any(a is not s and a["jenis"] == "teks" and a["x0"] >= s["x1"] - 2 and a["x1"] <= px + 4 and a["b0"] < s["b1"] and a["b1"] > s["b0"]
               and not NOMOR.match(ST.gabung_teks(a["bar"])) and not SATUAN.match(ST.gabung_teks(a["bar"])) for a in t["sel"]):
            continue
        Y = t["Y"]
        isi = [[g for g in s["bar"] if Y[a] <= g["yc"] < Y[b]] for a, b in dalam]
        if not all(isi) or sum(map(len, isi)) < len(s["bar"]):
            continue
        n_huruf = [len(re.sub(r"[^A-Za-z0-9]", "", "".join(teks_baris(g) for g in v))) for v in isi]
        if min(n_huruf) < 1:
            continue
        # lanjutan kalimat (baris berikut diawali huruf kecil / kurung) menandakan satu nama yang melipat, bukan dua nama
        if any(re.match(r"^\W*[a-z]{2}", teks_baris(v[0])) and not re.match(r"^\W*[a-z]{2}", teks_baris(isi[0][0])) for v in isi[1:]):
            continue
        for (a, b), v in zip(dalam[1:], isi[1:]):
            t["sel"].append({**s, "b0": a, "b1": b, "y0": Y[a], "y1": Y[b], "bar": v, "jenis": "teks"})
        a, b = dalam[0]
        s.update(b0=s["b0"], b1=b, y1=Y[b], bar=isi[0])


def nomor_sel(s, Y1):
    """Isi sel nomor untuk baris yang berakhir di Y1. Sel nomor yang membentang ke bawah karena garisnya tak terbaca: nomor yang
    tertulis di bawah baris ini ("XI" di samping judul bagian berikutnya) bukan nomor baris ini. Nomor yang memang ditulis di tengah
    sel gabungan tetap berlaku untuk seluruh selnya."""
    yc = s["bar"][0]["yc"] if s["bar"] else 0
    p = (yc - s["y0"]) / max(s["y1"] - s["y0"], 1)
    if s["b1"] - s["b0"] >= 3 and yc > Y1 + 1 and not 0.38 <= p <= 0.62:
        return ""
    return ST.gabung_teks(s["bar"])


def baca_tabel(t):
    """Baris tarif satu tabel. Menambah t: kh (kolom harga), b_data (baris data pertama), kepala (teks judul per kolom harga).
    -> list dict(jenis='data'|'judul'|'kepala', y0, y1, no, kode, satuan, nama=[teks kiri ke kanan], kelas, harga={j: (nilai, kotak)},
       tanda=set)."""
    for s in t["sel"]:
        s["jenis"] = jenis_sel(s)
    bagi_sel_harga(t)
    kh = kolom_harga(t)
    tarif_kecil(t, kh)
    pulihkan_harga(t, kh)
    t["kh"] = [(round(k["x0"], 1), round(k["x1"], 1)) for k in kh]
    nb = len(t["Y"]) - 1
    milik = {id(s): j for j, k in enumerate(kh) for s in k["s"]}
    P = [s for s in t["sel"] if id(s) in milik]
    b0 = min((s["b0"] for s in P), default=nb)
    # baris kepala: sebelum baris harga pertama, mundur melewati baris judul bagian yang tidak memuat kata kepala tabel
    kepala_sampai = 0
    for b in range(0, b0):
        tx = " ".join(ST.gabung_teks(s["bar"]) for s in t["sel"] if s["b0"] <= b < s["b1"])
        di_harga = any(s["jenis"] == "teks" and kh and s["x1"] > kh[0]["x0"] + 4 and s["b0"] <= b < s["b1"] for s in t["sel"])
        nomor_kolom = len(re.findall(r"\b\d{1,2}\b", tx)) >= 3 and not re.search(r"[A-Za-z]{3}", tx)
        if (di_harga and KEPALA.search(tx)) or nomor_kolom or (b == 0 and len(KEPALA.findall(tx)) >= 2):
            kepala_sampai = b + 1
    # judul bagian selebar tabel di daerah kepala ("2. UNIT LAYANAN FISIOTERAPI" tepat di bawah judul kolom): tetap baris judul
    W = t["X"][-1] - t["X"][0]
    judul_atas = []
    for b in range(kepala_sampai):
        sel = [s for s in t["sel"] if s["b0"] <= b < s["b1"] and s["jenis"] == "teks" and s["bar"]]
        if len(sel) == 1 and sel[0]["b0"] == b and sel[0]["x1"] - sel[0]["x0"] > 0.75 * W:
            tx = ST.gabung_teks(sel[0]["bar"])
            if len(re.sub(r"[^A-Za-z]", "", tx)) >= 6 and not re.match(r"(?i)^\W*(?:catatan|keterangan|no\b|nomor\b|uraian|jenis\s+\w+\W*$)", tx):
                judul_atas.append(dict(jenis="judul", y0=t["Y"][b], y1=t["Y"][b + 1], no="", nama=[tx], ket=[], tanda=set(), kn=kotak_sel(sel)))
                sel[0]["jenis"] = "judul_kepala"
    t["b_data"] = kepala_sampai
    # sel yang mulai di kepala tetapi turun ke baris data (garis bawah judul tak terbaca): baris teks di bawah batas kepala
    # dipindah ke sel tersendiri supaya nama baris pertama tidak menempel di judul
    if 0 < kepala_sampai < nb:
        for s in [s for s in t["sel"] if s["b0"] < kepala_sampai < s["b1"] and s["bar"] and id(s) not in milik]:
            yb = t["Y"][kepala_sampai]
            bawah = [g for g in s["bar"] if g["yc"] > yb]
            if bawah:
                baru = {**s, "b0": kepala_sampai, "y0": yb, "bar": bawah}
                s["bar"], s["b1"], s["y1"] = [g for g in s["bar"] if g["yc"] <= yb], kepala_sampai, yb
                baru["jenis"], s["jenis"] = jenis_sel(baru), jenis_sel(s)
                # sel sisa bisa memuat beberapa baris nama: biarkan utuh bila hanya satu baris harga di rentangnya
                t["sel"].append(baru)
    bagi_sel_nama(t, P, kepala_sampai, px=kh[0]["x0"] if kh else 1e9, milik=milik)
    # label kolom harga dari sel kepala yang menutupi kolomnya, atas ke bawah
    t["kepala"] = []
    for k in kh:
        lab = []
        for s in sorted((s for s in t["sel"] if s["b0"] < kepala_sampai and s["jenis"] in ("teks",)), key=lambda s: (s["b0"], s["k0"])):
            ov = min(k["x1"], s["x1"]) - max(k["x0"], s["x0"])
            if ov >= 0.5 * (k["x1"] - k["x0"]):
                tx = ST.gabung_teks(s["bar"])
                if tx and not re.fullmatch(r"[\W\d]{1,5}", tx):
                    lab.append(tx)
        t["kepala"].append(lab)
    t["kepala_kiri"] = [ST.gabung_teks(s["bar"]) for s in sorted(t["sel"], key=lambda s: (s["b0"], s["k0"]))
                        if s["b0"] < kepala_sampai and s["jenis"] == "teks" and (not kh or s["x1"] <= kh[0]["x0"] + 4)]
    peran = peran_kolom(t, kh)
    pk = lambda s: peran.get((s["k0"], s["k1"]), "nama")  # noqa: E731
    baris = judul_atas
    # blok harga: baris terhalus berurutan dengan himpunan sel harga yang sama
    tutup = []
    for b in range(kepala_sampai, nb):
        tutup.append(frozenset(id(s) for s in P if s["b0"] <= b < s["b1"]))
    i = 0
    sudah_judul = set()
    px0 = kh[0]["x0"] if kh else 1e9
    while i < len(tutup):
        j = i + 1
        while j < len(tutup) and tutup[j] == tutup[i] and tutup[i]:
            j += 1
        r0, r1 = kepala_sampai + i, kepala_sampai + j
        # sel yang mulai di daerah kepala (judul "No.", "Jenis Tindakan" yang garis bawahnya tak terbaca) bukan isi baris
        sel_b = [s for s in t["sel"] if s["b0"] < r1 and s["b1"] > r0 and (s["b0"] >= kepala_sampai or kepala_sampai == 0)]
        ps = [s for s in sel_b if id(s) in tutup[i]]
        kiri = sorted((s for s in sel_b if s["jenis"] == "teks" and s["x0"] < px0 - 2 and id(s) not in milik), key=lambda s: (s["k0"], s["b0"]))
        ket = [ST.gabung_teks(s["bar"]) for s in sel_b if s["jenis"] == "teks" and s["x0"] >= px0 - 2 and id(s) not in milik]
        Y0, Y1 = t["Y"][r0], t["Y"][r1]
        if not ps:
            tx = [s for s in kiri if id(s) not in sudah_judul and s["b0"] >= r0]
            for s in tx:
                sudah_judul.add(id(s))
            lain = [x for x in ket if x]
            if tx or lain:
                baris.append(dict(jenis="judul", y0=Y0, y1=Y1, no=" ".join(ST.gabung_teks(s["bar"]) for s in tx if pk(s) == "no"),
                                  nama=[ST.gabung_teks(s["bar"]) for s in tx if pk(s) != "no"], ket=lain, tanda=set(), kno=kotak_sel([s for s in tx if pk(s) == "no"]),
                                  kn=kotak_sel([s for s in tx if pk(s) != "no"])))
            i = j
            continue
        banyak = max(len([h for g in s["bar"] for h in (harga_baris(g) or [])[:1]]) for s in ps)
        if banyak >= 2:
            baris += pecah_baris(t, ps, kiri, milik, pk, Y0, Y1, sudah_judul)
            i = j
            continue
        sisa = {}
        for s in sel_b:
            if s["jenis"] == "teks" and id(s) not in milik and s["x0"] >= px0 - 2:
                j_ = next((j for j, k in enumerate(kh) if min(s["x1"], k["x1"]) - max(s["x0"], k["x0"]) >= 0.7 * (k["x1"] - k["x0"])), None)
                if j_ is not None and s["x1"] - s["x0"] <= 1.6 * (kh[j_]["x1"] - kh[j_]["x0"]):
                    sisa[str(j_)] = ST.gabung_teks(s["bar"])
        harga = {}
        for s in ps:
            hs = [h for g in s["bar"] for h in (harga_baris(g) or [])]
            if hs:
                harga[milik[id(s)]] = hs[0]
        # sel kiri: dibedakan yang mencakup seluruh blok (nama / kelompok) dan yang lebih halus
        nama_s = [s for s in kiri if pk(s) in ("nama", "kelas")]
        halus = [s for s in nama_s if s["b1"] - s["b0"] < (r1 - r0) and s["b0"] >= r0 and s["b1"] <= r1]
        utuh = [s for s in nama_s if s not in halus]
        dasar = dict(jenis="data", y0=Y0, y1=Y1,
                     no=" ".join(x for x in (nomor_sel(s, Y1) for s in kiri if pk(s) == "no") if x),
                     kode=" ".join(ST.gabung_teks(s["bar"]) for s in kiri if pk(s) == "kode"),
                     satuan=" ".join(ST.gabung_teks(s["bar"]) for s in kiri if pk(s) == "satuan"), ket=ket, harga=harga, sisa=sisa, tanda=set(),
                     kno=kotak_sel([s for s in kiri if pk(s) == "no" and s["b0"] >= r0]))
        kelompok_s = [s for s in utuh if s["b1"] - s["b0"] > (r1 - r0) and any(a is not s and a["k0"] >= s["k1"] for a in utuh + halus)]
        for s in kelompok_s:
            if id(s) not in sudah_judul and s["b0"] >= r0 - 0:
                sudah_judul.add(id(s))
        induk = [ST.gabung_teks(s["bar"]) for s in sorted(kelompok_s, key=lambda s: s["k0"])]
        nama_utuh = [(ST.gabung_teks(s["bar"]), pk(s)) for s in utuh if s not in kelompok_s]
        if halus:
            # beberapa sel nama berbagi sel harga
            per_baris = {}
            for s in halus:
                per_baris.setdefault((s["b0"], s["b1"]), []).append(s)
            unit = [(k, [(ST.gabung_teks(s["bar"]), pk(s)) for s in sorted(v, key=lambda s: s["k0"])]) for k, v in sorted(per_baris.items())]
            semua_kelas = all(all(KELAS.match(x) for x, p in u if p != "no") for _, u in unit)
            if semua_kelas:
                for (a, b), u in unit:
                    baris.append({**dasar, "y0": t["Y"][a], "y1": t["Y"][b], "induk": induk + [x for x, _ in nama_utuh],
                                  "nama": [x for x, _ in u], "tanda": {"sel_harga_gabungan_kelas"},
                                  "kn": kotak_sel(utuh + per_baris[(a, b)])})
            else:
                # harga sejajar dengan satu sel nama -> nama itu; sel lain jadi rincian
                yh = float(np.median([h[1]["yc"] for h in harga.values()]))
                pas = [u for (a, b), u in unit if t["Y"][a] - 1 <= yh <= t["Y"][b] + 1]
                u0 = pas[0] if pas else unit[0][1]
                k0 = next(k for k, u in unit if u is u0)
                # baris nama di atas nama terpilih = judulnya ("Persalinan Fisiologis" di atas "1 Ditolong bidan"); di bawahnya = rincian
                atas = [(k, u) for k, u in unit if k[1] <= k0[0]]
                rinci = [" ".join(x for x, _ in u) for k, u in unit if u is not u0 and k[1] > k0[0]]
                for k, u in atas:
                    tj = " ".join(x for x, _ in u).strip()
                    if len(re.sub(r"[^A-Za-z]", "", tj)) >= 3:
                        baris.append(dict(jenis="judul", y0=t["Y"][k[0]], y1=t["Y"][k[1]], no="", nama=[tj], ket=[], tanda=set(), kn=kotak_sel(per_baris[k])))
                baris.append({**dasar, **(dict(y0=t["Y"][k0[0]]) if atas else {}), "induk": induk, "nama": [x for x, _ in nama_utuh] + [x for x, _ in u0], "rinci": rinci,
                              "tanda": {"sel_harga_gabungan"}, "kn": kotak_sel(utuh + per_baris[k0])})
        else:
            baris.append({**dasar, "induk": induk, "nama": [x for x, _ in nama_utuh], "kn": kotak_sel(utuh)})
        i = j
    return baris


def pecah_baris(t, ps, kiri, milik, pk, Y0, Y1, sudah_judul):
    """Blok tanpa garis baris: satu baris per tinggi harga. Baris teks nama dipasangkan ke harga yang sejajar; baris nama
    tanpa harga menjadi judul (berakhir ":" atau huruf besar semua) atau awal/lanjutan nama (tanda nama_bertingkat)."""
    L = []          # (yc, h, kolom, nilai, kotak)
    for s in ps:
        for g in s["bar"]:
            for v, b in (harga_baris(g) or []):
                L.append((b["yc"], b["h"], milik[id(s)], v, b))
    L.sort(key=lambda a: a[0])
    unit = []
    for yc, h, k, v, b in L:
        u = unit[-1] if unit else None
        if u is not None and abs(yc - u["yc"]) < 0.6 * max(h, u["h"]) and k not in u["harga"]:
            u["harga"][k] = (v, b)
            u["n"] += 1
            u["yc"] += (yc - u["yc"]) / u["n"]
        else:
            unit.append(dict(yc=yc, h=h, n=1, harga={k: (v, b)}, kiri=[]))
    bar = []
    for s in kiri:
        for g in s["bar"]:
            bar.append(dict(yc=g["yc"], h=g["y1"] - g["y0"], t=teks_baris(g), p=pk(s), k0=s["k0"], x0=g["x0"], x1=g["x1"], b=g["b"]))
    lepas = []
    for g in bar:
        u = min(unit, key=lambda u: abs(u["yc"] - g["yc"]))
        if abs(u["yc"] - g["yc"]) <= 0.55 * max(g["h"], u["h"]):
            u["kiri"].append(g)
        else:
            lepas.append(g)
    out = []
    acara = [(u["yc"], 1, u) for u in unit] + [(g["yc"], 0, g) for g in lepas]
    for yc, j, a in sorted(acara, key=lambda e: (e[0], e[1])):
        if j == 0:
            out.append(dict(jenis="judul", y0=a["yc"] - a["h"] / 2, y1=a["yc"] + a["h"] / 2, no="", nama=[a["t"]], ket=[], k0=a["k0"],
                            x0=a["x0"], tanda={"tanpa_garis"}, kn=a["b"]))
        else:
            ks = sorted(a["kiri"], key=lambda g: (g["k0"], g["x0"]))
            out.append(dict(jenis="data", y0=a["yc"] - a["h"] / 2, y1=a["yc"] + a["h"] / 2, no=" ".join(g["t"] for g in ks if g["p"] == "no"),
                            kode=" ".join(g["t"] for g in ks if g["p"] == "kode"), satuan=" ".join(g["t"] for g in ks if g["p"] == "satuan"),
                            nama=[g["t"] for g in ks if g["p"] in ("nama", "kelas")], induk=[], ket=[], harga=a["harga"],
                            k0=min((g["k0"] for g in ks if g["p"] in ("nama", "kelas")), default=0),
                            x0=min((g["x0"] for g in ks if g["p"] in ("nama", "kelas")), default=0), tanda={"tanpa_garis"},
                            kn=[b for g in ks if g["p"] in ("nama", "kelas") for b in g["b"]]))
    return out


def baca_bebas(bs):
    """Teks di luar tabel -> baris menurut tinggi: dict(jenis, y0, y1, x0, nama, harga={j: ...}). Harga dikenali di ujung kanan."""
    bar = []
    for b in sorted(bs, key=lambda b: b["yc"]):
        for g in reversed(bar[-6:]):
            if abs(g["yc"] - b["yc"]) < 0.5 * min(g["h"], b["h"]) + 0.5 and not any(min(x["x1"], b["x1"]) - max(x["x0"], b["x0"]) > 0.3 * (b["x1"] - b["x0"])
                                                                                     for x in g["b"]):
                g["b"].append(b)
                g["yc"] = float(np.mean([x["yc"] for x in g["b"]]))
                break
        else:
            bar.append(dict(yc=b["yc"], h=b["h"], b=[b]))
    out = []
    for g in sorted(bar, key=lambda g: g["yc"]):
        ks = sorted(g["b"], key=lambda b: b["x0"])
        hs = []
        while ks:
            b = ks[-1]
            if re.fullmatch(r"(?i)[\W_]*(?:rp|r p)?[\W_]*", b["t"]):
                ks.pop()
                continue
            h, sisa = ST.harga_dari(ST.angka_rapi(b["t"]))
            if h is None or h < 100:
                break
            hs.insert(0, (h, b, sisa))
            ks.pop()
        t = " ".join(b["t"] for b in ks).strip()
        y0, y1 = g["yc"] - g["h"] / 2, g["yc"] + g["h"] / 2
        x0, x1 = min(b["x0"] for b in g["b"]), max(b["x1"] for b in g["b"])
        if hs and len(re.sub(r"[^A-Za-z]", "", t)) >= 0:
            out.append(dict(jenis="data", y0=y0, y1=y1, x0=x0, x1=x1, no="", kode="", satuan=" ".join(s for _, _, s in hs if s), nama=[t] if t else [], induk=[], ket=[],
                            harga={j: (h, b) for j, (h, b, _) in enumerate(hs)}, tanda={"bebas"}, kn=ks))
        elif t:
            out.append(dict(jenis="judul", y0=y0, y1=y1, x0=x0, x1=x1, no="", nama=[t], ket=[], tanda={"bebas"}, kn=ks))
    return out


def baca_baris_teks(d, B, nk):
    """Halaman dengan garis tabel rusak: baris = kotak teks setinggi (kemiringan halaman dikoreksi), kolom harga = nk kelompok
    kotak harga paling kanan. -> satu bagian 'tabel' seperti keluaran kumpul_baris (nama, nomor, harga per kolom)."""
    W = d["w"]
    P = []
    for b in B:
        h, sisa = ST.harga_dari(ST.angka_rapi(b["t"]))
        if h is not None and h >= 100 and b["x0"] > 0.5 * W and len(re.sub(r"[^A-Za-z]", "", sisa)) <= 3 and (h >= 1000 or re.fullmatch(r"\W*\d{3}\W*", b["t"])):
            P.append((b, h))
    if len(P) < 3:
        return None
    # kolom harga menurut tepi kanan (angka rata kanan)
    xs = sorted(b["x1"] for b, _ in P)
    potong = sorted(sorted(((xs[i + 1] - xs[i], (xs[i + 1] + xs[i]) / 2) for i in range(len(xs) - 1)), reverse=True)[:nk - 1], key=lambda a: a[1])
    batas = [0] + [x for _, x in potong] + [1e9]
    kolom = lambda b: next(j for j in range(nk) if batas[j] <= b["x1"] < batas[j + 1])  # noqa: E731
    kh = []
    for j in range(nk):
        k = [b for b, _ in P if kolom(b) == j]
        kh.append((float(np.percentile([b["x0"] for b in k], 5)) - 3, float(np.percentile([b["x1"] for b in k], 95)) + 3))
    idp = {id(b): (kolom(b), h) for b, h in P}
    N = [b for b in B if id(b) not in idp]
    # kemiringan: geser y sebanding x supaya paling banyak harga sejajar dengan teks nama
    Ny = np.array([[(b["x0"] + b["x1"]) / 2, b["yc"]] for b in N if b["x1"] < kh[0][0] + 10 and len(re.sub(r"[^A-Za-z]", "", b["t"])) >= 3] or [[0, -1e6]])
    best = (-1, 0.0)
    for m in np.linspace(-0.04, 0.04, 81):
        ny = Ny[:, 1] - m * Ny[:, 0]
        sk = sum(np.exp(-(np.min(np.abs(ny - (b["yc"] - m * (b["x0"] + b["x1"]) / 2))) / 2.0) ** 2) for b, _ in P)
        if sk > best[0]:
            best = (sk, m)
    m = best[1]
    yy = lambda b: b["yc"] - m * (b["x0"] + b["x1"]) / 2  # noqa: E731
    baris = []
    for b in sorted(B, key=yy):
        if baris and abs(yy(b) - baris[-1]["y"]) < 0.42 * max(b["h"], baris[-1]["h"]) + 0.8:
            r = baris[-1]
            r["b"].append(b)
            r["y"] = float(np.mean([yy(x) for x in r["b"]]))
        else:
            baris.append(dict(y=yy(b), h=b["h"], b=[b]))
    out = []
    for r in baris:
        ks = sorted(r["b"], key=lambda b: b["x0"])
        harga = {}
        for b in ks:
            if id(b) in idp:
                harga.setdefault(idp[id(b)][0], (idp[id(b)][1], b))
        kiri = [b for b in ks if id(b) not in idp and b["x0"] < kh[0][0]]
        ket = [b["t"] for b in ks if id(b) not in idp and b["x0"] >= kh[0][0]]
        t = " ".join(b["t"] for b in kiri).strip()
        y0, y1 = min(b["y0"] for b in ks), max(b["y1"] for b in ks)
        if not harga and (len(KEPALA.findall(t + " " + " ".join(ket))) >= 2 and len(t) < 60 or not t):
            continue
        no = ""
        mm = re.match(r"^\s*(\d{1,3}|[A-Z])\s*[.)]?\s+(?=\S)", t)
        if mm:
            no, t = mm.group(1), t[mm.end():]
        elif NOMOR.match(t) and harga:
            no, t = t, ""
        out.append(dict(jenis="data" if harga else "judul", y0=y0, y1=y1, no=no, kode="", satuan="", nama=[t] if t else [], induk=[], ket=ket, harga=harga, tanda={"baris_teks"}, kn=kiri))
    # baris nama tanpa nomor dan tanpa harga tepat di bawah baris berharga = lanjutan nama (huruf kecil / kurung)
    i = 1
    while i < len(out):
        a, b = out[i - 1], out[i]
        if b["jenis"] == "judul" and not b["no"] and a["jenis"] == "data" and b["nama"] and re.match(r"^\W*[a-z(]", b["nama"][0]) and b["y0"] - a["y1"] < 6:
            a["nama"] = [" ".join(a["nama"] + b["nama"])]
            a["kn"] = a["kn"] + b["kn"]
            del out[i]
        else:
            i += 1
    return dict(x0=min(b["x0"] for b in B), x1=max(b["x1"] for b in B), y0=min(r["y0"] for r in out), y1=max(r["y1"] for r in out), kh=kh, kepala=[[] for _ in kh],
                kepala_kiri=[], X=[], Y=[0], baris=out)
