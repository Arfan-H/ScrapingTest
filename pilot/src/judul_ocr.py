"""Judul bagian di dataset OCR, dari tiga daftar yang disusun dengan melihat halaman scannya:

- kategori_manual_ocr.csv: di beberapa halaman, judul kelompok kecil terbawa ke baris sesudahnya (butir 11 "Pemasangan Bidai" masih
  di bawah "Rawat Luka Bakar"). Kategori baris di rentang tinggi itu diganti judul yang benar.
- judul_induk_ocr.csv: judul bagian sebelumnya yang tertinggal di rantai judul ("Urine > Kimia") dibuang dari rantainya.
- judul_ikut_nama.csv: judul yang harus ikut ke nama, karena barisnya hanya menyebut objek, peserta, atau kelompoknya
  ("IgE RAST" + "Susu", "Parkir" + "Mobil", "MRI" + "Katagori I"). "{nama}" menandai letak nama; tanpa itu hasilnya "judul - nama".
  Baris yang namanya sudah memuat semua kata judul dilewati (kecuali = "-" mematikan aturan ini).
"""
import csv
import os
import re

CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config")
PEMISAH = " > "
NOMOR = re.compile(r"^(?:(?:\d{1,2}|[IVX]+\.\d+)[.)]?|[IVX]+[.)]|[IVX]{2,}(?:\s+I)?|o)\s+(?=[A-Za-z]{3})")


def _baca(nama):
    return list(csv.DictReader(open(os.path.join(CFG, nama), encoding="utf-8"), delimiter=";"))


def _kata(s):
    return {w[:5] for w in re.findall(r"[a-z]{4,}", s.lower())}


def kategori_manual(T):
    for r in _baca("kategori_manual_ocr.csv"):
        m = T.file.str.startswith(r["awalan"]) & (T.halaman == int(r["halaman"])) & T.y.astype(float).between(float(r["dari"]), float(r["sampai"]))
        k = r["kategori"]
        for i in T.index[m]:
            L = T.at[i, "judul_induk"].split(PEMISAH)
            L = L[:L.index(k) + 1] if k in L else [x for x in L if x != T.at[i, "kategori_asli"]] + [k]
            T.at[i, "judul_induk"] = PEMISAH.join(x for x in L if x)
        T.loc[m, "kategori_asli"] = k
    return T


def rantai(T):
    A = {}
    for r in _baca("judul_induk_ocr.csv"):
        A.setdefault(r["awalan"], []).append((r["buang"], re.compile(r["bila_diikuti"])))

    def rapi(f, j):
        L = [x for x in j.split(PEMISAH) if x]
        aturan = A.get(f[:6], [])
        i = 0
        while i < len(L) - 1:
            if any(L[i] == b and rx.search(L[i + 1]) for b, rx in aturan):
                del L[i]
                i = 0
            else:
                i += 1
        L = [NOMOR.sub("", x) for x in L]
        return PEMISAH.join(x for i, x in enumerate(L) if i == 0 or x.lower() != L[i - 1].lower())

    M = {k: rapi(*k) for k in set(zip(T.file, T.judul_induk))}
    T["judul_induk"] = [M[k] for k in zip(T.file, T.judul_induk)]
    T["kategori_asli"] = T.kategori_asli.str.replace(r"^o\s+(?=[A-Z]{3})", "", regex=True)
    return T


def nama_lengkap(nama, kategori, judul):
    if "{nama}" in judul:
        return judul.replace("{nama}", nama)
    akhir = kategori.split(" - ")[-1] + " - "
    return f"{judul} - {nama[len(akhir):] if nama.startswith(akhir) else nama}"


def ikut_nama(T):
    """-> jumlah baris yang namanya dilengkapi"""
    N, K = T.nama_asli.tolist(), T.kategori_asli.tolist()
    per = {}                                                    # (awalan file, kategori) -> nomor baris
    for i, k in enumerate(zip(T.file.str[:6], K)):
        per.setdefault(k, []).append(i)
    sudah = set()
    for r in _baca("judul_ikut_nama.csv"):
        rx, syarat = re.compile(r["kategori"], re.I), re.compile(r["nama"]) if r["nama"] else None
        kecuali = re.compile(r["kecuali"]) if r["kecuali"] not in ("", "-") else None
        kata = _kata(r["judul"].replace("{nama}", " "))
        baris = [i for (f, k), L in per.items() if f.startswith(r["awalan"]) and rx.fullmatch(k) for i in L
                 if i not in sudah and not (syarat and not syarat.search(N[i])) and not (kecuali and kecuali.search(N[i]))]
        if not baris:
            print("aturan judul tanpa baris:", r["awalan"], r["kategori"], r["nama"])
        for i in baris:
            if r["kecuali"] == "-" or not kata or not kata <= _kata(N[i]):
                N[i] = nama_lengkap(N[i], K[i], r["judul"])
                sudah.add(i)
    T["nama_asli"] = N
    return len(sudah)


def terapkan(T):
    for k in ("nama_asli", "kategori_asli", "judul_induk"):
        T[k] = T[k].fillna("").astype(str)
    T = rantai(kategori_manual(T))
    print("nama yang dilengkapi judulnya:", ikut_nama(T))
    return T
