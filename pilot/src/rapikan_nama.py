"""Rapikan ejaan nama dari scan tanpa mengubah isinya: spasi yang hilang antar kata ("TARIFPERAWATAN" -> "TARIF PERAWATAN"),
huruf/angka yang menempel ("Jahitan11-20" -> "Jahitan 11-20"), dan huruf yang salah baca pada nama yang mesinnya tidak sepakat.

Kata dikenal = muncul di >= 3 dokumen dataset v2, atau di >= 2 dokumen scan dengan ketiga mesin sepakat. Pemisahan hanya
memakai potongan yang sangat umum (>= 15 dokumen). Keputusan yang meragukan dicatat di pilot/config/ejaan_ocr.csv (kata; ganti),
hasil tinjauan tangan, dan didahulukan.
"""
import collections
import csv
import functools
import gzip
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "out", "dataset", "tarif.csv.gz")
EJAAN = os.path.join(HERE, "..", "config", "ejaan_ocr.csv")
PENDEK = {"di", "ke", "dr", "ct", "tb", "or", "usg", "vip", "icu", "igd", "dan", "per", "non", "oleh", "atau", "anak", "gigi", "luka", "kaki", "mata", "foto", "paru", "obat", "alat", "post", "laki"}

# awalan istilah medis tidak pernah menjadi kata sendiri; istilah majemuknya dianggap satu kata umum
AWALAN = {"trans", "gastro", "intra", "extra", "ekstra", "para", "kardio", "radio", "endo", "neuro", "neuo", "uretero", "uretro", "elektro", "electro", "imuno", "immuno", "supra", "hemi", "mega",
          "peri", "recto", "thoraco", "labio", "retro", "sono", "trombo", "fistula", "alkali", "nasi", "cyro", "alfa", "termi", "tomi", "grafi", "otomi", "plasti", "grafie", "graphy", "auri", "temporo", "mandi"}
MAJEMUK = ("gastrointestinal transuretra transurethra transurethral paratiroid intrakranial extrakranial ekstrakranial kardiovaskular radioterapi radiosurgical radiografi antepartum postpartum "
           "intravena intrakoroner serbaguna selain").split()


@functools.lru_cache(maxsize=1)
def frekuensi_v2():
    """Jumlah dokumen dataset v2 yang memuat tiap kata (huruf kecil)."""
    D = collections.defaultdict(set)
    with gzip.open(DATA, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            for w in re.findall(r"[a-z]{2,}", (r["nama_asli"] + " " + r["kategori_asli"]).lower()):
                D[w].add(r["dokumen_id"])
    return {w: len(d) for w, d in D.items()}


def muat_ejaan(p=EJAAN):
    """-> ({kata: ganti} untuk semua dokumen, {awalan file: [(potongan teks, ganti)]} khusus satu dokumen, hasil mencocokkan gambar)."""
    umum, khusus = {}, collections.defaultdict(list)
    for r in csv.DictReader(open(p, encoding="utf-8"), delimiter=";") if os.path.exists(p) else []:
        if r.get("awalan"):
            khusus[r["awalan"]].append((r["kata"], r["ganti"]))
        else:
            umum[r["kata"]] = r["ganti"]
    return umum, khusus


class Ejaan:
    def __init__(self, tambahan=()):
        self.D = frekuensi_v2()
        self.kenal = {w for w, n in self.D.items() if n >= 3} | set(tambahan)
        self.umum = {w: n for w, n in self.D.items() if (n >= 15 and len(w) >= 4) or (w in PENDEK and n >= 3)}
        self.umum = {w: n for w, n in self.umum.items() if w not in AWALAN}
        self.umum.update({w: max(30, self.umum.get(w, 0)) for w in MAJEMUK})
        self.kenal |= set(MAJEMUK)
        self.N = sum(self.umum.values())
        self.tangan, self.khusus = muat_ejaan()

    @functools.lru_cache(maxsize=None)
    def pisah(self, w):
        """Potongan kata umum untuk kata tak dikenal (huruf kecil) -> [potongan] | None."""
        n = len(w)
        if n < 7 or w in self.kenal:
            return None
        best = [(0.0, 0, 0)] + [None] * n
        for i in range(1, n + 1):
            for j in range(max(0, i - 18), i):
                p = w[j:i]
                if best[j] is not None and p in self.umum:
                    s = best[j][0] + math.log(self.umum[p] / self.N) - 1.5
                    if best[i] is None or s > best[i][0]:
                        best[i] = (s, j, best[j][2] + 1)
        if best[n] is None or best[n][2] < 2:
            return None
        out, i = [], n
        while i:
            j = best[i][1]
            out.insert(0, w[j:i])
            i = j
        return out if len(out) <= 1 + n // 5 and sum(len(p) <= 3 for p in out) <= 1 else None

    def kata(self, m):
        """Satu rangkaian huruf -> ejaan rapi (bentuk huruf besar/kecil asli dipertahankan)."""
        t = m if isinstance(m, str) else m.group(0)
        g = self.tangan.get(t.lower())
        if g is not None:
            return gaya(t[:1] + t[1:].lower() if not t.isupper() else t, g)
        # batas huruf kecil -> huruf besar: "TindakanPenunjang"
        b = re.sub(r"(?<=[a-z]{3})(?=[A-Z][a-z]{2})", " ", t)
        if " " in b:
            return " ".join(self.kata(x) for x in b.split())
        p = self.pisah(t.lower())
        if p:
            out, i = [], 0
            for x in p:
                out.append(t[i:i + len(x)])
                i += len(x)
            return " ".join(out)
        return t

    def nama(self, s, file=""):
        for a, b in self.khusus.get(file[:6], []) if file else []:
            s = s.replace(a, b)
        s = re.sub(r"[A-Za-z]{4,}", self.kata, s)
        # "Jahitan11"; rumus kimia dan nama virus ("AgNO3", "Baso4", "Covid19") dibiarkan
        s = re.sub(r"(?<![A-Za-z])([A-Za-z]{4,})(?=\d)", lambda m: m.group(1) + (" " if m.group(1).lower() in self.kenal and not re.fullmatch(r"(?i)agno|baso|covid", m.group(1)) else ""), s)
        # "6Parameter", "D3dari", "KelasI"; dan l kecil di tempat I: "lnsisi", "lnfus"
        s = re.sub(r"(?<=\d)(?=([A-Za-z]{4,}))", lambda m: " " if m.group(1).lower() in self.kenal else "", s)
        s = re.sub(r"(?<=\bD[1-4])(?=DAN\b)|(?<=\b[Kk]elas)(?=I{1,3}\b)", " ", s)
        s = re.sub(r"\bln(?=[a-z]{2})", "In", s)
        s = re.sub(r"(?<=[A-Za-z]{2})\((?=[A-Za-z0-9])(?!OH\))", " (", s)
        s = re.sub(r"(?<=[A-Za-z]),(?=[A-Za-z])", ", ", s)
        s = re.sub(r"\)(?=[A-Za-z]{2})", ") ", s)
        s = re.sub(r"(?i)\bsp\s*02(?![\d.,])", "SpO2", s)
        s = re.sub(r"(?<![\d.,])02(?![\d.,])", "O2", s)                   # oksigen yang diketik dengan nol: "Pemasangan 02"
        return re.sub(r"\s+", " ", s).strip()


def gaya(t, g):
    if t.isupper():
        return g.upper()
    if t[:1].isupper():
        return " ".join(x[:1].upper() + x[1:] for x in g.split())
    return g


if __name__ == "__main__":
    E = Ejaan()
    for x in ("TARIFPERAWATAN/HARI", "PencabutangigiSulung", "Kontrolorto cekat", "AngkatJahitan11-20", "Hidronefrosis", "TindakanPenunjang", "Elektrokardiografi", "OPERASIKHUSUS", "jaringanlunak"):
        print(x, "->", E.nama(x))
