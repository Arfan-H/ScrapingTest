"""Variasi tarif antar-RSUD (RQ3) per KONSEP nama baku -- hasil AWAL.

Membandingkan tiga cara mengelompokkan layanan, dengan penyaring yang sama dengan baseline
(pilot/src/analisis_variasi.py, LAPORAN_variasi_awal.md):
  nama_persis   : nama_norm (baseline)
  layanan_kunci : nama pendek + bagian (dataset v2)
  konsep        : konsep model bintang (eksperimen/nama_baku; ketepatan BELUM diukur -> label "awal")
Grup = id x kelas, dengan >= MIN_RS rumah sakit; satu harga per RS (median bila ganda).

Penyesuaian harga ke IHK kesehatan BPS: dipakai HANYA bila file pilot/ref/ihk/ihk_kesehatan_tahunan.csv ada (kolom
tahun, indeks; satu basis yang sudah disambung). Bila tidak ada, harga nominal; sebagai pengganti sementara,
sensitivitas membatasi tahun dokumen (>= 2018, >= 2021) agar beda waktu mengecil.

Hanya membaca: pilot/out/dataset_v2/tarif_v2.csv.gz, eksperimen/nama_baku/out/{varian,konsep}.csv.gz.
Menulis ke eksperimen/variasi_konsep/out/. Pemakaian: python -I eksperimen/variasi_konsep/hitung_variasi.py
"""
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
VERSI = "v1.1" if "v1.1" in sys.argv[1:] else "v1"      # pakai: python -I hitung_variasi.py [v1.1]
OUT = os.path.join(HERE, "out" if VERSI == "v1" else "out_v11")
IHK = os.path.join(ROOT, "pilot", "ref", "ihk", "ihk_kesehatan_tahunan.csv")
KELAS_STD = ["III", "II", "I", "VIP", "VVIP", "Utama", "Non-kelas"]
GENERIK = re.compile(r"^(?:(?:tindakan|operasi|pemeriksaan|tarif|paket|kategori|golongan|tingkat)\s+)?"
                     r"(sederhana|kecil|sedang|besar|khusus|canggih|ringan|berat|kompleks|biasa|i{1,3}|iv|v|"
                     r"[a-e]|kelas \w+|lain lain|lainnya|dll|-+|\d+)$")


def muat():
    T = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "peraturan_jenis", "urutan_versi_rs", "tahun", "provinsi", "qc_masalah",
                             "verifikasi_harga", "nama_norm", "layanan_kunci", "kategori_std"])
    kol = ["tarif_id", "rs_id", "dokumen_id", "konsep_id", "kelas", "komponen", "varian", "penanda_varian", "harga"]
    C = pd.read_csv(os.path.join(ROOT, "eksperimen", "nama_baku", "out", "konsep.csv.gz"),
                    usecols=["konsep_id", "nama_baku", "nama_tampil", "generik", "n_kunci"])
    if VERSI == "v1.1":   # konsep hasil gabung varian ejaan (eksperimen/nama_baku/out_v2); id akar = id konsep v1
        V = pd.read_csv(os.path.join(ROOT, "eksperimen", "nama_baku", "out_v2", "varian_v2.csv.gz"), low_memory=False,
                        usecols=kol + ["konsep_id_v2"]).drop(columns="konsep_id").rename(columns={"konsep_id_v2": "konsep_id"})
        C2 = pd.read_csv(os.path.join(ROOT, "eksperimen", "nama_baku", "out_v2", "konsep_v2.csv.gz"),
                         usecols=["konsep_id_v2", "nama_baku", "nama_tampil", "n_kunci"]).rename(columns={"konsep_id_v2": "konsep_id"})
        C = C2.merge(C[["konsep_id", "generik"]], on="konsep_id", how="left")
    else:
        V = pd.read_csv(os.path.join(ROOT, "eksperimen", "nama_baku", "out", "varian.csv.gz"), low_memory=False, usecols=kol)
    X = V.merge(T, on="tarif_id", how="inner").merge(C, on="konsep_id", how="left")
    return X


def saring(X, tahun_min=None):
    langkah = [("semua baris", len(X))]
    X = X[X.peraturan_jenis != "PMK"]; langkah.append(("tanpa PMK", len(X)))
    X = X[X.urutan_versi_rs == 1]; langkah.append(("dokumen versi terbaru per RS", len(X)))
    X = X[~X.qc_masalah.astype(bool) & (X.verifikasi_harga != "tidak_cocok")]; langkah.append(("tanpa tanda masalah", len(X)))
    X = X[(X.komponen == "total") & X.varian.isna() & X.kelas.isin(KELAS_STD)]; langkah.append(("total, tanpa varian, kelas standar", len(X)))
    X = X[X.penanda_varian.isna() | (X.penanda_varian == "")]; langkah.append(("tanpa penanda cito/elektif/luar jam/WNA", len(X)))
    X = X[~X.nama_norm.fillna("").str.strip().str.match(GENERIK) & (X.generik != True) & (X.harga > 0)]  # noqa: E712
    langkah.append(("tanpa nama generik", len(X)))
    if tahun_min:
        X = X[X.tahun >= tahun_min]; langkah.append((f"tahun dokumen >= {tahun_min}", len(X)))
    return X, langkah


def stat(X, idcol, min_rs, harga="harga_pakai"):
    R = X.groupby([idcol, "kelas", "rs_id"])[harga].median().reset_index()
    g = R.groupby([idcol, "kelas"])[harga]
    S = pd.DataFrame({"n_rs": g.size(), "p10": g.quantile(.1), "median": g.median(), "p90": g.quantile(.9),
                      "cv": g.std() / g.mean()}).reset_index()
    S = S[S.n_rs >= min_rs]
    S["rasio_p90_p10"] = S.p90 / S.p10
    return S


def ringkas(S, X, idcol, nama):
    ids = set(map(tuple, S[[idcol, "kelas"]].to_numpy()))
    cov = X[[idcol, "kelas"]].apply(tuple, axis=1).isin(ids).mean() if len(X) else np.nan
    return dict(pengelompokan=nama, grup=len(S), median_rs_per_grup=S.n_rs.median(),
                median_p90_p10=round(S.rasio_p90_p10.median(), 2),
                kuartil=f"{S.rasio_p90_p10.quantile(.25):.2f}-{S.rasio_p90_p10.quantile(.75):.2f}",
                pct_grup_ge3=round(100 * (S.rasio_p90_p10 >= 3).mean(), 1), median_cv=round(S.cv.median(), 2),
                pct_baris_dalam_grup=round(100 * cov, 1))


def main(min_rs=10):
    os.makedirs(OUT, exist_ok=True)
    X0 = muat()
    ihk_note = "TIDAK dipakai: file seri IHK kesehatan belum ada (bps.go.id diblokir jaringan sesi ini); harga nominal."
    X0["harga_pakai"] = X0.harga.astype(float)
    if os.path.exists(IHK):
        I = pd.read_csv(IHK).set_index("tahun").indeks
        dasar = int(I.index.max())
        kosong = sorted(set(X0.tahun.dropna().astype(int)) - set(I.index))
        X0["harga_pakai"] = X0.harga * I[dasar] / X0.tahun.map(I)
        ihk_note = f"dipakai: harga riil tahun dasar {dasar}; tahun tanpa indeks (baris dibuang): {kosong or 'tidak ada'}"
        X0 = X0[X0.harga_pakai.notna()]
    X, langkah = saring(X0)

    rows = []
    hasil = {}
    for idcol, nama in [("nama_norm", "nama persis (baseline)"), ("layanan_kunci", "layanan_kunci"), ("konsep_id", "konsep nama baku (awal)")]:
        S = stat(X, idcol, min_rs)
        hasil[idcol] = S
        rows.append(ringkas(S, X, idcol, nama))
    U = pd.DataFrame(rows)

    # grup konsep: tambah nama & ukuran
    K = hasil["konsep_id"].merge(X[["konsep_id", "nama_baku", "nama_tampil", "n_kunci"]].drop_duplicates("konsep_id"), on="konsep_id")
    K.sort_values("n_rs", ascending=False).to_csv(os.path.join(OUT, "variasi_konsep.csv"), index=False)

    # sensitivitas
    sens = []
    for lab, kw, mr in [("MIN_RS = 5", {}, 5), ("MIN_RS = 20", {}, 20), ("tahun dokumen >= 2018", {"tahun_min": 2018}, min_rs),
                        ("tahun dokumen >= 2021", {"tahun_min": 2021}, min_rs)]:
        Xs, _ = saring(X0, **kw)
        for idcol, nama in [("nama_norm", "nama persis"), ("konsep_id", "konsep")]:
            r = ringkas(stat(Xs, idcol, mr), Xs, idcol, nama)
            sens.append(dict(skenario=lab, **r))
    # konsep hasil penggabungan (>= 2 kunci) vs konsep tunggal
    for lab, m in [("konsep >= 2 kunci (hasil gabungan)", K.n_kunci >= 2), ("konsep 1 kunci", K.n_kunci == 1)]:
        Sk = K[m]
        sens.append(dict(skenario=lab, pengelompokan="konsep", grup=len(Sk), median_rs_per_grup=Sk.n_rs.median(),
                         median_p90_p10=round(Sk.rasio_p90_p10.median(), 2),
                         kuartil=f"{Sk.rasio_p90_p10.quantile(.25):.2f}-{Sk.rasio_p90_p10.quantile(.75):.2f}",
                         pct_grup_ge3=round(100 * (Sk.rasio_p90_p10 >= 3).mean(), 1), median_cv=round(Sk.cv.median(), 2),
                         pct_baris_dalam_grup=np.nan))
    Ssens = pd.DataFrame(sens)

    # konsep gabungan vs anggota nama terbesarnya: apakah menggabungkan menaikkan variasi?
    G = K[K.n_kunci >= 2][["konsep_id", "kelas", "rasio_p90_p10", "n_rs"]]
    top = (X[X.konsep_id.isin(G.konsep_id)].groupby(["konsep_id", "nama_norm"]).rs_id.nunique().reset_index()
           .sort_values("rs_id", ascending=False).drop_duplicates("konsep_id"))
    Sn = hasil["nama_norm"].rename(columns={"rasio_p90_p10": "rasio_nama_terbesar", "n_rs": "n_rs_nama"})
    Gc = G.merge(top[["konsep_id", "nama_norm"]], on="konsep_id").merge(Sn[["nama_norm", "kelas", "rasio_nama_terbesar", "n_rs_nama"]],
                                                                         on=["nama_norm", "kelas"])
    banding = dict(n=len(Gc), median_konsep=round(Gc.rasio_p90_p10.median(), 2), median_nama=round(Gc.rasio_nama_terbesar.median(), 2),
                   pct_konsep_lebih_lebar=round(100 * (Gc.rasio_p90_p10 > Gc.rasio_nama_terbesar * 1.1).mean(), 1),
                   tambah_rs=round((Gc.n_rs - Gc.n_rs_nama).median(), 1))

    U.to_csv(os.path.join(OUT, "ringkasan_pengelompokan.csv"), index=False)
    Ssens.to_csv(os.path.join(OUT, "sensitivitas.csv"), index=False)
    top20 = K.sort_values("n_rs", ascending=False).head(20)[["nama_tampil", "kelas", "n_rs", "n_kunci", "p10", "median", "p90", "rasio_p90_p10"]]
    md = f"""# Variasi tarif antar-RSUD per konsep nama baku {VERSI} (HASIL AWAL)

**Label: AWAL.** Konsep nama baku (eksperimen/nama_baku) belum diukur ketepatannya dengan gold set pasangan; harga
{'riil (IHK)' if os.path.exists(IHK) else 'NOMINAL'}. Jangan dikutip sebagai temuan akhir.

- Penyesuaian IHK kesehatan BPS: {ihk_note}
- Grup = id x kelas dengan >= {min_rs} RS; satu harga per RS (median bila ganda). Penyaring sama dengan baseline
  `pilot/out/analisis/LAPORAN_variasi_awal.md`, ditambah: tanpa penanda cito/elektif/luar jam/WNA, tanpa konsep generik.

## Penyaringan
{pd.DataFrame(langkah, columns=['langkah', 'baris']).to_markdown(index=False)}

## Perbandingan pengelompokan
{U.to_markdown(index=False)}

Kolom: `pct_baris_dalam_grup` = porsi baris tersaring yang masuk grup ber->= {min_rs} RS.

## Apakah penggabungan menaikkan variasi?
Untuk {banding['n']} grup konsep hasil gabungan (>= 2 nama), dibandingkan dengan nama anggota yang paling banyak RS-nya
(kelas sama): median p90/p10 konsep {banding['median_konsep']} vs nama {banding['median_nama']}; konsep lebih lebar > 10% pada
{banding['pct_konsep_lebih_lebar']}% grup; median tambahan RS per grup {banding['tambah_rs']}.

## Sensitivitas
{Ssens.to_markdown(index=False)}

## 20 konsep dengan RS terbanyak
{top20.to_markdown(index=False, floatfmt=',.2f')}

## Batasan
- Harga nominal sampai seri IHK kesehatan BPS tersedia (lihat bagian penyesuaian IHK); beda tahun dokumen 2002-2026
  ikut terhitung sebagai variasi. Sensitivitas tahun >= 2018 / >= 2021 memperkecil efek ini.
- Konsep bisa menggabungkan nama yang sebenarnya berbeda (atau gagal menggabungkan sinonim); ketepatan menunggu
  `eksperimen/nama_baku/out/gold_pasangan_v1.xlsx`.
- Belum ada kovariat RS (kelas RS, BLUD, kepemilikan) dan belum ada model campuran.
"""
    open(os.path.join(OUT, "LAPORAN_variasi_konsep_awal.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
