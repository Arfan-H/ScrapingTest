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
                  r"rawat (?:jalan|inap|darurat)|tindakan (?:medi[sk]|keperawatan|kebidanan|di|pada|poli\w*|operatif|non|ruang|dokter|spesialis|bedah|paramedi[sk])|pemeriksaan (?:laborator\w*|radiolog\w*|"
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
            for jb, vb, sb in (("a", 12, ("1", 1)), ("a)", 12, ("1)", 1)), ("A", 9, ("R", 1)), ("A", 22, ("R", 5)), ("A", 24, ("R", 10))):
                if (jn, v) == sb and any(jb in a and a[jb][0] == vb - 1 for a in akhir[lo:]):
                    jn, v = jb, vb
                    break
            if jn == "aa":
                jn = next((j for a in reversed(akhir[lo:]) for j in ("a", "a)") if j in a and 0 < v - a[j][0] <= 2), "a")
                if jn == "a" and v in (35, 61, 50) and not any("a" in a and 0 < v - a["a"][0] <= 2 for a in akhir[lo:]):
                    jn, v = "r", {35: 2, 61: 3, 50: 20}[v]
            if jn in ("a", "a)") and v == 9 and not any(jn in a and a[jn][0] in (8, 7) for a in akhir[lo:]):
                jn, v = "r", 1
            elif jn in ("a", "a)") and v in (22, 24) and any("r" in a and a["r"][0] == {22: 4, 24: 9}[v] for a in akhir[lo:]):
                jn, v = "r", {22: 5, 24: 10}[v]
            C = [(L, akhir[L][jn]) for L in range(lo, len(akhir)) if jn in akhir[L]]
            sama = [L for L in range(lo, len(S)) if S[L]["jn"] == jn and S[L]["v"] == v and S[L]["bebas"] == beb]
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
            if lanjut:
                X = [x for x in lanjut if x[1][1] == beb] or lanjut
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
                    k = next((k for k in range(len(S) - 1, lo - 1, -1) if S[k]["jn"] == jn and not S[k]["bebas"] and S[k]["tg"] == tg), None)
                    pilih = k if k is not None else pilih
            else:
                # nomor yang tidak menyambung ke daftar mana pun: tepat di bawah judul -> anak judul itu (penomoran berlanjut
                # melewati judul huruf); selain itu daftar terdekat yang nomornya lebih kecil
                maju = [L for L, c in C if c[0] < v and c[1] == beb]
                if not maju and not (i and not R[i - 1]["harga"] and not judul):
                    k = next((k for k in range(len(S) - 1, lo - 1, -1) if S[k]["jn"] == jn and S[k]["bebas"] == beb), None)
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
            akhir[pilih][jn] = (v, beb, id_, judul)
            D[id_].append([i, r["harga"]])
            milik[i] = id_
            lo, baru = pilih, True
        rank = None
        if not tk and judul and not kls:
            rank = 2 if r.get("pelaku") or r.get("pecah") else 0 if besar(sisa) else 1
            # judul tanpa nomor di dalam sel nomor yang mencakup beberapa baris: bagian butir itu
            nx = next((TK[k][0] for k in range(i + 1, min(i + 4, n)) if R[k]["harga"]), [])
            dalam = next((k for k in range(len(S) - 1, -1, -1) if nx and nx[0][2] and (S[k]["jn"], S[k]["v"]) == nx[0][:2] and S[k]["tg"] == tg and not beb), None)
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
        if r["harga"] and not tk and i and not R[i - 1]["harga"] and TK[i - 1][0] and TK[i - 1][0][-1][0] not in ("R", "A", "-") and not R[i - 1]["kelas"] and not R[i - 1].get("bebas"):
            # judul bernomor + tepat satu baris harga tanpa nomor + nomor berikutnya -> satu nama yang melipat
            a, m = TK[i - 1][0][-1], i + 1
            if m >= n or any(t[0] == a[0] and t[1] == a[1] + 1 for t in TK[m][0][:1]):
                lipat = TK[i - 1][1].strip()
        jalur = [(s["teks"], s["butir"], s["kls"], s["rank"] if s["rank"] is not None else 0) for s in S]
        # "- dr. Spesialis" di bawah "1. Test Alergi 125.000": induknya butir berharga itu
        if r["harga"] and not baru and hb and hb["tg"] == tg and ((r.get("pecah") and (not hb["pecah"] or (not tk and hb["sel"]))) or (tk and tk[-1][0] == "-")) and not any(s["i"] > hb["i"] for s in S):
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
            # "1. Dokter Umum" bernomor tetap tingkat 0 untuk urusan penutupan, tetapi ditandai pelaku/pecahan (2)
            S.append(dict(jn=a[0], v=a[1], teks=sisa.strip(" :;."), butir=butir[i], kls=kls, tg=tg, bebas=beb, rank=rank if rank is not None else 2 if r.get("pelaku") or r.get("pecah") else 0, i=i))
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


def susun_induk(R):
    R = bagi_nomor(R)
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
    for o in out:                                   # jumlah baris berharga di bawah judul terdekatnya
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
