"""Lembar gold set pasangan v1 (RQ4, kalibrasi ambang) untuk eksperimen nama baku. Terpisah dari gold set ekstraksi v3.

Sampel 200 pasangan nama (kunci) bertingkat, buta bagi penilai (tanpa skor/strata; ID dan urutan acak):
  A  ditempel ke pusat (diterima model bintang), 3 pita skor: [0,90-0,93), [0,93-0,96), [>=0,96]   3 x 40
  B  ditolak penjaga padahal skor >= ambang (angka/kontras/satu sisi/dokumen bersama)              40
  C  lolos penjaga tetapi skor di bawah ambang [0,85-0,90)                                          40
Hanya pasangan yang kedua namanya muncul di DOKUMEN PENGEMBANGAN (pilot/eval/gold/dokumen_dikecualikan.csv), agar
pool cadangan dan sampel gold v3 tidak terbuka. Karena itu set ini berfungsi sebagai set DEV/kalibrasi; set uji
yang benar-benar terpisah perlu sumber dokumen lain (diputuskan Arfan).

Keluaran: out/gold_pasangan_v1.xlsx (untuk penilai) dan out/gold_pasangan_v1_manifest.csv (JANGAN dibuka penilai).
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
OUT = os.path.join(HERE, "out")
SEED = 20261216


def main():
    rng = np.random.default_rng(SEED)
    A = pd.read_csv(os.path.join(OUT, "anggota.csv.gz"))
    B = pd.read_csv(os.path.join(OUT, "ditolak_penjaga.csv.gz"))
    Cb = pd.read_csv(os.path.join(OUT, "di_bawah_ambang.csv.gz"))
    V = pd.read_csv(os.path.join(OUT, "varian.csv.gz"), usecols=["dokumen_id", "kunci", "nama_asli", "kategori_std_v2"])
    dev = set(pd.read_csv(os.path.join(ROOT, "pilot", "eval", "gold", "dokumen_dikecualikan.csv")).dokumen_id)
    Vd = V[V.dokumen_id.isin(dev) & V.kunci.notna()]
    boleh = set(Vd.kunci)
    contoh = Vd.groupby("kunci").agg(nama=("nama_asli", lambda s: s.mode().iat[0]), kat=("kategori_std_v2", lambda s: s.mode().iat[0]))

    pus = A[A.skor_tempel.isna()].set_index("konsep_id").kunci   # kunci pusat per konsep (pusat tidak punya skor_tempel)
    A = A[A.skor_tempel.notna()].copy()
    A["pusat"] = A.konsep_id.map(pus)
    strata = []
    for lo, hi, lab in [(0.90, 0.93, "A1 diterima 0,90-0,93"), (0.93, 0.96, "A2 diterima 0,93-0,96"), (0.96, 9, "A3 diterima >=0,96")]:
        x = A[(A.skor_tempel >= lo) & (A.skor_tempel < hi)][["kunci", "pusat", "skor_tempel"]].rename(columns={"skor_tempel": "skor"})
        strata.append((x.assign(strata=lab, alasan=""), 40))
    b = B[B.skor >= 0.90].drop_duplicates(["kunci", "pusat"])
    strata.append((b.assign(strata="B ditolak penjaga"), 40))
    c = Cb[(Cb.skor >= 0.85) & (Cb.skor < 0.90)].drop_duplicates(["kunci", "pusat"])
    strata.append((c.assign(strata="C di bawah ambang", alasan=""), 40))
    rows = []
    for df, n in strata:
        df = df[df.kunci.isin(boleh) & df.pusat.isin(boleh)]
        take = df.iloc[rng.permutation(len(df))[:n]]
        rows.append(take)
        print(f"{df.strata.iat[0] if len(df) else '?'}: tersedia {len(df):,}, diambil {len(take)}")
    M = pd.concat(rows, ignore_index=True)
    M = M.iloc[rng.permutation(len(M))].reset_index(drop=True)
    ids = rng.choice(np.arange(1000, 10000), len(M), replace=False)
    M.insert(0, "id", [f"P{i}" for i in ids])
    M.insert(0, "no", range(1, len(M) + 1))
    M["nama_a"], M["kategori_a"] = M.kunci.map(contoh.nama), M.kunci.map(contoh.kat)
    M["nama_b"], M["kategori_b"] = M.pusat.map(contoh.nama), M.pusat.map(contoh.kat)
    M.to_csv(os.path.join(OUT, "gold_pasangan_v1_manifest.csv"), index=False)

    S = M[["no", "id", "nama_a", "kategori_a", "nama_b", "kategori_b"]].copy()
    S["SAMA layanan? (Ya/Tidak/Tidak yakin)"] = ""
    S["bila Tidak: hubungan (berbeda / A bagian dari B / B bagian dari A)"] = ""
    S["catatan"] = ""
    with pd.ExcelWriter(os.path.join(OUT, "gold_pasangan_v1.xlsx")) as xw:
        pd.DataFrame({"petunjuk": [
            "Untuk tiap baris, nilai apakah nama A dan nama B menunjuk LAYANAN YANG SAMA (boleh beda ejaan, singkatan,",
            "urutan kata, atau bahasa), sehingga harganya layak dibandingkan antar-RS pada kelas dan komponen yang sama.",
            "Ya          : layanan sama.",
            "Tidak       : layanan berbeda (beda tindakan, ukuran, sisi, dengan/tanpa kontras, lepas vs pasang, dsb.).",
            "Tidak yakin : nama terlalu umum/terpotong untuk dinilai.",
            "Bila Tidak, isi hubungannya: berbeda, A bagian dari B (B paket yang memuat A), atau B bagian dari A.",
            "Penanda seperti cito/elektif/luar jam sudah dilepas dari nama (disimpan sebagai varian), jadi abaikan.",
            "Urutan dan ID diacak. Jangan membuka file manifest sebelum selesai.",
        ]}).to_excel(xw, sheet_name="petunjuk", index=False)
        S.to_excel(xw, sheet_name="nilai_pasangan", index=False)
    print("->", os.path.join(OUT, "gold_pasangan_v1.xlsx"), len(S), "pasangan")


if __name__ == "__main__":
    main()
