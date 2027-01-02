"""Nama pemeriksaan pendek (T3, T4, FT4, CA 125, CD4, LH, ...) dari buku tarif PDF teks, sebagai dataset tambahan.

Parser beku (to_standard.py) membuang baris yang nama layanannya kurang dari tiga huruf, karena kebanyakan adalah kode item,
penomoran, atau label kelas. Akibatnya pemeriksaan bernama pendek ikut hilang. Skrip ini menjalankan parser yang sama dengan satu
ambang itu dilonggarkan DI MEMORI (berkas parser, tarif.csv.gz, dan dataset v2 tidak diubah), lalu menyaring hasilnya.

Langkah:
1. --ekstrak : jalankan parser pada 514 berkas -> kandidat.csv.gz (semua baris bernama < 3 huruf; sekitar 12 menit).
2. saring    : hanya nama di DAFTAR (daftar putih) yang tabelnya cocok. Yang dibuang: kode item ("OK 117", "RJ01"), label kelas (I, II),
   jenjang pendidikan (S1, S2, S3, D3), penomoran (A, B), satuan, dan singkatan yang artinya tidak pasti (TC, WW, HD, CS, VS).
   - Nama lab butuh tabel lab: judulnya, atau sebagian besar baris lain di halaman itu (dataset v2) berkategori Laboratorium.
   - IR, ES, US butuh tabel rehabilitasi medik; SC dan D&C butuh tabel kebidanan atau operasi.
   - siap_pakai hanya bila harganya pasti: tanpa tanda masalah parser, kolom kelasnya terbaca, dan angkanya ada di teks baris PDF.
     Lainnya perlu_dicek dan tidak masuk graf.
3. Baris dataset v2 yang namanya keliru: bila baris "T4 90.000" diberi nama judul di atasnya ("HORMON"), tarif_id lama dicatat di
   menggantikan; di graf baris lamanya diganti dengan yang benar.

Keluaran: pilot/out/nama_pendek/{kandidat.csv.gz, tarif_nama_pendek.csv.gz, LAPORAN.md}
Pemakaian: python -I pilot/src/ambil_nama_pendek.py [--ekstrak]
"""
import multiprocessing as mp
import os
import re
import sys
import types
import warnings

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
from normalize import norm_name, std_category  # noqa: E402

warnings.filterwarnings("ignore")
OUT = os.path.join(ROOT, "pilot", "out", "nama_pendek")
MASALAH = {"nama_terpotong", "komponen_tidak_jumlah", "kolom_harga_tak_dikenal", "kelas_grup_tanpa_judul", "kelas_kolom_tanpa_judul",
           "harga_ambigu", "urutan_kelas_aneh", "label_kelas_tak_jelas"}
# kunci huruf besar + angka -> (nama baku, tabel yang disyaratkan; "" = tidak perlu syarat)
DAFTAR = {**{k: (k, "") for k in ("T3", "T4", "FT3", "FT4", "IT3", "CD4", "CD8")},
          "CA125": ("CA 125", ""), "CA153": ("CA 15-3", ""), "CA199": ("CA 19-9", ""), "CA724": ("CA 72-4", ""),
          "P300": ("P300", ""), "16PF": ("16 PF", ""),
          **{k: (n, "lab") for k, n in dict(NS1="NS1", LH="LH", CK="CK", HE4="HE4", C3="C3", C4="C4", CD3="CD3", IL6="IL-6", P53="P53", KI67="Ki-67", NH3="NH3",
                                           T3T4="T3/T4", HB="Hb", BT="BT", CT="CT", PT="PT", PH="pH", SI="SI", RF="RF", BJ="BJ", CA="Ca", K="K", NA="Na",
                                           CL="Cl", FE="Fe", MG="Mg").items()},
          **{k: (k, "rehab") for k in ("IR", "ES", "US")}, "SC": ("SC", "kebidanan"), "DC": ("D&C", "kebidanan"), "VT": ("VT", ""), "GV": ("GV", "")}
# yang aman disatukan dengan nama panjangnya di dataset utama ("T4 Tindakan", "LAB 97 T4", "Pemeriksaan CD 4"); dipakai gabung_ejaan
PENDEK_LAB = {k: n for k, (n, t) in DAFTAR.items() if t in ("", "lab") and k not in ("VT", "GV", "P300", "16PF", "CT", "BT", "CA", "K", "NA", "CL", "FE", "MG", "HB", "PH", "BJ")}
RX_TABEL = {"lab": r"laborat|hemat|hemos|koagul|kimia|serolog|imun|hormon|elektrolit|urin|patolog|klini[ks]|tumor|faal|cairan|darah|reflotron|tiroid|thyroid",
            "rehab": r"rehab|fis[io]+ ?terapi|terapi fisik|elektro ?terapi", "kebidanan": r"obs?g[yi]n|kebidanan|obstetri|kandungan|bedah|operasi|operatif|persalinan"}
KATEGORI = {"lab": {"Laboratorium"}, "rehab": {"Rehab Medik"}, "kebidanan": {"Kebidanan"}}
TETAP = {"lab": "Laboratorium", "rehab": "Rehab Medik", "kebidanan": "Kebidanan"}


def parser_longgar():
    """Modul parser beku dengan ambang "nama < 3 huruf dibuang" dilonggarkan; barisnya dicatat di PENDEK."""
    p = os.path.join(HERE, "to_standard.py")
    src = open(p, encoding="utf-8").read()
    lama = '''                if len(re.sub(r"[^A-Za-z]", "", name)) < 3 and pending:
                    name = pending
                pending = None
                if len(re.sub(r"[^A-Za-z]", "", name)) < 3:
                    continue
'''
    baru = '''                _pdk = 1 <= len(re.sub(r"[^A-Za-z]", "", name)) < 3
                if _pdk and pending:
                    PENDEK.append((raw.strip(), pending))
                if len(re.sub(r"[^A-Za-z]", "", name)) < 3 and pending and not _pdk:
                    name = pending
                pending = None
                if len(re.sub(r"[^A-Za-z]", "", name)) < 3 and not _pdk:
                    continue
'''
    assert src.count(lama) == 1, "parser beku berubah"
    m = types.ModuleType("to_standard_longgar")
    m.__file__, m.PENDEK = p, []
    exec(compile(src.replace(lama, baru), p, "exec"), m.__dict__)
    return m


def _satu(f):
    m = parser_longgar()
    rows = m.extract_doc(os.path.join(ROOT, "bpk_v3", "buku_tarif", "teks", f), f)
    judul = dict(m.PENDEK)
    out = []
    for r in rows:
        if len(re.sub(r"[^A-Za-z]", "", str(r["nama_asli"]))) < 3:
            out.append({k: r[k] for k in ("halaman", "kategori_asli", "nama_asli", "kelas", "varian", "komponen", "n_kolom_harga", "harga",
                                          "metode_ekstraksi", "baris_mentah", "termasuk_bhp")}
                       | dict(file=f, flags="|".join(r["_flags"]), judul_di_atas=judul.get(r["baris_mentah"], "")))
    return out


def ekstrak():
    K = pd.read_csv(os.path.join(ROOT, "bpk_v3", "klasifikasi.csv"))
    with mp.Pool(4) as pool:
        X = pd.DataFrame([r for o in pool.imap_unordered(_satu, K[K.folder == "buku_tarif/teks"].file, chunksize=2) for r in o])
    os.makedirs(OUT, exist_ok=True)
    X.sort_values(["file", "halaman"], kind="stable").to_csv(os.path.join(OUT, "kandidat.csv.gz"), index=False)


def saring():
    X = pd.read_csv(os.path.join(OUT, "kandidat.csv.gz"), keep_default_na=False)
    T = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "rs_id", "file", "halaman", "baris_mentah", "kategori_std", "harga", "nama_asli"])
    dok = T.drop_duplicates("file").set_index("file")
    X["dokumen_id"], X["rs_id"] = X.file.map(dok.dokumen_id), X.file.map(dok.rs_id)
    n_kandidat = len(X)
    X["k"] = X.nama_asli.str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    X = X[X.k.isin(DAFTAR) & X.dokumen_id.notna()].copy()
    X["nama_baku"], X["tabel"] = X.k.map(lambda k: DAFTAR[k][0]), X.k.map(lambda k: DAFTAR[k][1])
    porsi = {t: T.kategori_std.isin(v).groupby([T.file, T.halaman]).mean() for t, v in KATEGORI.items()}
    ix = pd.MultiIndex.from_frame(X[["file", "halaman"]])
    cocok = pd.Series(X.tabel.eq("").to_numpy(), index=X.index)
    for t, rx in RX_TABEL.items():
        m = X.tabel.eq(t)
        cocok |= m & (X.kategori_asli.str.contains(rx, case=False, regex=True) | (porsi[t].reindex(ix).fillna(0).to_numpy() >= 0.5))
    tolak = X[~cocok]
    X = X[cocok].drop_duplicates(["file", "halaman", "nama_asli", "kelas", "varian", "komponen", "harga", "baris_mentah"]).copy()
    angka = X.baris_mentah.str.replace(r"[^0-9]", "", regex=True)
    ada = [str(h) in a for h, a in zip(X.harga, angka)]
    masalah = X["flags"].map(lambda f: bool(set(f.split("|")) & MASALAH)) | X.kelas.str.contains("kolom|terbaca", case=False) | X.varian.str.contains("kolom|terbaca", case=False)
    # dua harga berbeda tanpa judul kolom: tidak jelas mana yang berlaku
    dua = (X.n_kolom_harga == 2) & X.kelas.eq("Non-kelas") & X.varian.eq("") & X.komponen.eq("total")
    masalah |= dua & pd.Series([len(set(re.findall(r"\d{1,3}(?:[.,]\d{3})+", re.sub(r"[.,]00\b", "", b)))) > 1 for b in X.baris_mentah], index=X.index)
    X["kelompok"] = ["siap_pakai" if a and not b else "perlu_dicek" for a, b in zip(ada, masalah)]
    X["nama_norm"] = X.nama_asli.map(norm_name)
    X["kategori_std"] = [TETAP.get(t) or ("Laboratorium" if DAFTAR[k][0][0] in "TFIC" and k not in ("16PF", "P300") else std_category(j, n))
                         for t, k, j, n in zip(X.tabel, X.k, X.kategori_asli, X.nama_norm)]
    # baris dataset v2 yang berasal dari baris PDF yang sama: namanya diambil parser dari judul di atasnya
    L = T.groupby(["file", "halaman", "baris_mentah", "harga"]).tarif_id.agg("|".join)
    X["menggantikan"] = L.reindex(pd.MultiIndex.from_frame(X[["file", "halaman", "baris_mentah", "harga"]])).fillna("").to_numpy()
    X = X.sort_values(["dokumen_id", "file", "halaman"], kind="stable")
    X["tarif_id"] = X.dokumen_id + "-P" + (X.groupby("dokumen_id").cumcount() + 1).astype(str).str.zfill(4)
    kol = ["tarif_id", "dokumen_id", "rs_id", "file", "halaman", "kategori_asli", "kategori_std", "nama_asli", "nama_norm", "nama_baku", "kelas", "varian", "komponen",
           "harga", "n_kolom_harga", "termasuk_bhp", "baris_mentah", "flags", "kelompok", "menggantikan"]
    X[kol].to_csv(os.path.join(OUT, "tarif_nama_pendek.csv.gz"), index=False)
    S = X[X.kelompok == "siap_pakai"]
    g = S.groupby("nama_baku").agg(RS=("rs_id", "nunique"), dokumen=("dokumen_id", "nunique"), baris=("harga", "size")).sort_values("RS", ascending=False)
    md = f"""# Nama pemeriksaan pendek dari PDF teks

Dibuat `pilot/src/ambil_nama_pendek.py`. Parser beku membuang nama yang hurufnya kurang dari tiga; di sini yang memang nama pemeriksaan
diambil kembali. Dataset v2 tidak diubah.

- Baris bernama < 3 huruf di 514 berkas: {n_kandidat:,}. Cocok dengan daftar putih dan tabelnya: {len(X):,}; ditolak karena tabelnya tidak cocok: {len(tolak):,}.
- Siap pakai (masuk graf): {len(S):,} baris, {S.dokumen_id.nunique()} peraturan, {S.rs_id.nunique()} RS. Perlu dicek (harga atau kolom kelas tidak pasti, tidak masuk graf): {int((X.kelompok != "siap_pakai").sum()):,}.
- {int((S.menggantikan != "").sum()):,} baris siap pakai sudah ada di dataset v2 dengan nama judul di atasnya; di graf diganti nama yang benar.
- Dibuang: kode item, penomoran, label kelas, jenjang pendidikan (S1-S3, D3), satuan, dan singkatan yang artinya tidak pasti.

{g.reset_index().rename(columns=dict(nama_baku="nama")).to_markdown(index=False)}
"""
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    if "--ekstrak" in sys.argv:
        ekstrak()
    saring()
