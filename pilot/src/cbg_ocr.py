"""Tabel tarif INA-CBG hasil OCR: kode dibetulkan dari urutannya, nama yang terpotong di PDF dilengkapi dari kodenya, dan
harga diperiksa lewat perbandingan antar-kelas.

Kamus deskripsi kode (pilot/config/kamus_inacbg.csv) dibuat dari peraturan lain yang memuat kode dan deskripsi lengkap:
  python -I pilot/src/cbg_ocr.py kamus <pickle susun_ocr>
"""
import collections
import csv
import gzip
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KAMUS = os.path.join(HERE, "..", "config", "kamus_inacbg.csv")
KODE = re.compile(r"\b([A-Z])\s*-\s*(\d)\s*-\s*(\d{2})\s*-\s*(0|I{1,3})\b")
TINGKAT = {"I": "RINGAN", "II": "SEDANG", "III": "BERAT"}
TK = re.compile(r"(?i)[\s(\[]*\b(r[i!1lj]?ngan|sedan[go0]|berat)\b[\s)\]]*$")


def huruf(t):
    return re.sub(r"[^A-Z0-9]", "", str(t).upper())


class Kosakata:
    """Kata dan frekuensinya dari nama layanan dataset v2, untuk mengembalikan spasi yang hilang."""

    def __init__(self):
        C = collections.Counter()
        with gzip.open(os.path.join(HERE, "..", "out", "dataset", "tarif.csv.gz"), "rt", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                for w in re.findall(r"[A-Za-z]{2,}", r["nama_asli"]):
                    C[w.upper()] += 1
        self.semua = C
        self.C = {w: n for w, n in C.items() if n >= 60 and (len(w) >= 3 or w in ("DI", "KE", "GR"))}     # potongan yang boleh dipakai
        self.N = sum(self.C.values())

    def pisah(self, kata):
        """"PEMBULUHDARAHDAN" -> "PEMBULUH DARAH DAN". Potongan tak dikenal (istilah medis) boleh >= 5 huruf dengan denda."""
        w = kata.upper()
        if len(w) < 9 or self.semua.get(w, 0) >= 40:
            return kata
        n = len(w)
        best = [(0.0, 0)] + [(-1e9, 0)] * n
        for i in range(1, n + 1):
            for j in range(0, i):
                p = w[j:i]
                if p in self.C:
                    s = best[j][0] + math.log(self.C[p] / self.N) - 2.0
                elif i - j >= 5:
                    s = best[j][0] - 5.0 - 2.6 * (i - j)
                else:
                    continue
                if s > best[i][0]:
                    best[i] = (s, j)
        if best[n][0] < -1e8:
            return kata
        out, i = [], n
        while i:
            j = best[i][1]
            out.insert(0, w[j:i])
            i = j
        return " ".join(out)

    def rapikan(self, t):
        s = re.sub(r"(?<=[A-Za-z])([,/&(])(?=[A-Za-z])", r"\1 ", t) if " " in t or len(t) > 12 else t
        s = re.sub(r"[A-Za-z]{9,}", lambda m: self.pisah(m.group(0)), s)
        s = re.sub(r"(?<=[A-Za-z])\s*&\s*(?=[A-Za-z])", " & ", s)
        return re.sub(r"\s+", " ", re.sub(r"(?<=[a-zA-Z0-9])\(", " (", s)).strip()


TANGAN = os.path.join(HERE, "..", "config", "kamus_inacbg_tangan.csv")


def muat_kamus():
    """Deskripsi per kode; entri yang sudah diperiksa tangan (dicocokkan dengan gambar PDF) menggantikan hasil bacaan mesin."""
    K = {r["kode"]: r["deskripsi"] for r in csv.DictReader(open(KAMUS, encoding="utf-8"))} if os.path.exists(KAMUS) else {}
    if os.path.exists(TANGAN):
        K.update({r["kode"]: r["deskripsi"] for r in csv.DictReader(open(TANGAN, encoding="utf-8"), delimiter=";")})
    return K


def buat_kamus(pkl):
    import pandas as pd
    K = Kosakata()
    grup = collections.defaultdict(lambda: collections.defaultdict(lambda: [collections.Counter(), set()]))

    def tambah(kode, nama, dok):
        m = KODE.search(re.sub(r"(?<=\d\d-)[IL1!|]{1,3}\b", lambda x: "I" * len(x.group(0)), re.sub(r"\s*-\s*", "-", kode.upper())))
        if not m:
            return
        n = TK.sub("", KODE.sub(" ", re.sub(r"\s+", " ", nama))).strip(" .:-(")
        n = re.sub(r"^(?:[^A-Za-z]|\b[A-Za-z]\b)*", "", re.sub(r"\b[A-Z]-\d-\d\d-\w\b", " ", n))
        n = re.sub(r"^[IJl]\s?(?=(?:PROSEDUR|ELEKTRO|PELAYANAN|INFEKSI|GANGGUAN)\b)", "", n)
        if len(re.sub(r"[^A-Za-z]", "", n)) < 5 or re.search(r"\d{4}|\d \d|[€'!]|^YY|^DD|\(\s*RINGAN|SEDANG\)", n):
            return
        g = grup[f"{m.group(1)}-{m.group(2)}-{m.group(3)}"][huruf(n)]
        g[0][K.rapikan(n.upper())] += 1
        g[1].add(dok)
    with gzip.open(os.path.join(HERE, "..", "out", "dataset", "tarif.csv.gz"), "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if re.search(r"[A-Z]\s*-\s*\d\s*-\s*\d\d\s*-", (r.get("baris_mentah") or "").upper()):
                tambah(r["baris_mentah"], r["nama_asli"], r["dokumen_id"])
    T = pd.read_pickle(pkl)
    for r in T[T.file.str.startswith("154498") & (T.kode_pdf != "")].drop_duplicates(["halaman", "id_baris"]).itertuples():
        tambah(r.kode_pdf, r.nama_asli, "PERBUP-JOMBANG-40-2019")
    with open(KAMUS, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["kode", "deskripsi", "jumlah_dokumen", "jumlah_baris"])
        for k in sorted(grup):
            # deskripsi yang didukung dokumen terbanyak; seri dimenangkan yang lebih panjang (tidak terpotong)
            h, (c, d) = max(grup[k].items(), key=lambda kv: (len(kv[1][1]), sum(kv[1][0].values()) >= 3, len(kv[0])))
            teks = max(c.items(), key=lambda kv: (kv[1], kv[0].count(" ")))[0]
            w.writerow([k, teks, len(d), sum(c.values())])
    print(len(grup), "kode")


def betulkan_kode(baris):
    """baris = [(kode mentah, nama)] urut -> [kode rapi atau ""]. Kode yang rusak diisi dari tetangga bernama sama dan
    tingkat keparahan di namanya / urutannya (I, II, III)."""
    out = []
    for k, _ in baris:
        t = re.sub(r"\s+", "", str(k or "")).upper().replace("–", "-").strip("{}[]|.,")
        t = re.sub(r"^[I1L]([A-Z]-\d)", r"\1", t)        # garis tegak tabel yang terbaca huruf: "IJ-4-21"
        t = re.sub(r"^([A-Z])A-", r"\1-4-", t)
        t = re.sub(r"^3?1-(?=\d-\d\d)", "I-", t)
        m = re.fullmatch(r"([A-Z])-?(\d)-?(\d{2})-?(0|O|[I1L]{1,3})", t)
        out.append(f"{m.group(1)}-{m.group(2)}-{m.group(3)}-{'0' if m.group(4) in '0O' else 'I' * len(m.group(4))}" if m else "")
    n = len(out)
    for i in range(n):
        if out[i]:
            continue
        nm = huruf(TK.sub("", baris[i][1]))
        for d in (-1, 1, -2, 2):
            j = i + d
            if 0 <= j < n and out[j] and nm and huruf(TK.sub("", baris[j][1])) == nm and out[j][-2:] != "-0":
                urut = len(out[j].rsplit("-", 1)[1]) - d
                if 1 <= urut <= 3:
                    out[i] = out[j].rsplit("-", 1)[0] + "-" + "I" * urut
                    break
    # tingkat keparahan: tiga baris berurutan bernama sama = I, II, III
    for i in range(n - 2):
        b = {o.rsplit("-", 1)[0] for o in out[i:i + 3]}
        if len(b) == 1 and "" not in b and not any(o.endswith("-0") for o in out[i:i + 3]):
            if [o.rsplit("-", 1)[1] for o in out[i:i + 3]] != ["I", "II", "III"] and (i == 0 or out[i - 1].rsplit("-", 1)[0] not in b) and (
                    i + 3 >= n or out[i + 3].rsplit("-", 1)[0] not in b):
                for j, t in enumerate(("I", "II", "III")):
                    out[i + j] = next(iter(b)) + "-" + t
    return out


def nama_lengkap(nama, kode, kamus, kosa):
    """-> (nama, asal): deskripsi kode bila cocok dengan teks PDF (teks PDF awalannya atau mirip), selain itu teks PDF dengan
    spasi dikembalikan; tingkat keparahan dari kodenya."""
    from difflib import SequenceMatcher
    dasar, _, tk = kode.rpartition("-")
    teks = re.sub(r"\(\s*[A-Z]{0,7}$", "", TK.sub("", re.sub(r"(?<=[A-Z]{3})(RINGAN|SEDANG|BERAT)\)?$", r"(\1)", nama)).strip(" .:-(")).strip(" .:-(")
    ting = f" ({TINGKAT[tk]})" if tk in TINGKAT else ""
    d = kamus.get(dasar)
    if d:
        a, b = huruf(teks), huruf(d.replace("...", ""))
        if b.startswith(a) or SequenceMatcher(None, a, b[:len(a) + 2], autojunk=False).ratio() >= 0.82:
            return d + ting, "kode INA-CBG"
    return kosa.rapikan(teks) + ting, "sel"


def terapkan(T):
    """Tabel hasil susun_ocr (DataFrame): betulkan kode, lengkapi nama, periksa harga antar-kelas untuk baris berkode INA-CBG.
    Menambah kolom pola_kelas: 'cocok' | 'beda' | ''."""
    kamus, kosa = muat_kamus(), Kosakata()
    T = T.copy()
    T["pola_kelas"] = ""
    for f in T.file[T.file.str.startswith(("108282", "154498"))].unique():
        # kode yang tercetak tetapi tidak terbaca (baris terpotong garis): dikenali dari namanya yang persis satu di kamus
        balik = collections.defaultdict(list)
        for kd, ds in kamus.items():
            balik[huruf(ds)].append(kd)
        for j in T.index[(T.file == f) & (T.halaman <= 28) & (T.kode_pdf.fillna("") == "")] if f.startswith("108282") else []:
            kd = balik.get(huruf(T.at[j, "nama_sel"]), [])
            if len(kd) == 1:
                T.at[j, "kode_pdf"] = kd[0] + "-0"
        ada = T[(T.file == f) & T.kode_pdf.fillna("").str.contains(r"-\d\d", regex=True)]
        U = ada.drop_duplicates(["halaman", "id_baris"])
        kode = betulkan_kode(list(zip(U.kode_pdf, U.nama_sel)))
        for (h, i), k, ns in zip(zip(U.halaman, U.id_baris), kode, U.nama_sel):
            m = (T.file == f) & (T.halaman == h) & (T.id_baris == i)
            if not k:
                T.loc[m, "flags"] = T.loc[m, "flags"] + "|kode_tidak_terbaca"
                continue
            n, asal = nama_lengkap(ns, k, kamus, kosa)
            T.loc[m, ["kode_pdf", "nama_asli", "asal_nama"]] = [k, n, asal]
            # Kutai 22/2018: kelas II = 1,2 x kelas III dan kelas I = 1,4 x kelas III (dibulatkan ke ratusan)
            if f.startswith("108282") and h <= 23:
                d = T[m].set_index("kelas")
                if {"III", "II", "I"} <= set(d.index):
                    v = {c: int(d.at[c, "harga"]) for c in ("III", "II", "I")}
                    kira = {c: [v[b] / r[b] * r[c] for b in r if b != c] for r in ({"III": 1.0, "II": 1.2, "I": 1.4},) for c in r}
                    ok = {c: [abs(x - v[c]) <= 250 for x in kira[c]] for c in v}
                    for c in v:
                        j = d.at[c, "_idx"] if "_idx" in d else T.index[m & (T.kelas == c)][0]
                        if all(ok[c]):
                            T.at[j, "pola_kelas"] = "cocok"
                        elif all(all(abs(v[a] / q[a] * q[b] - v[b]) <= 250 for a in v for b in v if a != c and b != c) for q in ({"III": 1.0, "II": 1.2, "I": 1.4},)):
                            # dua kelas lain saling cocok: kelas ini yang salah baca; nilainya dari pola bila digitnya sejalan
                            baru = int(round(sum(kira[c]) / 2 / 100.0) * 100)
                            a, b = str(baru), str(v[c])
                            if a.startswith(b.rstrip("0")[:5]) or b.rstrip("0") and a.endswith(b) or a[:4] == b[:4]:
                                T.at[j, "harga_awal"], T.at[j, "harga"] = v[c], baru
                                T.at[j, "status_mesin"], T.at[j, "sebab_ubah"], T.at[j, "pola_kelas"] = "diperbaiki_pola", "pola kelas 1,2x / 1,4x", "dibetulkan"
                            else:
                                T.at[j, "pola_kelas"] = "beda"
    return T


if __name__ == "__main__":
    if sys.argv[1] == "kamus":
        buat_kamus(sys.argv[2])
