"""Susunan induk-anak baris tabel tarif dari penomorannya (I, A, 1, a, -, tanpa nomor).

Masukan: daftar baris urut baca satu dokumen, tiap baris dict(no=teks kolom nomor mentah, teks=teks nama mentah, harga=bool,
kelas=bool (baris yang isinya hanya kelas)). Keluaran untuk tiap baris:
  jalur    : judul-judul terbuka di atas baris itu, dari luar ke dalam: [(teks, butir, kelas)]
             butir = judul bernomor yang satu daftar dengan butir berharga ("5. PASANG INFUS" di antara "4. SUNTIKAN 7.000" dan
             "6. LEPAS INFUS 37.700"); anaknya ("< 1 Tahun") tidak berarti tanpa judul itu
             kelas = judul yang hanya berisi kelas ("KELAS III")
  kategori : judul kelompok terdekat (bukan butir, bukan kelas)
  lipat    : teks judul bernomor tepat di atasnya bila baris ini sebenarnya lanjutan namanya ("1. Pencabutan Gigi" / "Tiap Elemen 10.000")
"""
import re

ROMAWI = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12, "XIII": 13, "XIV": 14, "XV": 15, "XVI": 16,
          "XVII": 17, "XVIII": 18, "XIX": 19, "XX": 20, "XXI": 21, "XXII": 22, "XXIII": 23, "XXIV": 24, "XXV": 25}
UNIT = re.compile(r"(?i)^\W*(?:tarif\s+)?(?:poli\w*|instalasi|unit|ruang\w*|pelayanan|layanan|laborator\w*|radiolog\w*|klinik|kamar operasi|bagian|bidang|kelompok|golongan|jenis|"
                  r"rawat (?:jalan|inap|darurat)|tindakan (?:medi[sk]|keperawatan|kebidanan|di|pada|poli\w*|operatif|non|ruang|dokter|spesialis|bedah|paramedi[sk])|pemeriksaan (?:laborator\w*|radiolog\w*|"
                  r"penunjang|patologi|kimia|elektro\w*)|hematologi|kimia (?:klinik|darah)|urinalis\w*|mikrobiologi|imunologi|serologi|fisioterapi|rehabilitasi|penunjang|"
                  r"gigi dan mulut|bedah|kebidanan|paket|lain|iii?\b|[a-z]\b)")


def tanda(no, teks):
    """(jenis, nilai, sisa teks): jenis 'R' romawi, 'A', '1', 'n.n' (kedalaman), 'a', '-', '' tanpa nomor. Gaya penutup ikut
    membedakan jenis ("1." dan "1)")."""
    def satu(s):
        m = re.match(r"^\s*\(?\s*(\d{1,3}(?:\.\d{1,3})+)\s*[.)]?\s*", s)
        if m:
            d = m.group(1).split(".")
            return f"n{len(d)}", int(d[-1]), s[m.end():]
        m = re.match(r"^\s*(\(?)\s*(\d{1,3})\s*([.)]?)(?=\s|$|[A-Za-z(])", s)
        if m and (m.group(3) or not s[m.end():].strip() or s is no):
            return "1" + (")" if m.group(3) == ")" else ""), int(m.group(2)), s[m.end():]
        m = re.match(r"^\s*\(?\s*([IVX]{1,6})\s*([.)]?)(?=\s|$)", s)
        if m and m.group(1) in ROMAWI and (m.group(2) or s is no):
            return "R", ROMAWI[m.group(1)], s[m.end():]
        m = re.match(r"^\s*\(?\s*([A-Z])\s*([.)])(?=\s|$|[A-Z])", s) or (re.match(r"^\s*([A-Z])()\s*$", s) if s is no else None)
        if m:
            return "A", ord(m.group(1)) - 64, s[m.end():]
        m = re.match(r"^\s*\(?\s*([a-z])\s*([.)])\s*", s) or (re.match(r"^\s*([a-z])()\s*$", s) if s is no else None)
        if m:
            return "a" + (")" if m.group(2) == ")" else ""), ord(m.group(1)) - 96, s[m.end():]
        m = re.match(r"^\s*[-–—•*·>+]\s*(?=\S)", s)
        if m:
            return "-", 0, s[m.end():]
        return None
    no = re.sub(r"[|_~:;,]+", " ", str(no or "")).strip()
    if no:
        r = satu(no)
        if r:
            r2 = satu(teks) if re.match(r"^\s*(?:[a-z]\s*[.)]|[-–•])", teks) else None     # "3 | a. Besar": butir anak yang menempel di nomor induk
            return r2 or (r[0], r[1], teks)
    return satu(teks) or ("", 0, teks)


def susun_induk(R):
    n = len(R)
    T = [tanda(r["no"], r["teks"]) for r in R]
    # judul bernomor dianggap butir bila tetangga senomornya (nilai +-1, jenis sama) berharga
    butir = [False] * n
    for i in range(n):
        if R[i]["harga"] or not T[i][0] or T[i][0] == "-" or R[i]["kelas"]:
            continue
        jn, v = T[i][0], T[i][1]
        for arah in (1, -1):
            k = i + arah
            lewat = 0
            while 0 <= k < n and lewat < 90:
                lewat += 1
                if T[k][0] == jn:
                    if T[k][1] == v + arah:
                        butir[i] = butir[i] or R[k]["harga"]
                        break
                    if (arah == 1 and T[k][1] <= v) or (arah == -1 and T[k][1] >= v):
                        break
                k += arah
    out, S = [], []                                 # S: tumpukan judul terbuka [(jenis, teks, butir, kelas, kelompok tabel)]
    for i in range(n):
        jn, v, sisa = T[i]
        judul, kls = not R[i]["harga"], R[i]["kelas"] and not R[i]["harga"]
        if jn:
            # tutup sampai judul sejenis (saudara); judul yang lebih dalam ikut tertutup
            k = next((k for k in range(len(S) - 1, -1, -1) if S[k][0] == jn), None)
            if k is not None:
                S = S[:k]
            elif judul and jn == "R":               # kelompok utama baru
                S = []
        elif judul and not kls:
            # judul tanpa nomor: menutup judul tanpa nomor sebelumnya beserta isinya, dan semua butir
            k = next((k for k in range(len(S) - 1, -1, -1) if S[k][0] == ""), None)
            S = [s for s in (S if k is None else S[:k]) if not s[2]]
        # judul kelas menutup judul kelas sebelumnya; ia hanya berlaku di kelompok tabelnya sendiri
        S = [s for s in S if not s[3] or not (kls or s[4] != R[i].get("tg", 0))]
        lipat = ""
        if R[i]["harga"] and not jn and i and not R[i - 1]["harga"] and T[i - 1][0] not in ("", "R", "A", "-") and not R[i - 1]["kelas"]:
            # judul bernomor + tepat satu baris harga tanpa nomor + nomor berikutnya -> satu nama yang melipat
            m = i + 1
            if m >= n or (T[m][0] == T[i - 1][0] and T[m][1] == T[i - 1][1] + 1):
                lipat = T[i - 1][2].strip()
        out.append(dict(jenis=jn, nilai=v, isi=sisa.strip(), jalur=[s[1:4] for s in S], lipat=lipat,
                        kategori=next((s[1] for s in reversed(S) if not s[2] and not s[3]), "")))
        if judul and len(re.sub(r"[^A-Za-z0-9]", "", sisa)) >= 2:
            S.append((jn, sisa.strip(" :;."), butir[i], kls, R[i].get("tg", 0)))
    return out


if __name__ == "__main__":
    uji = [("II", "TARIF RANAP", 0, 0), ("4", "SUNTIKAN/KALI", 1, 0), ("5", "PASANG INFUS", 0, 0), ("", "< 1 Tahun", 1, 0), ("", "1-5 Tahun", 1, 0), ("6", "LEPAS INFUS", 1, 0), ("7", "Jahitan", 0, 0),
           ("", "a. kecil", 1, 0), ("", "b. besar", 1, 0), ("III", "ICU", 0, 0), ("1", "PEKARYA", 1, 0), ("2", "Kelas III :", 0, 1), ("", "-dengan dokter", 1, 0), ("3", "Kelas II :", 0, 1), ("", "-dengan dokter", 1, 0)]
    for u, o in zip(uji, susun_induk([dict(no=a, teks=b, harga=bool(c), kelas=bool(d)) for a, b, c, d in uji])):
        print(u[:3], o)
