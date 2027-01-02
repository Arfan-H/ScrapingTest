"""Susunan induk-anak baris tabel tarif dari penomorannya (I, A, 1, 1.2, a, 1), -, tanpa nomor).

Masukan: daftar baris urut baca satu dokumen, tiap baris dict:
  no, teks   : isi kolom nomor dan teks nama mentah        harga : baris berharga (bukan judul)
  kelas      : isinya hanya kelas kamar                    tg    : nomor kelompok tabel
  bebas      : judul di luar tabel                         tanpa_no : nomornya tidak berarti (tabel yang barisnya kelas)
  pecah      : teksnya tidak berarti tanpa judul ("Sedang", "< 1 tahun")      pelaku : "Dokter Umum", "Perawat", ...
Keluaran untuk tiap baris:
  jalur       : judul-judul terbuka di atasnya, dari luar ke dalam: [(teks, butir, kelas, tingkat)]
                butir = judul bernomor yang satu daftar dengan butir berharga ("5. PASANG INFUS" di antara "4. SUNTIKAN 7.000" dan
                "6. LEPAS INFUS 37.700"); anaknya ("< 1 Tahun") tidak berarti tanpa judul itu
                kelas = judul yang hanya berisi kelas ("KELAS III")
                tingkat = 0 judul huruf besar / bernomor, 1 judul biasa, 2 sub-judul pelaku atau pecahan, 3 butir berharga yang punya anak
  lipat       : teks judul bernomor tepat di atasnya bila baris ini sebenarnya lanjutan namanya ("1. Pencabutan Gigi" / "Tiap Elemen 10.000")

Cara: nomor tiap baris dicocokkan ke daftar yang sedang terbuka. Nomor yang melanjutkan sebuah daftar menutup semua judul di
bawah daftar itu; nomor 1 membuka daftar baru di bawah judul terdalam; nomor yang sama (sel nomor yang mencakup beberapa baris)
tetap di dalam butir yang sama.
"""
import re

ROMAWI = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12, "XIII": 13, "XIV": 14, "XV": 15, "XVI": 16,
          "XVII": 17, "XVIII": 18, "XIX": 19, "XX": 20, "XXI": 21, "XXII": 22, "XXIII": 23, "XXIV": 24, "XXV": 25}
UNIT = re.compile(r"(?i)^\W*(?:tarif\s+)?(?:poli\w*|instalasi|unit|ruang\w*|pelayanan|layanan|laborator\w*|radiolog\w*|klinik|kamar operasi|bagian|bidang|kelompok|golongan|jenis|"
                  r"rawat (?:jalan|inap|darurat)|tindakan (?:medi[sk]|keperawatan|kebidanan|di|pada|poli\w*|operatif|non|ruang|dokter|spesialis|bedah|paramedi[sk]|"
                  r"obgyn|obstetri|kandungan|paru|tht|mata|anak|gigi|kulit|sy?araf|jantung|interna|penyakit dalam|jiwa|umum|urologi|ort[ho]+ped\w*|neonat\w*|n?icu|picu|[ui]gd|gawat|anestesi)|pemeriksaan (?:laborator\w*|radiolog\w*|"
                  r"penunjang|patologi|kimia|elektro\w*)|hematologi|kimia (?:klinik|darah)|urinalis\w*|mikrobiologi|imunologi|serologi|fisioterapi|rehabilitasi|penunjang|"
                  r"gigi dan mulut|bedah|kebidanan|paket|lain|iii?\b|[a-z]\b)")


def besar(t):
    h = re.sub(r"[^A-Za-z]", "", t)
    return len(h) >= 3 and sum(c.isupper() for c in h) >= 0.8 * len(h)


def satu(s, sel=False, judul=False):
    """Satu penomoran di awal s -> (jenis, nilai, sisa) | None. sel: s isi kolom nomor (tanda baca boleh tidak ada).
    judul: "1 KECIL", "IV KHUSUS", "B TARIF ..." (judul huruf besar tanpa titik) juga dikenali."""
    m = re.match(r"^\s*\(?\s*((?:\d{1,3}|[A-Z])(?:\.\s?\d{1,3})+)\s*[.)]?(?=\s|$|[A-Za-z(])", s)
    if m:
        d = re.split(r"\.\s?", m.group(1))
        return f"n{len(d)}", int(d[-1]), s[m.end():]
    m = re.match(r"^\s*(\(?)\s*(\d{1,3})\s*([.)]?)(?=\s|$|[A-Za-z(<>-])", s)
    if m and (m.group(3) or sel or not s[m.end():].strip()):
        return "1" + (")" if m.group(3) == ")" else ""), int(m.group(2)), s[m.end():]
    m = re.match(r"^\s*\(?\s*([IVX]{1,6})\s*([.)]?)(?=\s|$|(?<=[.)])[A-Z]{3})", s)
    if m and m.group(1) in ROMAWI and (m.group(2) or sel):
        return "R", ROMAWI[m.group(1)], s[m.end():]
    m = re.match(r"^\s*\(?\s*([A-Z])\s*([.)])(?=\s|$|[A-Z])", s) or (re.match(r"^\s*([A-Z])()(?=\s|$)", s) if sel else None)
    if m:
        return "A", ord(m.group(1)) - 64, s[m.end():]
    m = re.match(r"^\s*\(?\s*([a-z])\1{1,2}\s*([.)])\s*", s)       # "aa." sesudah "z."; "ii." diputuskan menurut daftar yang terbuka
    if m:
        k = re.match(r"^\s*\(?\s*([a-z]+)", s).group(1)
        return "aa", 26 * (len(k) - 1) + ord(k[0]) - 96, s[m.end():]
    m = re.match(r"^\s*\(?\s*([A-Z])\1{1,2}\s*([.)])\s*(?=[A-Z(])", s)  # "BB. Asisten Intubasi", "RRR. Total Joint"
    if m:
        k = re.match(r"^\s*\(?\s*([A-Z]+?)\s*[.)]", s).group(1)
        return "A", 26 * (len(k) - 1) + ord(k[0]) - 64, s[m.end():]
    m = re.match(r"^\s*\(?\s*([ivx]{2,5})\s*([.)])\s*", s)
    if m and m.group(1).upper() in ROMAWI:
        return "r", ROMAWI[m.group(1).upper()], s[m.end():]
    m = re.match(r"^\s*\(?\s*([a-z])\s*([.)])\s*", s) or (re.match(r"^\s*([a-z])()(?=\s|$)", s) if sel else None)
    if m:
        return "a" + (")" if m.group(2) == ")" else ""), ord(m.group(1)) - 96, s[m.end():]
    m = re.match(r"^\s*[-–—•*·>+]\s*(?=\S)", s)
    if m and not sel:
        return "-", 0, s[m.end():]
    if judul:
        m = re.match(r"^\s*([A-Z]|\d{1,2})(?=(?:PELAYANAN|TARI[FP]|TINDAKAN|PEMERIKSAAN|PERAWATAN|KONSULTASI|RAWAT|INSTALASI|BIAYA|JASA|TANPA|DENGAN)\b|TARIF[A-Z]{4})", s)
        if m:                                           # "CPELAYANAN NON MEDIS": spasi sesudah hurufnya hilang
            k = m.group(1)
            return ("1", int(k), s[m.end():]) if k.isdigit() else ("A", ord(k) - 64, s[m.end():])
        m = re.match(r"^\s*(\d{1,2}|[IVX]{1,5}|[A-O])\s+(?=[A-Z]{3})", s)
        if m and besar(s[m.end():]) and not re.match(r"(?i)\s*(jam|hari|bulan|tahun|posisi|kali|orang|jari|film|sisi|x\b)", s[m.end():]):
            k = m.group(1)
            return ("1", int(k), s[m.end():]) if k.isdigit() else ("R", ROMAWI[k], s[m.end():]) if k in ROMAWI else ("A", ord(k) - 64, s[m.end():]) if len(k) == 1 else None
    return None


def token(no, teks, judul=False):
    """([(jenis, nilai, dari kolom nomor)], sisa teks)."""
    out = []
    s = re.sub(r"[|_~:;,]+", " ", str(no or "")).strip()
    while s and len(out) < 3:
        r = satu(s, sel=True)
        if not r:
            break
        out.append((r[0], r[1], True))
        s = r[2].strip()
    r = satu(teks, judul=judul and not out)
    if r and (not out or r[0] != "1" or re.match(r"^\s*\(?\d{1,3}\s*[.)]", teks)) and re.search(r"[A-Za-z0-9]", r[2]):
        out.append((r[0], r[1], False))
        teks = r[2]
    return out, teks


# singkatan yang diawali satu huruf bertitik: bagian nama, bukan penomoran
SINGKATAN = re.compile(r"(?i)^\W*(?:d\s*\.\s*dimer|c\s*\.\s*(?:pept|pap\b|reactive)|h\s*\.\s*p[iy]l|e\s*\.\s*(?:coli|hist)|s\s*\.\s*(?:t[iy]ph|para)|t\s*\.\s*pall|n\s*\.\s*gon|m\s*\.\s*(?:tb|tub)|"
                       r"p\s*\.\s*(?:am[iy]l|falc|viv)|f\s*\.\s*von|k\s*\.\s*(?:wire|nail)|v\s*\.\s*(?:cerv|serv|thor|lumb|coc|sacr|femor|jugul|subcl)|a\s*\.\s*(?:femor|radial|carot)|d\s*\.\s*(?:iii|iv)\b)")


def nomor_lengket(R, TK):
    """Nomor tanpa titik di depan nama ("156 Sediaan BTA MH", "1 Mengantar pasien"): dikenali bila baris sebelum atau sesudahnya
    bernomor tepat satu di bawah atau di atasnya. -> {baris: nama tanpa nomor}"""
    def v(k):
        if not 0 <= k < len(R):
            return None
        if TK[k][0] and TK[k][0][-1][0] in ("1", "1)"):
            return TK[k][0][-1][1]
        m = re.match(r"^\s*(\d{1,3})\s+(?=[A-Za-z(])", R[k]["teks"])
        return int(m.group(1)) if m and not TK[k][0] else None
    out = {}
    for i, r in enumerate(R):
        m = re.match(r"^\s*(\d{1,3})\s+(?=[A-Z(][A-Za-z(]{2})", r["teks"])
        if not r["harga"] or TK[i][0] or not m or re.match(r"(?i)\s*(?:jam|hari|bulan|tahun|posisi|kali|orang|jari|film|sisi|gigi\W*$|parameter|macam|jenis|lokasi|tempat|[a-z]{1,2}\b)", r["teks"][m.end():]):
            continue
        n = int(m.group(1))
        if (v(i - 1) == n - 1 and n > 1) or v(i + 1) == n + 1:
            out[i] = (r["teks"][m.end():], n)
    for i, (t, n) in out.items():
        TK[i] = ([("1", n, False)], t)
        R[i] = dict(R[i], pecah=False)
    return {i: t for i, (t, _) in out.items()}


def huruf_nama(R, TK):
    """Huruf tunggal di depan nama yang bukan penomoran: "5 | D. Dimer", "1 | V. Cervikal". Tandanya: baris itu sudah bernomor di
    kolom nomornya (atau singkatan yang dikenal) dan tidak ada baris tetangga dengan huruf sebelum/sesudahnya. -> {baris: teks utuh}"""
    idx = {"I": 9, "V": 22, "X": 24}

    def nilai(t):
        if t[0] in ("A", "a", "a)", "aa"):
            return {("h", t[1])}
        if t[0] in ("R", "r"):
            h = next((k for k, v in ROMAWI.items() if v == t[1]), "")
            return {("r", t[1])} | ({("h", idx[h])} if h in idx else set())
        return set()
    N = [set().union(*[nilai(t) for t in tk]) if tk else set() for tk, _ in TK]
    out = {}
    for i, r in enumerate(R):
        tk = TK[i][0]
        m = re.match(r"^\W*([A-Za-z])\s*\.\s*(?=\S)", r["teks"])
        if not r["harga"] or not tk or tk[-1][2] or tk[-1][0] not in ("A", "R", "a", "r") or not m:
            continue
        v = ord(m.group(1).upper()) - 64
        singkat = bool(SINGKATAN.match(r["teks"]))
        if v == 1 and not singkat:
            continue
        mau = {("h", v - 1), ("h", v + 1)} | ({("r", tk[-1][1] - 1), ("r", tk[-1][1] + 1)} if tk[-1][0] in ("R", "r") and tk[-1][1] > 1 else set())
        dekat = any(N[j] & mau for j in range(max(0, i - 45), min(len(R), i + 46)) if j != i and (not singkat or abs(j - i) <= 2))
        if not dekat and (singkat or tk[0][2]):
            out[i] = r["teks"]
            TK[i] = (tk[:-1], r["teks"])
    return out


def _urai(R, TK, butir):
    n = len(R)
    S, akhir = [], [{}]      # S: judul terbuka; akhir[L]: nomor terakhir tiap jenis pada daftar tepat di bawah S[:L] {jenis: (nilai, bebas, id daftar)}
    D, milik = [], [None] * n                       # isi tiap daftar [(baris, berharga)]; daftar milik tiap baris bernomor
    hb = None                                       # butir berharga terakhir yang bernomor (calon induk baris "- ..." di bawahnya)
    out = []
    anak = [0] * n                                  # jumlah baris berharga bernama utuh di bawah tiap judul

    def potong(L):
        nonlocal S, akhir
        S, akhir = S[:L], akhir[:L + 1]

    def buang(f):
        nonlocal S, akhir
        simpan = [k for k, s in enumerate(S) if not f(s)]
        if len(simpan) != len(S):
            akhir = [akhir[0]] + [akhir[k + 1] for k in simpan]
            S = [S[k] for k in simpan]

    for i in range(n):
        r = R[i]
        tk, sisa = TK[i]
        judul, beb, tg = not r["harga"], bool(r.get("bebas")), r.get("tg", 0)
        kls = bool(r["kelas"]) and judul
        pakai = None                                # jenis dan nilai nomor terakhir sesudah diselaraskan dengan daftarnya
        lo, baru = 0, False                         # lo: tingkat terendah yang masih boleh dipakai token berikutnya; baru: butir baru
        # judul kelas hanya berlaku di kelompok tabelnya sendiri
        buang(lambda s: s["kls"] and s["tg"] != tg)
        for q, (jn, v, dari_no) in enumerate(tk):
            if jn == "-":
                k = next((k for k in range(len(S) - 1, lo - 1, -1) if S[k]["jn"] == "-"), None)
                if k is not None:
                    potong(k)
                continue
            # "l." terbaca "1." sesudah "k."; "I." sesudah "H." adalah huruf, bukan romawi
            xt = (r.get("xn") if dari_no else r.get("x")) if not beb else None     # letak kiri nomornya terhadap tepi tabel
            pas = lambda c: xt is None or c[4] is None or abs(xt - c[4]) <= 7  # noqa: E731
            for jb, vb, sb in (("a", 12, ("1", 1)), ("a)", 12, ("1)", 1)), ("A", 9, ("R", 1)), ("A", 22, ("R", 5)), ("A", 24, ("R", 10)), ("A", 9, ("1", 1)), ("A", 12, ("1", 1)), ("A", 15, ("1", 0))):
                if (jn, v) == sb and any(jb in a and a[jb][0] == vb - 1 and pas(a[jb]) and (sb[0] != "1" or jb != "A" or (not judul and not a[jb][3])) for a in akhir[lo:]):
                    jn, v = jb, vb
                    break
            # "II." sesudah "HH.", "III." sesudah "HHH.": huruf ganda, bukan romawi
            if jn == "R" and v in (2, 3, 20):
                u = {2: 35, 3: 61, 20: 50}[v]
                if any("A" in a and 0 < u - a["A"][0] <= 2 and pas(a["A"]) for a in akhir[lo:]):
                    jn, v = "A", u
            # "C" sesudah "b" (kolom nomor): huruf kecil yang terbaca besar
            if jn == "A" and v > 1 and not any("A" in a and a["A"][0] == v - 1 and pas(a["A"]) and a["A"][3] == judul for a in akhir[lo:]):
                jn = next((j for a in reversed(akhir[lo:]) for j in ("a", "a)") if j in a and a[j][0] == v - 1 and pas(a[j])), jn)
            if jn == "aa":
                jn = next((j for a in reversed(akhir[lo:]) for j in ("a", "a)") if j in a and 0 < v - a[j][0] <= 2), "a")
                if jn == "a" and v in (35, 61, 50) and not any("a" in a and 0 < v - a["a"][0] <= 2 for a in akhir[lo:]):
                    jn, v = "r", {35: 2, 61: 3, 50: 20}[v]
            if jn in ("a", "a)") and v == 9 and not any(jn in a and a[jn][0] in (8, 7) for a in akhir[lo:]):
                jn, v = "r", 1
            elif jn in ("a", "a)") and v in (22, 24) and any("r" in a and a["r"][0] == {22: 4, 24: 9}[v] for a in akhir[lo:]):
                jn, v = "r", {22: 5, 24: 10}[v]
            # judul huruf besar yang nomornya menempel di teks ("7. UNIT LAYANAN") adalah daftar tersendiri (1J), terpisah dari nomor
            # butir di kolom nomor; menyeberang ke jenis satunya hanya bila di daftar sejenis tidak ada sambungannya
            if jn in ("1", "1J"):
                jn = "1J" if judul and not dari_no and besar(sisa) else "1"
                lain_ = "1" if jn == "1J" else "1J"
                ada = lambda j, n: [a[j] for a in akhir[lo:] if j in a and 0 < v - a[j][0] <= n]  # noqa: E731
                if v > 1 and not ada(jn, 6) and ada(lain_, 1):
                    jn = lain_
            C = [(L, akhir[L][jn]) for L in range(lo, len(akhir)) if jn in akhir[L]]
            dekat_ = [c for c in C if pas(c[1])]
            if len(dekat_) < len(C):                    # daftar yang indentasinya lain hanya dipakai bila nomornya persis menyambung
                C = dekat_ if any(0 < v - c[1][0] <= 6 for c in dekat_) else dekat_ + [c for c in C if c not in dekat_ and c[1][0] + 1 == v and c[1][3] == judul]
            pakai = (jn, v)
            sama = [L for L in range(lo, len(S)) if S[L]["jn"] == jn and S[L]["v"] == v and S[L]["bebas"] == beb and (xt is None or S[L]["x"] is None or abs(S[L]["x"] - xt) <= 7)]
            lanjut = [(L, c) for L, c in C if v == c[0] + 1]
            lompat = [(L, c) for L, c in C if c[0] + 1 < v <= c[0] + 6]
            samaH = [(L, c) for L, c in C if c[0] == v and c[1] == beb]
            if (sama or samaH) and v == 1 and not judul and q == 0:
                # judul bernomor 1 diikuti baris bernomor 1: satu sel nomor (anaknya juga bernomor 1) atau daftar baru 1, 2, 3 ... ?
                nx = [TK[k][0][0][:2] for k in range(i + 1, min(i + 6, n)) if R[k]["harga"] and TK[k][0] and TK[k][0][0][2]][:1]
                pv = i and R[i - 1]["harga"] and TK[i - 1][0] and TK[i - 1][0][0][:2] == tk[0][:2]
                if not pv and nx and nx[0] == (tk[0][0], 2) and not any(TK[k][0][:1] == tk[:1] and R[k]["harga"] for k in range(i + 1, min(i + 4, n))):
                    sama, samaH = [], []
            if sama and (not judul or not lanjut) and dari_no and (not judul or q < len(tk) - 1 or S[sama[-1]]["tg"] == tg):
                lo = sama[-1] + 1                   # sel nomor yang mencakup beberapa baris: masih di dalam judul itu
                continue
            pilih = None
            if lanjut and not any(x[1][3] == judul for x in lanjut):
                # butir "D." sesudah "B." (C tak terbaca) tetap di daftar butirnya sendiri, bukan menyambung daftar bab "C. Bedah ..."
                dlm = [x for x in lompat if x[1][3] == judul and x[1][1] == beb and x[0] > max(y[0] for y in lanjut)]
                if dlm and (not judul or v - max(dlm, key=lambda x: x[0])[1][0] <= 3):
                    lanjut, lompat = [], dlm
            if lanjut:
                X = [x for x in lanjut if x[1][1] == beb] or lanjut
                X = [x for x in X if x[1][5] == tg] or X            # daftar di tabel yang sama lebih dulu daripada sisa daftar tabel lain
                X = [x for x in X if x[1][3] == judul] or X         # judul lebih dulu melanjutkan daftar yang butir terakhirnya juga judul
                pilih = max(X, key=lambda x: x[0])[0]
            elif samaH and dari_no and not judul:
                lo = samaH[-1][0]                   # butir berharga yang sama
                continue
            elif lompat and v > 1:
                pilih = max([x for x in lompat if x[1][1] == beb] or lompat, key=lambda x: x[0])[0]
            id_ = None
            if pilih is not None:
                id_ = akhir[pilih][jn][2]
                if not judul and S and S[-1]["i"] == i - 1 and S[-1]["jn"] != jn and pilih < len(S):
                    pilih = len(S)              # penomoran berlanjut melewati judul yang baru saja dibuka (155, "M KULTUR", 156)
            elif v == 1:                            # daftar baru di bawah judul terdalam
                if beb:
                    buang(lambda s: not s["bebas"])         # tabelnya sudah selesai
                else:
                    buang(lambda s: s["butir"] and s["tg"] != tg)          # butir tabel lain tidak menjadi induk
                pilih = max(len(S), lo) if lo <= len(S) else len(S)
                if judul and not beb and i and R[i - 1]["harga"]:
                    k = next((k for k in range(len(S) - 1, lo - 1, -1) if S[k]["jn"] == jn and not S[k]["bebas"] and S[k]["tg"] == tg and (xt is None or S[k]["x"] is None or abs(S[k]["x"] - xt) <= 7)), None)
                    pilih = k if k is not None else pilih
                # daftar baru tidak berada di bawah judul bernomor yang letaknya lebih menjorok
                while xt is not None and pilih > lo and pilih <= len(S) and S[pilih - 1]["jn"] and not S[pilih - 1]["bebas"] and S[pilih - 1]["x"] is not None and S[pilih - 1]["x"] > xt + 16:
                    pilih -= 1
                # "1. POLIKLINIK MATA" sesudah sub-judul "ODC (One Day Care)" yang sudah berisi: bukan anaknya
                while judul and besar(sisa) and not beb and pilih > lo and pilih <= len(S) and S[pilih - 1]["jn"] == "" and not S[pilih - 1]["bebas"] and (S[pilih - 1]["rank"] or 0) >= 1 and S[pilih - 1]["i"] != i - 1:
                    pilih -= 1
            else:
                # nomor yang tidak menyambung ke daftar mana pun: tepat di bawah judul -> anak judul itu (penomoran berlanjut
                # melewati judul huruf); selain itu daftar terdekat yang nomornya lebih kecil
                maju = [L for L, c in C if c[0] < v and c[1] == beb]
                if not maju and not (i and not R[i - 1]["harga"] and not judul):
                    k = next((k for k in range(len(S) - 1, lo - 1, -1) if S[k]["jn"] == jn and S[k]["bebas"] == beb and (xt is None or S[k]["x"] is None or abs(S[k]["x"] - xt) <= 7)), None)
                    if k is not None:
                        potong(k)                       # judul sejenis (saudaranya) tertutup
                    elif v > 3:                         # bukan anak sub-judul pelaku sebelumnya; v kecil: nomor pertamanya saja yang tak terbaca
                        buang(lambda s: s["rank"] == 2 and not s["jn"])
                pilih = max(len(S), lo) if (i and not R[i - 1]["harga"] and not judul) or not maju else max(maju)
                if pilih > len(S):
                    pilih = len(S)
                if jn in akhir[pilih] and akhir[pilih][jn][0] < v:
                    id_ = akhir[pilih][jn][2]
            potong(pilih)
            if id_ is None:
                D.append([])
                id_ = len(D) - 1
            akhir[pilih][jn] = (v, beb, id_, judul, xt, tg)
            D[id_].append([i, r["harga"]])
            milik[i] = id_
            lo, baru = pilih, True
        rank = None
        if not tk and judul and not kls:
            rank = 2 if r.get("pelaku") or r.get("pecah") else 0 if besar(sisa) else 1
            # judul tanpa nomor di dalam sel nomor yang mencakup beberapa baris: bagian butir itu
            nx = next((TK[k][0] for k in range(i + 1, min(i + 4, n)) if R[k]["harga"]), [])
            dalam = next((k for k in range(len(S) - 1, -1, -1) if nx and nx[0][2] and (S[k]["jn"], S[k]["v"]) == nx[0][:2] and S[k]["tg"] == tg and not beb), None)
            # lebih menjorok daripada judul bernomor yang masih terbuka: bagian judul bernomor itu
            xj = r.get("x") if not beb else None
            if xj is not None and not beb:
                d_ = next((k for k in range(len(S) - 1, -1, -1) if S[k]["jn"] and not S[k]["bebas"] and S[k]["x"] is not None and S[k]["x"] + 7 < xj), None)
                if d_ is not None and S[d_]["tg"] == tg and (dalam is None or d_ > dalam) and xj < 90:
                    dalam = d_
            # tepat di bawah judul bernomor ("4. POLIKLINIK PARU" lalu "PEMERIKSAAN DENGAN TINDAKAN"): anak judul itu
            if dalam is None and not beb and S and S[-1]["i"] == i - 1 and S[-1]["jn"] and S[-1]["tg"] == tg and not S[-1]["bebas"]:
                dalam = len(S) - 1
            # judul tak bernomor di antara "II. ..." dan "III. ...": bagian bab II, daftar babnya masih berjalan
            if dalam is None and beb:
                m = next((k for k in range(i + 1, n) if not R[k]["harga"] and R[k].get("bebas") and TK[k][0]), None)
                if m is not None:
                    jb, vb = TK[m][0][0][0], TK[m][0][0][1]
                    jb = "1J" if jb == "1" and besar(TK[m][1]) else jb
                    dalam = next((L for L in range(min(len(akhir), len(S)) - 1, -1, -1) if vb > 1 and jb in akhir[L] and akhir[L][jb][1] and akhir[L][jb][0] + 1 == vb), None)
            k = next((k for k in range(0 if dalam is None else dalam + 1, len(S)) if S[k]["jn"] == "" and not S[k]["kls"] and S[k]["bebas"] == beb and S[k]["rank"] >= rank), None)
            if k is not None:
                potong(k)
            if beb:
                buang(lambda s: not s["bebas"])
            elif dalam is None and rank < 2:
                buang(lambda s: s["butir"])
        if kls:
            buang(lambda s: s["kls"])
        lipat = ""
        if r["harga"] and not tk and i and not R[i - 1]["harga"] and TK[i - 1][0] and TK[i - 1][0][-1][0] not in ("R", "A", "-") and not R[i - 1]["kelas"] and not R[i - 1].get("bebas") and not KELOMPOK.search(R[i - 1]["teks"]):
            # judul bernomor + tepat satu baris harga tanpa nomor + nomor berikutnya -> satu nama yang melipat
            a, m = TK[i - 1][0][-1], i + 1
            if m >= n or any(t[0] == a[0] and t[1] == a[1] + 1 for t in TK[m][0][:1]):
                lipat = TK[i - 1][1].strip()
        jalur = [(s["teks"], s["butir"], s["kls"], s["rank"] if s["rank"] is not None else 0) for s in S]
        # "- dr. Spesialis" di bawah "1. Test Alergi 125.000": induknya butir berharga itu
        if r["harga"] and not baru and hb and hb["tg"] == tg and not (ORANG.match(hb["teks"]) and ORANG.match(r["teks"])) and not ((UKURAN.match(hb["teks"]) or KELOMPOK.search(hb["teks"])) and (UKURAN.match(r["teks"]) or KELOMPOK.search(r["teks"]))) and ((r.get("pecah") and (not hb["pecah"] or (not tk and hb["sel"]))) or (tk and tk[-1][0] == "-")) and not any(s["i"] > hb["i"] for s in S):
            jalur.append((hb["teks"], True, False, 3))
        out.append(dict(jenis=tk[-1][0] if tk else "", nilai=tk[-1][1] if tk else 0, isi=sisa.strip(), jalur=jalur, lipat=lipat, induk=next((s["i"] for s in reversed(S) if not s["kls"]), None)))
        if r["harga"]:
            for s_ in S:
                anak[s_["i"]] += not r.get("pecah")
            if baru and not r["kelas"]:
                hb = dict(i=i, teks=sisa.strip(" :;."), tg=tg, pecah=bool(r.get("pecah")), sel=bool(tk and tk[0][2]))
            elif baru or not (r.get("pecah") or (tk and tk[-1][0] == "-")):
                hb = None
        elif len(re.sub(r"[^A-Za-z0-9]", "", sisa)) >= 2:
            a = tk[-1] if tk else ("", 0, False)
            if pakai and a[0] != "-":
                a = (*pakai, a[2])
            # "1. Dokter Umum" bernomor tetap tingkat 0 untuk urusan penutupan, tetapi ditandai pelaku/pecahan (2)
            S.append(dict(jn=a[0], v=a[1], teks=sisa.strip(" :;."), butir=butir[i], kls=kls, tg=tg, bebas=beb, x=(r.get("xn") if a[2] else r.get("x")) if not beb else None, rank=rank if rank is not None else 2 if r.get("pelaku") or r.get("pecah") else 0, i=i))
            akhir.append({} if tk else akhir[-1])
    return out, D, anak


def bagi_nomor(R):
    """Sel nomor tanpa garis pemisah yang memuat nomor beberapa butir ("11 12" di samping "Pemasangan ETT", a, b, c, "Suctioning",
    a, b, c): nomornya dibagikan berurutan ke baris yang bukan anak (tanpa "a."/"-" dan bukan pecahan)."""
    R, n, i = list(R), len(R), 0
    while i < n:
        no = re.sub(r"[|_~:;,.]+", " ", str(R[i]["no"] or "")).strip()
        nm = [int(x) for x in no.split()] if re.fullmatch(r"\d{1,3}(?:\s+\d{1,3})+", no) else []
        if len(nm) < 2 or any(b != a + 1 for a, b in zip(nm, nm[1:])) or R[i].get("tanpa_no"):
            i += 1
            continue
        sama = lambda k: re.sub(r"[|_~:;,.]+", " ", str(R[k]["no"] or "")).strip() == no  # noqa: E731
        j = i
        while j < n and (sama(j) or (not R[j]["no"] and R[j].get("tg") == R[i].get("tg") and any(sama(k) for k in range(j + 1, min(j + 4, n))))):
            j += 1
        butir = [k for k in range(i, j) if not satu(R[k]["teks"]) and not R[k].get("pecah")]
        q, kini = 0, nm[0]
        for k in range(i, j):
            if k in butir and q < len(nm):
                kini, q = nm[q], q + 1
            R[k] = dict(R[k], no=str(kini))
        i = j
    return R


ORANG = re.compile(r"(?i)^\W*(?:[a-z0-9]\s*[.)]\s*)?(?:dokter|dr\b|drg\b|perawat|bidan|paramedi[sk]|ners|psikolog|apoteker)")
KELOMPOK = re.compile(r"(?i)\b(?:terdiri\s+(?:dari|atas)|antara\s+lain|meliputi)\b")
UKURAN = re.compile(r"(?i)^\W*(?:[a-z0-9]{1,4}\s*[.)]\s*)?(?:(?:tindakan|operasi|pelayanan|pemeriksaan|terapi|medi[sk]|non|operatif|kategori|gol\w*|[a-z]*fisioterapi)\s+)*"
                    r"(?:sederhana|ringan|kecil|sedang|besar|berat|khusus|canggih)(?:\s*/?\s*(?:sederhana|ringan|kecil|sedang|besar|berat|khusus|canggih))*\W*(?:[ivx]{1,3}|\d|[a-d])?\W*$")


def isi_kelompok(R):
    """Harga kelompok: "Kecil, terdiri dari tindakan antara lain : 950.000" atau "TINDAKAN MEDIK SEDANG 150.000" diikuti daftar
    tindakan tanpa harga. Daftar itu isi kelompoknya, bukan judul baris berharga berikutnya. -> ({baris berharga: [isi]}, {baris isi})"""
    isi, buang, n = {}, set(), len(R)
    for i, r in enumerate(R):
        if not r["harga"] or i + 1 >= n or R[i + 1]["harga"]:
            continue
        kel = bool(KELOMPOK.search(r["teks"]) or UKURAN.match(r["teks"]))
        j, D, V = i + 1, [], []
        tr = token(r["no"], r["teks"])[0]
        while j < n and not R[j]["harga"] and not R[j].get("bebas") and not R[j]["kelas"]:
            tk, s = token(R[j]["no"], R[j]["teks"], judul=True)
            v = (tk[-1][0].lower().strip(")j"), tk[-1][1]) if tk else None
            if tk and tr and (tk[0][0], tk[0][1]) == (tr[0][0], tr[0][1] + 1):
                break                                   # nomor berikutnya dari kelompok itu sendiri: "3 Besar" ... "4 Prosedur ..."
            huruf_ = {1: 9, 5: 22, 10: 24}.get(tk[0][1]) if tk and tk[0][0] == "R" and len(tk) == 1 else None
            if huruf_ and any(x and x[0] == "a" and 0 < huruf_ - x[1] <= 2 for x in V[-3:]):
                v = ("a", huruf_)                       # "V." sesudah "u." adalah huruf
            elif tk and tk[0][0] == "R" and tk[0][2] and not (huruf_ and sum(x is not None and x[0] == "a" for x in V) >= 5 and not UNIT.match(s)):
                break                                   # bab bernomor romawi di kolom nomornya ("V" sesudah "x." = huruf y salah baca)
            akh = next((x for x in reversed(V) if x and v and x[0] == v[0]), None)
            sambung = bool(akh and 0 < v[1] - akh[1] <= 2)
            if not sambung and (R[j].get("pelaku") or UNIT.match(s) or UKURAN.match(s) or (besar(s) and len(re.sub(r"[^A-Za-z]", "", s)) >= 6 and not (D and besar(R[D[0]]["teks"])))):
                break                                   # judul bagian berikutnya
            D.append(j)
            V.append(v)
            j += 1
        # baris terakhir sebelum pecahan biasa ("a. < 5 cm") adalah judul pecahan itu, bukan isi
        if D and D[-1] == j - 1 and j < n and R[j]["harga"] and R[j].get("pecah") and not (UKURAN.match(R[j]["teks"]) or KELOMPOK.search(R[j]["teks"])):
            D.pop()
        # "Kecil 44.000" lalu "Dokter Umum" / "7. Ganti Verban" adalah judul pecahan berikutnya. Isi kelompok: daftar bernomor mulai
        # dari 1 / a / -, atau sedikitnya empat baris, atau kelompoknya memang berbunyi "terdiri dari"
        awal = V[0] if V else None
        if kel and not (KELOMPOK.search(r["teks"]) or len(D) >= 3 or (awal and awal[1] <= 1 and (len(D) >= 2 or besar(r["teks"]) != besar(R[D[0]]["teks"] if D else "")))):
            D = []
        # harga tunggal diikuti daftar bernomor panjang tanpa harga ("XIX Tindakan Bedah Mulut 9.805.000": 1 s.d. 26)
        if not kel and not (awal and awal[1] == 1 and awal[0] != "-" and len(D) >= 5 and sum(x is not None for x in V) >= 0.7 * len(V)):
            D = []
        if D:
            isi[i] = [token("", R[k]["teks"])[1].strip(" :;,.") for k in D]
            buang |= set(D)
    return isi, buang


def daftar_tanpa_harga(R):
    """Baris bernomor tanpa harga yang langsung diikuti nomor berikutnya dari daftar yang sama (daftar contoh tindakan, atau baris yang
    tarifnya tidak tercetak) tidak menaungi baris berharga apa pun: butir daftar, bukan judul. Butir terakhir daftarnya tetap judul bila
    yang mengikutinya anaknya ("a.", "Kecil"). Sub-judul yang semua isinya sudah dibuang ("a. BAGIAN BEDAH UMUM", ...) dibuang pada
    putaran berikutnya. -> {baris}"""
    n = len(R)
    TK = [token(r["no"], r["teks"], judul=True) for r in R]
    S_, TK = [s for _, s in TK], [t for t, _ in TK]

    def jn(k):                                      # huruf besar dan kecil sering tertukar
        return "" if not TK[k] else "R" if TK[k][-1][0].startswith("R") else TK[k][-1][0].strip("J").lower()

    buang, ekor = set(), set()
    while True:
        I = [k for k in range(n) if k not in buang]
        baru = set()
        for p, i in enumerate(I):
            k = I[p + 1] if p + 1 < len(I) else None
            b = R[k] if k is not None else None
            if not R[i]["harga"] and not TK[i] and R[i].get("bebas") and i + 1 in buang and b and not b["harga"] and TK[k] and (TK[k][-1][1] > 1 or jn(k) == "R"):
                baru.add(i)                         # "JENIS TINDAKAN OPERATIF RINGAN" yang isinya hanya daftar contoh, lalu "B. TARIF ..."
                continue
            if not R[i]["harga"] and jn(i) == "-" and b:    # "- Kec. Sawangan (7 km)", "- Kec. Limo (12 km)", ... tanpa harga
                if jn(k) == "-" and (not b["harga"] or i in ekor):
                    baru.add(i)
                    ekor.add(k)
                elif i in ekor and jn(k) != "-" and not (b["harga"] and b.get("pecah")):
                    baru.add(i)
                continue
            if R[i]["harga"] or not TK[i] or jn(i) in ("R", "-"):
                continue
            if b and not b["harga"] and bool(b.get("bebas")) == bool(R[i].get("bebas")) and TK[k] and jn(k) == jn(i) and 1 <= TK[k][-1][1] - TK[i][-1][1] <= 3:
                baru.add(i)
                ekor.add(k)
                continue
            anak = b and TK[k] and jn(k) != jn(i) and TK[k][-1][1] <= 1
            if i in ekor:                           # butir terakhir daftar
                if not b or (b["harga"] and not (b.get("pecah") or b["kelas"] or anak)) or (not b["harga"] and not anak and (TK[k] or (besar(b["teks"]) and not besar(R[i]["teks"])))):
                    baru.add(i)
            elif b and not b["harga"] and not anak and TK[k] and jn(k) != jn(i) and not besar(R[i]["teks"]) and not UNIT.match(S_[i]) and R[i].get("bebas") and b.get("bebas"):
                baru.add(i)                         # daftar berisi satu butir di antara judul-judul
        if not baru:
            return buang
        buang |= baru


def nomor_judul(R):
    """Sel nomor bab yang digabung ke bawah ("X" untuk "Tindakan Kebidanan" dan semua butirnya) terbaca di baris-baris butirnya
    saja: nomor itu dikembalikan ke baris judul tepat di atasnya."""
    R = list(R)
    for i in range(len(R) - 2):
        a, b, c = R[i], R[i + 1], R[i + 2]
        if a["harga"] or a["no"] or a.get("bebas") or not b["no"] or b.get("tg") != a.get("tg") or satu(a["teks"], judul=True):
            continue
        h = lambda r: re.sub(r"[^A-Za-z0-9 ]", "", str(r["no"] or "")).split()  # noqa: E731
        if h(b) and re.fullmatch(r"[IVX]{1,6}|[A-Z]", h(b)[0]) and (h(c)[:1] == h(b)[:1] or (len(h(b)) >= 2 and h(b)[1] in ("1", "a", "A"))) and not (i and h(R[i - 1])[:1] == h(b)[:1]):
            R[i] = dict(a, no=h(b)[0])
    return R


def nomor_gabungan(R):
    """Sel nomor yang menaungi judul dan baris-baris di bawahnya ("2" di samping "AUTOCLAVE:" dan "Diatas 5 kg"): nomor yang terulang
    persis di bawah judulnya bukan nomor baris itu."""
    R = list(R)
    for i, r in enumerate(R):
        if r["harga"] or not r["no"] or not re.search(r"\d|^[IVX]+\W*$", str(r["no"])):
            continue
        j = i + 1
        while j < len(R) and R[j]["harga"] and R[j]["no"] == r["no"] and R[j].get("tg") == r.get("tg"):
            if not satu(R[j]["teks"]):
                R[j] = dict(R[j], no="")
            j += 1
    return R


def nomor_di_strip(R):
    """Sel nomor gabungan yang angkanya tercetak di tengah, sejajar salah satu butir "-" ("1" di samping "- Linen", padahal
    menaungi "Sterilisasi ... CSSD" dan semua butirnya): nomor itu milik judulnya, bukan butir tersebut."""
    R = list(R)
    strip = lambda r: bool(re.match(r"\s*[-–•*]\s*[A-Za-z(<>]", str(r["teks"])))  # noqa: E731
    for i, r in enumerate(R):
        # "37 | Perawatan Luka Bakar" lalu "38 | a. < 30%": butir "a." tetap anak judul di atasnya walau sel nomornya terisi
        if r["harga"] and re.fullmatch(r"\d{1,3}\W*", str(r["no"] or "")) and re.match(r"\s*a\s*[.)]\s*\S", str(r["teks"])) and i and not R[i - 1]["harga"] \
                and R[i - 1].get("tg") == r.get("tg") and re.fullmatch(r"\d{1,3}\W*", str(R[i - 1]["no"] or "")):
            R[i] = r = dict(r, no="")
        if not r["harga"] or not r["no"] or not strip(r):
            continue
        tet = [R[j] for j in (i - 1, i + 1) if 0 <= j < len(R) and R[j].get("tg") == r.get("tg") and R[j]["harga"] and strip(R[j])]
        if not any(not t["no"] for t in tet):
            continue
        j = i - 1
        while j >= 0 and R[j].get("tg") == r.get("tg") and R[j]["harga"] and strip(R[j]) and not R[j]["no"]:
            j -= 1
        if j >= 0 and not R[j]["harga"] and not R[j]["no"] and R[j].get("tg") == r.get("tg") and not satu(R[j]["teks"]):
            R[j] = dict(R[j], no=r["no"])
        R[i] = dict(r, no="")
    return R


def nomor_rapat(R):
    """Nomor salah baca di tengah daftar ("61, 69, -, -, 65"): bila dua nomor yang mengapitnya persis sejauh jumlah baris di antaranya,
    nomor di antaranya mengikuti urutan."""
    R, n = list(R), len(R)
    def v(r):
        return int(r["no"].strip(" .,)")) if r["harga"] and re.fullmatch(r"\s*\d{1,3}\s*[.,)]?\s*", str(r["no"] or "")) else None
    i = 0
    while i < n:
        j = i
        while j + 1 < n and R[j + 1]["harga"] and R[i]["harga"] and R[j + 1].get("tg") == R[i].get("tg"):
            j += 1
        V = [(k, v(R[k])) for k in range(i, j + 1)]
        V = [(k, x) for k, x in V if x is not None]
        a = 0
        while a < len(V) - 1:
            b = next((b for b in range(a + 1, min(a + 7, len(V))) if V[b][1] - V[a][1] == V[b][0] - V[a][0]), None)
            if b is None:
                a += 1
                continue
            for k in range(V[a][0] + 1, V[b][0]):   # baris di antaranya: nomornya kosong atau salah baca; yang berhuruf sendiri dibiarkan
                if not satu(R[k]["teks"]) and not re.match(r"\s*\d", R[k]["teks"]) and not R[k].get("pecah") and (v(R[k]) is not None or not re.search(r"[A-Za-z]", str(R[k]["no"] or ""))):
                    R[k] = dict(R[k], no=re.sub(r"\d+", str(V[a][1] + k - V[a][0]), str(R[V[a][0]]["no"])))
            a = b
        i = j + 1
    return R


def susun_induk(R):
    R = nomor_rapat(nomor_di_strip(nomor_gabungan(nomor_judul(bagi_nomor(R)))))
    n = len(R)
    TK = [([], r["teks"]) if r.get("tanpa_no") else token(r["no"], r["teks"], judul=not r["harga"]) for r in R]
    for i in range(n - 1):
        m = re.match(r"^\s*(a|1|A)\s+(?=\S)", TK[i][1])
        if m and (not TK[i][0] or TK[i][0][-1][2]) and R[i]["harga"]:
            b = TK[i + 1][0][-1:]
            if b and b[0][1] == 2 and b[0][0].strip(")") == {"a": "a", "1": "1", "A": "A"}[m.group(1)] and not b[0][2]:
                TK[i] = (TK[i][0] + [(b[0][0], 1, False)], TK[i][1][m.end():])
    for i in range(n - 1):
        # nomor baris berikutnya ikut terbaca di sel nomor anak terakhir: "12 | b. Di mata", "12 | Pasang Spalk"
        a, b = TK[i][0], TK[i + 1][0]
        if len(a) == 2 and a[0][2] and not a[1][2] and a[1][0] in ("a", "a)") and a[1][1] > 1 and len(b) == 1 and b[0][:2] == a[0][:2] and b[0][2]:
            TK[i] = (a[1:], TK[i][1])
    utuh = huruf_nama(R, TK)
    utuh.update(nomor_lengket(R, TK))
    butir = [False] * n
    for _ in range(2):
        out, D, anak = _urai(R, TK, butir)
        # judul bernomor = butir bila daftarnya juga memuat butir berharga (tetangga langsung, atau separuh isi daftar) dan anaknya
        # sedikit; judul dengan banyak anak bernama utuh adalah judul kelompok
        baru = [False] * n
        for isi in D:
            p = sum(h for _, h in isi)
            for k, (i, h) in enumerate(isi):
                if not h and not R[i]["kelas"] and p:
                    dekat = any(0 <= j < len(isi) and isi[j][1] for j in (k - 1, k + 1))
                    baru[i] = (dekat or p >= 0.5 * len(isi)) and anak[i] <= 8
        if baru == butir:
            break
        butir = baru
    for i, o in enumerate(out):                     # jumlah baris berharga di bawah judul terdekatnya
        o["utuh"] = utuh.get(i, "")
        o["saudara"] = anak[o["induk"]] if o["induk"] is not None else 0
    return out


if __name__ == "__main__":
    def cetak(uji):
        R = [dict(no=u[0], teks=u[1], harga=bool(u[2]), kelas=bool(u[3]), tg=0, bebas=len(u) > 4 and u[4] == "b", pelaku=bool(re.match(r"(?i)^\W*([a-z][.)])?\s*(dokter|dr\.|perawat)", u[1])),
                  pecah=bool(re.search(r"(?i)^\W*([a-z][.)])?\s*(kecil|sedang|besar|<|\d+ ?-)", u[1]))) for u in uji]
        for u, o in zip(uji, susun_induk(R)):
            if u[2]:
                print(f"{u[0]:5} {u[1]:28}", " > ".join(t + ("*" if b else "") + ("#" if k else "") for t, b, k, _ in o["jalur"]), "| lipat " + o["lipat"] if o["lipat"] else "")
        print()
    cetak([("II", "TARIF RANAP", 0, 0), ("4", "SUNTIKAN/KALI", 1, 0), ("5", "PASANG INFUS", 0, 0), ("", "< 1 Tahun", 1, 0), ("", "1-5 Tahun", 1, 0), ("6", "LEPAS INFUS", 1, 0), ("7", "Jahitan", 0, 0),
           ("", "a. kecil", 1, 0), ("", "b. besar", 1, 0), ("III", "ICU", 0, 0), ("1", "PEKARYA", 1, 0), ("2", "Kelas III :", 0, 1), ("", "-dengan dokter", 1, 0), ("3", "Kelas II :", 0, 1), ("", "-dengan dokter", 1, 0)])
    cetak([("", "H. INSTALASI GIZI", 0, 0, "b"), ("", "1. ASUHAN NUTRISI", 0, 0, "b"), ("1", "Umum", 1, 0), ("2", "Khusus gizi", 1, 0), ("", "2. KONSULTASI GIZI", 0, 0, "b"), ("1", "Umum", 1, 0), ("", "I. FARMASI", 0, 0, "b"), ("1", "Resep", 1, 0)])
    cetak([("", "BEDAH UMUM", 0, 0), ("3", "Hecting", 0, 0), ("", "Dokter Spesialis", 0, 0), ("", "a. Hecting 1-5 cm", 1, 0), ("", "b. Hecting 6-10 cm", 1, 0), ("", "Perawat", 0, 0), ("", "a. < 10 cm", 1, 0), ("4", "Venasectie", 0, 0), ("4", "a. Dokter Spesialis", 1, 0),
           ("4", "b. Dokter Umum", 1, 0), ("5", "Ganti Verban", 0, 0), ("", "a. Dokter Spesialis", 0, 0), ("5", "Kecil", 1, 0), ("5", "Sedang", 1, 0), ("", "b. Perawat", 0, 0), ("5", "Kecil", 1, 0), ("6", "WT", 0, 0), ("6", "< 5 cm", 1, 0), ("7", "Eksterpasi clavus", 1, 0),
           ("8", "Test alergi", 1, 0), ("8", "- dr. Spesialis", 1, 0), ("9", "Anoskopi", 1, 0)])
    cetak([("", "1 KECIL", 0, 0), ("", "a. Kelas 2", 1, 1), ("", "j. Isolasi", 1, 0), ("", "k. Kamar Bersalin", 1, 0), ("", "1. One Day Care", 1, 0), ("2", "SEDANG", 0, 0), ("", "a. Kelas 2", 1, 1), ("", "b. ICU", 1, 0)])
