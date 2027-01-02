"""Struktur tabel halaman scan: dari kotak teks + garis tabel (ocr_ppocr.py) menjadi sel, baris, dan kolom.

Langkah per halaman (koordinat halaman lurus, pt):
1. kotak(): teks sepakat per kotak dari 2-3 mesin (sepakati) beserta statusnya.
2. sel(): garis tabel digambar ulang di kanvas (ujung garis dipanjangkan sedikit, celah garis pudar disambung bila
   ujung celah bukan di garis kolom). Daerah kosong yang tertutup garis = sel; teks masuk sel menurut titik tengahnya.
   Jaringan garis yang tersambung = satu tabel.
3. matriks(): batas baris dan kolom tabel = kumpulan tepi sel; tiap sel menempati satu atau lebih baris/kolom (sel gabungan).
"""
import re

import numpy as np

KOSAKATA = None


def ribuan_utuh(s):
    """Pemisah ribuan yang tidak tercetak atau tidak terbaca: "7.500000" -> "7.500.000", "1600.000" -> "1.600.000", "1000 000"."""
    m = re.match(r"^\d[\d.,:;'· ]*\d(?!\d)", s)
    if not m:
        return s
    a = re.sub(r"[.,]\s?00$", "", m.group(0)) if re.search(r"\d{3}[.,]\s?00$", m.group(0)) else m.group(0)
    g = re.split(r"[^\d]+", a)
    if len(g) < 2 or any(len(x) not in (3, 6) for x in g[1:]) or len(g[0]) > 4:
        return s
    if len(g[0]) == 4 and not (len(g) == 2 and (g[1] == "000" or re.match(r"^\d{4}\s?[.,]", a))):
        return s
    if len(g[0]) < 4 and all(len(x) == 3 for x in g[1:]):
        return s
    return f"{int(''.join(g)):,}".replace(",", ".") + s[len(a):]


def harga_dari(t):
    """Harga rupiah dari satu teks kotak: "Rp.2.250.000,00", "70,000", "25.000,-", "4 500", "2800", "Rp. 50.000/film".
    -> (nilai int, sisa teks) atau (None, teks)."""
    s = t.strip()
    s = re.sub(r"(?i)^\W*(?:r\s*\.?\s*p|rp|bp|kp|ro)\s*[.,:;]?\s*(?=[\dOoIl|])", "", s)
    s = re.sub(r"^[|\[\](){}:;,.'\"\-_~=\s]+", "", s)
    s = ribuan_utuh(s)
    m = re.match(r"^(\d{1,3}(?:\s?[.,:;'·]{1,2}\s?\d{3}|\s\d{3})+|\d{4,9})(?:\s?[.,]\s?(?:00|0o|o0|oo)(?!\d)|,0(?!\d)|\s?[.,]?\s?[-–—=]+)?(.*)$", s, re.I)
    if not m:
        # tarif di bawah seribu yang ditulis lengkap dengan Rp dan sen: "Rp.300,00/liter/menit"
        # "Rp.540.00,00": PDF salah ketik, satu nol kurang (540.000)
        k = re.match(r"(?i)^\W*rp\W*(\d{1,3})\.00,00(?!\d)(.*)$", t.strip())
        if k:
            return int(k.group(1)) * 1000, k.group(2).strip(" .,|]})[({'\"-_:;~")
        k = re.match(r"(?i)^\W*rp\W*(\d{3})[.,]00(?!\d)(.*)$", t.strip())
        return (int(k.group(1)), k.group(2).strip(" .,|]})[({'\"-_:;~")) if k else (None, t)
    sisa = m.group(2).strip(" .,|]})[({'\"-_:;~")
    return int(re.sub(r"\D", "", m.group(1))), sisa


POTONG = re.compile(r"^\s*(?:rp\.?\s*)?(\d{1,3}(?:([.,])\d{3})+)\2(\d{1,2})\s*$", re.I)


def lengkapi_potong(t):
    """Angka yang digit belakangnya terpotong tepi sel: "11,221,90" -> "11.221.900" (pemisah terakhir sama dengan pemisah
    ribuan, jadi bukan desimal). -> teks lengkap atau None."""
    m = POTONG.match(t)
    if not m:
        return None
    v = int(re.sub(r"\D", "", m.group(1)) + m.group(3)) * 10 ** (3 - len(m.group(3)))
    return f"{v:,}".replace(",", ".")


def angka_rapi(t):
    """Huruf mirip angka di dalam teks yang jelas berupa angka: "1O.0OO" -> "10.000" (hanya bila >= 50% digit)."""
    s = t.strip()
    inti = re.sub(r"(?i)^rp\W*", "", s)
    d = sum(c.isdigit() for c in inti)
    al = sum(c.isalnum() for c in inti)
    if al and d >= 0.5 * al and re.fullmatch(r"[\dOoQDIl|SsBZz.,:; '\-–/]+", inti) and re.search(r"[OoQDIl|SsBZz]", inti):
        r = inti.translate(str.maketrans({"O": "0", "o": "0", "Q": "0", "D": "0", "I": "1", "l": "1", "|": "1", "S": "5", "s": "5",
                                          "B": "8", "Z": "2", "z": "2"}))
        if re.match(r"^\d{1,3}(?:[.,: ]\d{3})+", r):
            return r
    return t


def kunci(t):
    t = re.sub(r"[\s]", "", t).lower().replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return re.sub(r"[il|!1]", "1", t).replace("o", "0")


def nilai(t):
    """Nilai banding: ("h", harga) untuk teks harga, selain itu ("t", bentuk banding)."""
    h, sisa = harga_dari(angka_rapi(t))
    if h is not None and len(re.sub(r"[^A-Za-z]", "", sisa)) < 3:
        return ("h", h)
    return ("t", kunci(t))


def tanpa_aksen(t):
    """Huruf beraksen hasil salah baca -> huruf biasa ("Lípoma" -> "Lipoma"); dokumen ini berbahasa Indonesia/Inggris/Latin."""
    import unicodedata
    if t.isascii():
        return t
    t = t.replace("ß", "B").replace("ı", "i").replace("ø", "o").replace("æ", "ae").replace("œ", "oe").replace("đ", "d").replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFD", t) if not unicodedata.combining(c))


def kosakata():
    global KOSAKATA
    if KOSAKATA is None:
        import os
        f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "kosakata_tarif.txt")
        KOSAKATA = {w.strip() for w in open(f, encoding="utf-8") if w.strip() and not w.startswith("#")}
    return KOSAKATA


def _inti(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def _sejajar(a, b):
    """Pasangkan kata b ke tiap kata a (program dinamis, kemiripan huruf) -> daftar sepanjang a berisi kata b atau None."""
    from difflib import SequenceMatcher
    n, m = len(a), len(b)
    S = [[0.0] * (m + 1) for _ in range(n + 1)]
    R = [[SequenceMatcher(None, _inti(x), _inti(y)).ratio() for y in b] for x in a]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            S[i][j] = max(S[i + 1][j], S[i][j + 1], S[i + 1][j + 1] + R[i][j] - 0.35)
    out, i, j = [None] * n, 0, 0
    while i < n and j < m:
        if S[i][j] == S[i + 1][j + 1] + R[i][j] - 0.35:
            out[i] = b[j]
            i, j = i + 1, j + 1
        elif S[i][j] == S[i + 1][j]:
            i += 1
        else:
            j += 1
    return out


def suara_kata(m, s, l_):
    """Pemungutan suara per kata antar-mesin untuk teks yang berbeda: kata yang dibaca sama oleh dua mesin menang; bila
    semua berbeda, dipakai bacaan yang ada di kosakata tarif. Hanya memilih kata yang benar-benar dibaca salah satu mesin."""
    kos = kosakata()
    a = m.split()
    lain = [_sejajar(a, x.split()) for x in (s, l_) if x]
    out = []
    for i, w in enumerate(a):
        c = [w] + [x[i] for x in lain if x[i]]
        k = [_inti(x) for x in c]
        pil = w
        if len(c) >= 2 and k.count(k[0]) < 2:
            from difflib import SequenceMatcher
            huruf = [re.sub(r"[^a-z]", "", x) for x in k]
            kenal = [len(h) >= 3 and h in kos for h in huruf]
            dekat = [SequenceMatcher(None, k[0], x).ratio() >= 0.5 for x in k]
            if len(c) == 3 and k[1] == k[2] and k[1] and dekat[1] and (kenal[1] or not kenal[0]):
                pil = c[1]
            elif not kenal[0]:
                g = [x for x, y, z in zip(c[1:], kenal[1:], dekat[1:]) if y and z]
                if g:
                    pil = g[0]
        out.append(pil)
    return " ".join(out)


def sepakati(m, l_, s):
    """Teks akhir dari bacaan mesin [teks, skor] | None -> (teks, status). Status: sepakat3 / sepakat2 / beda.
    Dua mesin yang sama mengalahkan satu; bila semua beda, dipakai mesin utama (m) dan statusnya beda."""
    ada = [(n, x) for n, x in (("m", m), ("s", s), ("l", l_)) if x is not None and x[0].strip()]
    if not ada:
        return "", "kosong"
    v = {n: nilai(x[0]) for n, x in ada}
    suara = {}
    for n, x in ada:
        suara.setdefault(v[n], []).append((n, x))
    top = max(suara.values(), key=lambda g: (len(g), sum(x[1] for _, x in g)))
    if len(top) >= 2:
        # teks dari mesin paling yakin di kelompok itu; utamakan m bila skornya setara
        n, x = max(top, key=lambda t: t[1][1] + (0.05 if t[0] == "m" else 0))
        return angka_rapi(x[0]).strip(), "sepakat3" if len(top) == 3 or (len(ada) == 2 and min(y[1] for _, y in top) >= 0.9) else "sepakat2"
    u = (m or ada[0][1])[0]
    if re.search(r"[A-Za-z]{3}", u):
        u = suara_kata(u, s[0] if s else "", l_[0] if l_ else "")
    return angka_rapi(u).strip(), "beda"


def kotak(d):
    """Kotak teks halaman: list dict(x0, x1, y0, y1, yc, h, t, st, i, m, l, s, pc)."""
    out = []
    for i, k in enumerate(d["k"]):
        q = np.array(k[0], float).reshape(4, 2) / 10
        t, st = sepakati(*[None if x is None else [tanpa_aksen(x[0]), x[1]] for x in (k[1], k[2], k[3])])
        if not t:
            continue
        x0, x1 = float(min(q[0][0], q[3][0])), float(max(q[1][0], q[2][0]))
        h = float((np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2)
        yc = float(q[:, 1].mean())
        # hanya dokumen yang digit akhirnya memang terpotong tepi sel (d["potong"]); di dokumen lain dua digit terakhir adalah sen
        # ("Rp.22,500,00" = 22.500 rupiah)
        lp = lengkapi_potong(t) if d.get("potong") else None
        if lp:
            t, st = lp, "terpotong"
        b = dict(x0=x0, x1=x1, y0=yc - h / 2, y1=yc + h / 2, yc=yc, h=h, t=t, st=st, i=i, m=k[1], l=k[2], s=k[3], pos=k[4], pc=k[5])
        g = (d.get("kedua") or {}).get("ganti", {}).get(str(i))
        if g:
            b["calon"] = g["calon"]
            if g.get("nilai"):
                b["t"], b["st"] = f"{g['nilai']:,}".replace(",", "."), "baca_angka"
        out.append(b)
    for n, g in enumerate((d.get("kedua") or {}).get("baru", [])):
        if not g.get("nilai"):
            continue
        x0, y0, x1, y1 = g["kotak"]
        t = f"{g['nilai']:,}".replace(",", ".")
        out.append(dict(x0=x0, x1=x1, y0=y0, y1=y1, yc=(y0 + y1) / 2, h=y1 - y0, t=t, st="baca_angka", i=-1 - n, m=None, l=None, s=None, pos=[], pc=0,
                        calon=g["calon"]))
    return out


def _y(g, x):
    """Posisi garis patah g = [a, b, [12 nilai]] di x (diekstrapolasi datar di luar)."""
    return float(np.interp(x, np.linspace(g[0], g[1], len(g[2])), g[2]))


def _lurus(G, W, T):
    """Parameter perspektif satu arah dari garis panjang: kemiringan tiap garis sebagai fungsi linear posisinya + lengkung rata.
    Garis G = [a, b, [posisi]]; W = panjang halaman searah garis, T = tegak lurus. -> (r0, r1, c0) atau None."""
    P, S, C, L = [], [], [], []
    for g in G:
        n = g[1] - g[0]
        if n < 0.25 * W:
            continue
        xs = np.linspace(g[0], g[1], len(g[2])) - W / 2
        b2 = np.polyfit(xs, g[2], 2) if n > 0.5 * W else np.r_[0.0, np.polyfit(xs, g[2], 1)]
        sisa = np.abs(np.polyval(b2, xs) - g[2]).max()
        if sisa > 4:
            continue
        P.append(b2[2] - T / 2)
        S.append(b2[1])
        C.append(b2[0] if n > 0.5 * W else np.nan)
        L.append(n)
    if len(P) < 3:
        return None
    P, S, C, w = np.array(P), np.array(S), np.array(C), np.array(L)
    for _ in range(3):                  # buang garis yang kemiringannya menyimpang
        M = np.c_[np.ones(len(P)), P] if np.ptp(P) > 0.25 * T and len(P) >= 5 else np.ones((len(P), 1))
        k = np.linalg.lstsq(M * w[:, None], S * w, rcond=None)[0]
        e = np.abs(M @ k - S)
        ok = e <= max(0.004, 2.5 * np.median(e))
        if ok.all() or ok.sum() < 3:
            break
        P, S, C, w = P[ok], S[ok], C[ok], w[ok]
    c0 = float(np.nanmedian(C)) if np.isfinite(C).sum() >= 3 else 0.0
    r1 = float(k[1]) if len(k) > 1 else 0.0
    return float(k[0]) - r1 * 0.0, r1, c0


def ratakan(d, h, v, B):
    """Luruskan perspektif dan lengkung halaman memakai garis tabel sebagai acuan: garis datar jadi datar, garis tegak jadi
    tegak. Kotak teks ikut dipindah. -> (h, v, B) baru."""
    W, T = d["w"], d["t"]
    ph, pv = _lurus(h, W, T), _lurus(v, T, W)

    def fy(x, y):
        if ph is None:
            return y
        r0, r1, c0 = ph
        dx = np.asarray(x, float) - W / 2
        return (np.asarray(y, float) - T / 2 - r0 * dx - c0 * dx ** 2) / (1 + r1 * dx) + T / 2

    def fx(x, y):
        if pv is None:
            return x
        r0, r1, c0 = pv
        dy = np.asarray(y, float) - T / 2
        return (np.asarray(x, float) - W / 2 - r0 * dy - c0 * dy ** 2) / (1 + r1 * dy) + W / 2
    H2, V2, B2 = [], [], []
    for g in h:
        xs = np.linspace(g[0], g[1], len(g[2]))
        X, Y = fx(xs, g[2]), fy(xs, g[2])
        q = np.linspace(float(X[0]), float(X[-1]), len(g[2]))
        H2.append([float(q[0]), float(q[-1]), [float(a) for a in np.interp(q, X, Y)]])
    for g in v:
        ys = np.linspace(g[0], g[1], len(g[2]))
        X, Y = fx(g[2], ys), fy(g[2], ys)
        q = np.linspace(float(Y[0]), float(Y[-1]), len(g[2]))
        V2.append([float(q[0]), float(q[-1]), [float(a) for a in np.interp(q, Y, X)]])
    for b in B:
        b = dict(b)
        xc = (b["x0"] + b["x1"]) / 2
        yc = float(fy(xc, b["yc"]))
        b["x0"], b["x1"] = float(fx(b["x0"], b["yc"])), float(fx(b["x1"], b["yc"]))
        b["yc"], b["y0"], b["y1"] = yc, yc - b["h"] / 2, yc + b["h"] / 2
        B2.append(b)
    return H2, V2, B2, (ph, pv)


def balik(X, Y, par, W, T):
    """Titik halaman rata -> titik gambar lurus (kebalikan ratakan)."""
    ph, pv = par
    x, y = float(X), float(Y)
    for _ in range(4):
        dx, dy = x - W / 2, y - T / 2
        if ph is not None:
            y = (Y - T / 2) * (1 + ph[1] * dx) + ph[0] * dx + ph[2] * dx ** 2 + T / 2
        if pv is not None:
            dy = y - T / 2
            x = (X - W / 2) * (1 + pv[1] * dy) + pv[0] * dy + pv[2] * dy ** 2 + W / 2
    return x, y


def sambung(G, V, lebar_maks=0.25, W=600.0):
    """Sambung dua garis searah yang terputus (garis pudar) bila selisih tegaknya kecil dan celahnya tidak berujung di
    garis kolom (celah yang berujung di garis kolom = sel gabungan yang memang tanpa garis)."""
    G = sorted([list(g) for g in G], key=lambda g: g[0])
    ubah = True
    while ubah:
        ubah = False
        for i in range(len(G)):
            for j in range(len(G)):
                if i == j or G[j][0] <= G[i][1]:
                    continue
                cel = G[j][0] - G[i][1]
                if cel > lebar_maks * W or abs(G[j][2][0] - G[i][2][-1]) > 2.5:
                    continue
                ym = (G[j][2][0] + G[i][2][-1]) / 2
                dekat = lambda x: any(v[0] - 3 <= ym <= v[1] + 3 and abs(_y(v, ym) - x) < 5 for v in V)  # noqa: E731
                if cel > 6 and (dekat(G[i][1]) and dekat(G[j][0])):
                    continue
                a, b = G[i][0], G[j][1]
                xs = np.linspace(a, b, 24)
                ys = np.interp(xs, np.r_[np.linspace(*G[i][:2], len(G[i][2])), np.linspace(*G[j][:2], len(G[j][2]))],
                               np.r_[G[i][2], G[j][2]])
                G[i] = [a, b, [float(y) for y in ys]]
                del G[j]
                ubah = True
                break
            if ubah:
                break
    return G


def sel(d, skala=2.0, ulur=5.0):
    """Kanvas garis -> (label sel, kotak batas sel {id: (x0, y0, x1, y1)}, label jaringan garis per sel {id: tabel}).
    Sel yang menyentuh tepi kanvas (luar tabel) tidak dimasukkan."""
    import cv2
    W, H = int(d["w"] * skala) + 2, int(d["t"] * skala) + 2
    K = np.zeros((H, W), np.uint8)
    h = sambung(d["h"], d["v"], W=d["w"])
    v = sambung(d["v"], d["h"], W=d["t"])
    for g in h:
        xs = np.linspace(g[0], g[1], len(g[2]))
        pts = np.array([[g[0] - ulur, g[2][0]]] + [[x, y] for x, y in zip(xs, g[2])] + [[g[1] + ulur, g[2][-1]]])
        cv2.polylines(K, [np.round(pts * skala).astype(np.int32)], False, 255, 2)
    for g in v:
        ys = np.linspace(g[0], g[1], len(g[2]))
        pts = np.array([[g[2][0], g[0] - ulur]] + [[x, y] for y, x in zip(ys, g[2])] + [[g[2][-1], g[1] + ulur]])
        cv2.polylines(K, [np.round(pts * skala).astype(np.int32)], False, 255, 2)
    n, lab, st, _ = cv2.connectedComponentsWithStats((K == 0).astype(np.uint8), connectivity=4)
    nj, jar, _, _ = cv2.connectedComponentsWithStats(cv2.dilate(K, np.ones((3, 3), np.uint8)), connectivity=8)
    kot, tab = {}, {}
    for i in range(1, n):
        x, y, w, hh, a = st[i]
        if x <= 0 or y <= 0 or x + w >= W or y + hh >= H:
            continue
        if w < 5 * skala or hh < 4 * skala:
            continue
        kot[i] = (x / skala, y / skala, (x + w) / skala, (y + hh) / skala)
        # jaringan garis di tepi kiri/atas sel
        ys, xs = np.nonzero(lab[y:y + hh, x:x + w] == i)
        k = int(np.argmin(xs))
        q = jar[y + ys[k], max(x + xs[k] - 1, 0)]
        tab[i] = int(q)
    return lab, kot, tab, h, v


def _kelompok(nilai_, tol):
    """Kelompokkan angka 1-D (jarak <= tol berantai) -> rata-rata tiap kelompok."""
    vs = sorted(nilai_)
    out = [[vs[0]]] if vs else []
    for a in vs[1:]:
        if a - out[-1][-1] <= tol:
            out[-1].append(a)
        else:
            out.append([a])
    return [float(np.mean(g)) for g in out]


def gabung_baris(bs):
    """Kotak-kotak dalam satu sel -> baris teks [(yc, y0, y1, x0, x1, teks, [kotak])], kiri ke kanan, atas ke bawah."""
    bar = []
    for b in sorted(bs, key=lambda b: b["yc"]):
        for g in bar:
            ov = min(g["y1"], b["y1"]) - max(g["y0"], b["y0"])
            if ov >= 0.5 * min(g["y1"] - g["y0"], b["h"]) and abs(g["yc"] - b["yc"]) < 0.55 * min(g["h"], b["h"]):
                g["b"].append(b)
                break
        else:
            bar.append(dict(y0=b["y0"], y1=b["y1"], yc=b["yc"], h=b["h"], b=[b]))
    out = []
    for g in bar:
        g["b"].sort(key=lambda b: b["x0"])
        out.append(dict(yc=float(np.mean([b["yc"] for b in g["b"]])), y0=min(b["y0"] for b in g["b"]), y1=max(b["y1"] for b in g["b"]),
                        x0=min(b["x0"] for b in g["b"]), x1=max(b["x1"] for b in g["b"]), t=" ".join(b["t"] for b in g["b"]), b=g["b"]))
    return sorted(out, key=lambda g: g["yc"])


def gabung_teks(baris):
    """Gabung baris-baris teks satu sel menjadi satu kalimat (tanda hubung di ujung baris disambung tanpa spasi)."""
    s = ""
    for g in baris:
        t = g["t"].strip()
        if not t:
            continue
        if s and re.search(r"[\w)]-$", s) and re.match(r"[\w(]", t):
            s += t
        else:
            s = f"{s} {t}".strip()
    return s


def halaman(d, B=None):
    """Semua tabel + teks bebas halaman.
    -> dict(tabel=[dict(x0, y0, x1, y1, Y, X, sel=[dict(b0, b1, k0, k1, x0, y0, x1, y1, bar=[baris teks])])], bebas=[kotak])"""
    h_, v_, B, par = ratakan(d, d["h"], d["v"], B if B is not None else kotak(d))
    lab, kot, tab, gh, gv = sel({**d, "h": h_, "v": v_})
    isi, bebas = {}, []
    H, W = lab.shape
    for b in B:
        xc, yc = (b["x0"] + b["x1"]) / 2, b["yc"]
        cand = {}
        for fx in (0.5, 0.25, 0.75, 0.1, 0.9):
            x = b["x0"] + fx * (b["x1"] - b["x0"])
            X, Y = int(round(x * 2)), int(round(yc * 2))
            if 0 <= X < W and 0 <= Y < H:
                c = int(lab[Y, X])
                if c:
                    cand[c] = cand.get(c, 0) + (2 if fx == 0.5 else 1)
        c = max(cand, key=cand.get) if cand else 0
        if c in kot:
            isi.setdefault(c, []).append(b)
        else:
            bebas.append(b)
        b["sel"] = c if c in kot else None
        del xc
    # tabel = jaringan garis dengan >= 2 sel berisi teks
    grup = {}
    for c in kot:
        grup.setdefault(tab[c], []).append(c)
    tabel = []
    for cs in grup.values():
        if sum(c in isi for c in cs) < 2:
            for c in cs:
                bebas += isi.pop(c, [])
            continue
        Y = _kelompok([v for c in cs for v in (kot[c][1], kot[c][3])], 3.0)
        X = _kelompok([v for c in cs for v in (kot[c][0], kot[c][2])], 4.0)
        dekat = lambda A, v: int(np.argmin([abs(a - v) for a in A]))  # noqa: E731
        S = []
        for c in cs:
            x0, y0, x1, y1 = kot[c]
            b0, b1, k0, k1 = dekat(Y, y0), dekat(Y, y1), dekat(X, x0), dekat(X, x1)
            if b1 <= b0 or k1 <= k0:
                if c in isi:
                    bebas += isi[c]
                continue
            S.append(dict(b0=b0, b1=b1, k0=k0, k1=k1, x0=x0, y0=y0, x1=x1, y1=y1, bar=gabung_baris(isi.get(c, []))))
        tabel.append(dict(x0=X[0], y0=Y[0], x1=X[-1], y1=Y[-1], Y=Y, X=X, sel=S))
    tabel.sort(key=lambda t: (t["y0"], t["x0"]))
    return dict(w=d["w"], t=d["t"], tabel=tabel, bebas=sorted(bebas, key=lambda b: (b["yc"], b["x0"])), gh=gh, gv=gv, par=par)
