"""EKSPERIMEN: salinan lembar validasi PMIK (300 ICD-9-CM + 300 LOINC, metode v1) + usulan v2 + kolom jenis relasi.

Sumber (hanya dibaca): pilot/out/pemetaan/baseline_v1/sampel_validasi_pmik_v1_cd71555.xlsx,
                       pilot/out/pemetaan/v2/pemetaan_kode_v2.csv.gz
Keluaran: eksperimen/acuan_normalisasi/out/lembar_validasi_kode_eksperimen.xlsx
Ini titik awal gold set kode, bukan gold set final: desain gold set (held-out, pra-registrasi, penilai buta) belum
diterapkan, dan nama-nama yang dipakai menyusun kamus v3 belum dipisahkan.
"""
import os

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
SRC = os.path.join(ROOT, "pilot", "out", "pemetaan", "baseline_v1", "sampel_validasi_pmik_v1_cd71555.xlsx")
V2 = os.path.join(ROOT, "pilot", "out", "pemetaan", "v2", "pemetaan_kode_v2.csv.gz")
OUT = os.path.join(HERE, "out", "lembar_validasi_kode_eksperimen.xlsx")
RELASI = '"exactMatch,broadMatch,narrowMatch,relatedMatch,noMatch,tidak bisa dinilai"'


def main():
    M = pd.read_csv(V2, low_memory=False, usecols=["layanan_kunci", "nama_norm", "usulan_top1", "skor_akhir", "keputusan", "n_baris"])
    M = M.sort_values("n_baris", ascending=False).drop_duplicates("nama_norm").set_index("nama_norm")
    sheets = pd.read_excel(SRC, sheet_name=None)
    with pd.ExcelWriter(OUT) as xw:
        pd.DataFrame({"petunjuk": [
            "SALINAN EKSPERIMEN dari lembar validasi PMIK (metode v1) + usulan v2. Bukan gold set final.",
            "Untuk tiap nama: pilih kode yang benar (kandidat 1-5, usulan v2, kode lain, atau 'tidak_ada'),",
            "lalu pilih JENIS RELASI antara item tarif dan kode:",
            "  exactMatch  : kode dan item tarif sama persis",
            "  broadMatch  : kode lebih umum dari item (mis. item 'SC cito', kode seksio sesarea tak dirinci)",
            "  narrowMatch : kode lebih rinci dari item (mis. item 'SC', kode 74.1 low cervical)",
            "  relatedMatch: hanya berkaitan (mis. paket/golongan yang mencakup beberapa tindakan)",
            "  noMatch     : tidak ada padanan di sistem kode ini",
            "Kolom 'usulan_v2' = hasil pipeline v2 (kamus v3 + re-ranking); 'kandidat_1..5' = hasil v1.",
        ]}).to_excel(xw, sheet_name="petunjuk", index=False)
        for name in ["ICD-9-CM", "LOINC"]:
            S = sheets[name].copy()
            S["usulan_v2"] = S.nama_norm.map(M.usulan_top1).fillna("")
            S["keputusan_v2"] = S.nama_norm.map(M.keputusan).fillna("")
            S["kode_pilihan"] = ""
            S["jenis_relasi"] = ""
            S = S.rename(columns={"pilihan (1-5 / kode lain / tidak_ada)": "pilihan_v1 (1-5 / kode lain / tidak_ada)"})
            S.to_excel(xw, sheet_name=name, index=False)
    wb = load_workbook(OUT)
    fill = PatternFill("solid", fgColor="FFF2CC")
    for name in ["ICD-9-CM", "LOINC"]:
        ws = wb[name]
        head = [c.value for c in ws[1]]
        ci = head.index("jenis_relasi") + 1
        dv = DataValidation(type="list", formula1=RELASI, allow_blank=True)
        ws.add_data_validation(dv)
        for col in [head.index("kode_pilihan") + 1, ci, head.index("catatan_pmik") + 1]:
            for r in range(2, ws.max_row + 1):
                ws.cell(r, col).fill = fill
        letter = ws.cell(1, ci).column_letter
        dv.add(f"{letter}2:{letter}{ws.max_row}")
        ws.freeze_panes = "D2"
    wb.save(OUT)
    print("->", OUT, {k: len(v) for k, v in sheets.items()})


if __name__ == "__main__":
    main()
