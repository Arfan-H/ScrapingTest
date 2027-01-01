"""Label kelas dari judul kolom tabel scan (dataset tambahan OCR).

Parser beku mencatat satu angka dari tabel berkolom kelas sebagai "Non-kelas" (atau "kolom k/n (judul tak terbaca)")
bila judul kolom tidak dikenali. Di sini judul kolom dicari di kata-kata Tesseract halaman itu (atau halaman sebelumnya
dari dokumen yang sama, sampai 3 halaman, karena tabel berlanjut tanpa judul), lalu posisi-x kata harga dipetakan ke
kolom judul.

Judul kelas: satu baris Tesseract yang memuat >= 2 label kelas yang dikenal (Kelas III/II/I, VIP, VVIP, Utama,
Executive, Non Executive, ICU, NICU, PICU, HCU, Perina, Paviliun). Label diberi rentang-x dari kata-katanya.

Kata harga dipetakan ke label yang pusat-x-nya paling dekat, hanya bila:
- jarak ke label terdekat <= 0,6 x jarak antarlabel tetangga (tidak di tengah dua kolom), dan
- jarak ke label terdekat < 0,5 x jarak ke label kedua terdekat.
Untuk judul dari halaman sebelumnya, susunan kolom dianggap sama (halaman lanjutan tabel yang sama).
"""
import re

POLA = [
    (r"non\s*[-]?\s*(?:executive|eksekutif|exec)", "Non Executive"),
    (r"(?:executive|eksekutif)", "Executive"),
    (r"super\s*vip", "Super VIP"),
    (r"vvip", "VVIP"),
    (r"vip", "VIP"),
    (r"(?:kelas|klas|kls)\s*(?:iii|3)\b", "III"),
    (r"(?:kelas|klas|kls)\s*(?:ii|2)\b", "II"),
    (r"(?:kelas|klas|kls)\s*(?:i|1)\b", "I"),
    (r"(?:kelas|klas|kls)\s*utama|\butama\b", "Utama"),
    (r"icu\s*/\s*nicu\s*/\s*picu", "ICU/NICU/PICU"),
    (r"\biccu\b", "ICCU"),
    (r"\bnicu\b", "NICU"),
    (r"\bpicu\b", "PICU"),
    (r"\bicu\b", "ICU"),
    (r"\bhcu\b", "HCU"),
    (r"\bperina\b", "Perina"),
]


def _baris(pg):
    per = {}
    for t, conf, x0, x1, top, bot, key in pg["tess"]:
        per.setdefault(tuple(key), []).append((x0, x1, top, bot, t))
    return [sorted(ws) for ws in per.values()]


def label_baris(ws):
    """Label kelas di satu baris Tesseract: [(label, x0, x1, y)] urut x, atau [] bila < 2 label."""
    teks, posisi = "", []
    for w in ws:
        mulai = len(teks)
        teks += w[4] + " "
        posisi.append((mulai, len(teks), w))
    low = teks.lower()
    dipakai = [False] * len(low)
    out = []
    for pola, label in POLA:
        for m in re.finditer(pola, low):
            if any(dipakai[m.start():m.end()]):
                continue
            for k in range(m.start(), m.end()):
                dipakai[k] = True
            kata = [w for a, b, w in posisi if a < m.end() and b > m.start()]
            out.append((label, min(w[0] for w in kata), max(w[1] for w in kata), min(w[2] for w in kata)))
    out.sort(key=lambda o: o[1])
    return out if len({o[0] for o in out}) >= 2 else []


def judul_halaman(pg):
    """Baris judul kelas di halaman: daftar [(y, [(label, x0, x1, y)])]."""
    return [(lab[0][3], lab) for lab in (label_baris(ws) for ws in _baris(pg)) if lab]


def peta_kelas(labels, x):
    """Label untuk posisi-x harga, atau None bila tidak tegas."""
    pusat = [((a + b) / 2, lab) for lab, a, b, _ in labels]
    d = sorted((abs(c - x), lab, c) for c, lab in pusat)
    if len(d) < 2:
        return None
    jarak_tetangga = min(abs(pusat[i + 1][0] - pusat[i][0]) for i in range(len(pusat) - 1))
    if d[0][0] > 0.6 * jarak_tetangga or d[0][0] >= 0.5 * d[1][0]:
        return None
    return d[0][1]


def kelas_dari_judul(kot_file, hal, y_harga, x_harga):
    """kot_file: dict halaman -> kotak; cari judul di halaman hal (di atas harga) lalu halaman sebelumnya (<= 3)."""
    for h in range(int(hal), max(0, int(hal) - 4), -1):
        pg = kot_file.get(str(h))
        if not pg:
            continue
        judul = [j for j in judul_halaman(pg) if h < int(hal) or j[0] < y_harga]
        if judul:
            y, labels = max(judul, key=lambda j: j[0])       # judul terdekat di atas
            lab = peta_kelas(labels, x_harga)
            return (lab, h) if lab else (None, h)
    return None, None


def label_urutan(labels, angka_baris, h):
    """Label menurut urutan: bila jumlah angka baris = jumlah label judul, harga ke-k diberi label ke-k. Angka kembar
    dengan nilai sama (mis. 30.000 | 30.000): tidak dipakai (None)."""
    if len(angka_baris) != len(labels) or angka_baris.count(h) != 1:
        return None
    return labels[angka_baris.index(h)][0]


def terapkan(T, kot_of, pita_kata):
    """Kolom kelas_judul (label dari judul kolom) dan kelas_ocr_awal; kelas diganti hanya di dokumen yang lolos uji
    (>= 20 baris yang posisi-x dan urutan angkanya sepakat, 0 bertentangan), dan hanya bila baris itu sendiri punya label
    urutan (jumlah angka = jumlah kolom judul) yang sama dengan label posisi-x.
    Baris yang diganti: kelas awalnya Non-kelas / "kolom k/n" / "grup k"."""
    import pandas as pd
    from turunkan_komponen import angka
    kj, ku = [], []
    for r in T.itertuples():
        if pd.isna(r.halaman) or pd.isna(r.harga):
            kj.append(None); ku.append(None); continue
        kot = kot_of(r.file)
        pg = kot.get(str(int(r.halaman)))
        pk = pita_kata(pg, int(r.harga_ocr_awal), r.baris_mentah) if pg else None
        if not pk:
            kj.append(None); ku.append(None); continue
        p = pk[1]
        lab, hj = kelas_dari_judul(kot, int(r.halaman), (p[2] + p[3]) / 2, (p[0] + p[1]) / 2)
        kj.append(lab)
        u = None
        if lab:
            pg_j = kot.get(str(hj))
            judul = [j for j in judul_halaman(pg_j) if hj < int(r.halaman) or j[0] < (p[2] + p[3]) / 2]
            labels = max(judul, key=lambda j: j[0])[1] if judul else []
            u = label_urutan(labels, angka(str(r.baris_mentah), True), int(r.harga_ocr_awal))
        ku.append(u)
    T["kelas_judul"] = kj
    uji = pd.DataFrame({"dok": T.dokumen_id, "x": kj, "u": ku})
    both = uji[uji.x.notna() & uji.u.notna()]
    stat = both.assign(s=both.x == both.u).groupby("dok").s.agg(["sum", "size"])
    lolos = set(stat[(stat["sum"] >= 20) & (stat["sum"] == stat["size"])].index)
    ganti = []
    for k, (x, u, d, kel) in enumerate(zip(kj, ku, T.dokumen_id, T.kelas)):
        boleh = str(kel) == "Non-kelas" or str(kel).startswith("kolom ") or str(kel).startswith("grup ")
        # hanya di dokumen yang lolos uji (>= 20 sepakat, 0 bertentangan) DAN bila baris itu sendiri punya label urutan yang
        # sama dengan posisi-x. Posisi-x saja tidak cukup: tabel berharga tunggal di halaman yang sama (tarif ambulans,
        # daftar lab "DARAH LENGKAP : Rp 55.000") ikut terkena label kolom tabel lain.
        ganti.append(bool(boleh and x and d in lolos and u is not None and u == x))
    T["kelas_ocr_awal"] = T.kelas
    T.loc[ganti, "kelas"] = [x for x, g in zip(kj, ganti) if g]
    return T, lolos, stat
