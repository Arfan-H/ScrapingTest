"""ICD-9-CM edisi 2010 (CMS v27, berlaku 1 Okt 2009 - 30 Sep 2010) vs v32 (FY2015, yang dipakai pemetaan selama ini).

Keluaran (folder ini):
  tabel_icd9cm_2010_prosedur.csv : kode prosedur v27 (dengan titik), deskripsi pendek v27, deskripsi panjang v32 bila kode sama
  perbandingan_v27_v32.csv       : kode yang hanya di v27, hanya di v32, atau deskripsi pendeknya berubah
  LAPORAN.md                     : ringkasan + dampak ke tautan kode (pemetaan v2 dan eksperimen nama baku)
Hanya membaca keluaran pipeline; tidak mengubah apa pun di luar folder ini.
Pemakaian: python -I pilot/ref/icd9cm_2010/bandingkan_v27_v32.py
"""
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..")
V32 = os.path.join(ROOT, "pilot", "ref", "icd9cm")


def baca(path):
    rows = []
    for line in open(path, encoding="latin-1"):
        line = line.rstrip("\r\n")
        if not line.strip():
            continue
        code, desc = line.split(" ", 1)
        rows.append((code[:2] + "." + code[2:] if len(code) > 2 else code, desc.strip()))
    return pd.DataFrame(rows, columns=["kode", "deskripsi"]).drop_duplicates("kode")


def main():
    s27 = baca(os.path.join(HERE, "CMS27_DESC_SHORT_SG.txt"))
    s32 = baca(os.path.join(V32, "CMS32_DESC_SHORT_SG.txt"))
    l32 = baca(os.path.join(V32, "CMS32_DESC_LONG_SG.txt"))
    T = s27.rename(columns={"deskripsi": "deskripsi_pendek_v27"})
    T["deskripsi_panjang_v32"] = T.kode.map(l32.set_index("kode").deskripsi).fillna("")
    T["ada_di_v32"] = T.kode.isin(s32.kode)
    T.to_csv(os.path.join(HERE, "tabel_icd9cm_2010_prosedur.csv"), index=False)

    a, b = set(s27.kode), set(s32.kode)
    m = s27.merge(s32, on="kode", suffixes=("_v27", "_v32"))
    ubah = m[m.deskripsi_v27 != m.deskripsi_v32]
    P = pd.concat([
        s27[s27.kode.isin(a - b)].assign(status="hanya v27 (dihapus/diganti setelah 2010)").rename(columns={"deskripsi": "deskripsi_v27"}),
        s32[s32.kode.isin(b - a)].assign(status="hanya v32 (kode baru FY2011-FY2015)").rename(columns={"deskripsi": "deskripsi_v32"}),
        ubah.assign(status="deskripsi pendek berubah"),
    ], ignore_index=True)[["kode", "status", "deskripsi_v27", "deskripsi_v32"]].sort_values("kode")
    P.to_csv(os.path.join(HERE, "perbandingan_v27_v32.csv"), index=False)

    # dampak ke tautan kode yang ada
    baru = b - a
    dampak = []
    pm = os.path.join(ROOT, "pilot", "out", "pemetaan", "v2", "pemetaan_kode_v2.csv.gz")
    if os.path.exists(pm):
        M = pd.read_csv(pm, low_memory=False, usecols=["kode_sistem", "usulan_top1", "keputusan", "n_baris"])
        M = M[(M.kode_sistem == "ICD-9-CM") & M.keputusan.isin(["usulan_kuat", "usulan_lemah"])].copy()
        M["kode"] = M.usulan_top1.str.split(" | ", regex=False).str[0]
        x = M[M.kode.isin(baru)]
        dampak.append(("pemetaan v2 (usulan ICD-9-CM kuat+lemah)", len(M), len(x), int(M.n_baris.sum()), int(x.n_baris.sum()),
                       ", ".join(f"{k} ({v})" for k, v in x.kode.value_counts().head(8).items())))
    tk = os.path.join(ROOT, "eksperimen", "nama_baku", "out", "tautan_kode.csv.gz")
    if os.path.exists(tk):
        Z = pd.read_csv(tk)
        Z = Z[Z.kode_sistem == "ICD-9-CM"]
        x = Z[Z.kode.astype(str).isin(baru)]
        dampak.append(("eksperimen nama baku (tautan konsep -> ICD-9-CM)", len(Z), len(x), None, None,
                       ", ".join(f"{k} ({v})" for k, v in x.kode.astype(str).value_counts().head(8).items())))

    bab = lambda s: pd.Series(sorted(s)).str[:2].value_counts().head(8).to_dict()  # noqa: E731
    md = f"""# ICD-9-CM edisi 2010 (CMS v27) vs v32

Sumber: CMS, `v27_icd9.zip` (https://www.cms.gov/Medicare/Coding/ICD9ProviderDiagnosticCodes/Downloads/v27_icd9.zip),
diunduh 2026-12-24. v27 berlaku 1 Oktober 2009 - 30 September 2010 (FY2010), yaitu edisi yang berlaku sepanjang 2010.
SATUSEHAT menyebut memakai "ICD-9 CM versi 2010". Arsip v27 hanya memuat **deskripsi pendek** (prosedur dan diagnosis);
deskripsi panjang di tabel diambil dari v32 untuk kode yang sama.

| | v27 (2010) | v32 (FY2015) |
|---|---|---|
| kode prosedur | {len(a):,} | {len(b):,} |

- Hanya di v32 (kode baru FY2011-FY2015): **{len(baru):,}** kode; per 2 digit pertama: {bab(baru)}.
- Hanya di v27 (dihapus/diganti setelah 2010): **{len(a - b):,}** kode; per 2 digit pertama: {bab(a - b)}.
- Kode sama dengan deskripsi pendek berubah: {len(ubah):,}.

## Dampak ke tautan kode yang sudah ada
Tautan yang menunjuk kode yang **tidak ada di edisi 2010** perlu diganti kode induk/pengganti bila mengikuti edisi Indonesia.

| keluaran | tautan ICD-9-CM | menunjuk kode baru (bukan edisi 2010) | baris tarif total | baris terdampak | kode terdampak terbanyak |
|---|---|---|---|---|---|
""" + "\n".join(f"| {n} | {t:,} | {x:,} ({x / t:.1%}) | {'' if bt is None else f'{bt:,}'} | {'' if bx is None else f'{bx:,}'} | {k} |"
                for n, t, x, bt, bx, k in dampak) + """

Catatan: semua tautan masih usulan (belum divalidasi PMIK). Daftar lengkap ada di `perbandingan_v27_v32.csv`.
"""
    open(os.path.join(HERE, "LAPORAN.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
