"""Penerapan lapisan turunan ke tabel baris tarif, sebagai salinan di memori. Berkas dataset tidak diubah.

Dua lapisan:
- label kolom (pilot/out/label_kolom_turunan): "kolom k/n (judul tak terbaca)" diganti kelas/komponen/varian bila judul
  kolomnya terbaca di PDF.
- kelas dari nama (pilot/out/kelas_dari_nama): kelas kamar yang nyasar ke nama layanan dipindah ke kolom kelas. Baris
  yang nama layanannya cocok dengan konsep lain dipindah ke konsep itu, misalnya "Odontectomy Kelas 1" ke Odontectomy
  kelas I, atau "Kamar VIP" ke Akomodasi kelas VIP.

Dipakai bangun_graf_v3.py (penggabungan konsep di tingkat graf) dan buat_data_penjelajah.py.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
TANDA_KUNCI = " | kelas dari nama"


def terapkan(V, konsep=True):
    """V: DataFrame dengan tarif_id, kelas, dan bila ada komponen, varian, konsep_id_v2, kunci.
    -> salinan V dengan kolom yang disesuaikan, ditambah catatan_turunan (teks asal perubahan) dan pindah_konsep."""
    V = V.copy().reset_index(drop=True)
    catatan = np.full(len(V), None, dtype=object)

    # 1. label kolom
    LK = pd.read_csv(os.path.join(ROOT, "pilot", "out", "label_kolom_turunan", "label_kolom.csv.gz"))
    lk = V[["tarif_id"]].merge(LK[["tarif_id", "jenis", "label", "sumber", "label_asli", "catatan"]], on="tarif_id", how="left")
    jen, lab = lk.jenis.to_numpy(object), lk.label.to_numpy(object)
    ada = lk.jenis.notna().to_numpy()
    V.loc[ada, "kelas"] = np.where(jen[ada] == "kelas", lab[ada], "Non-kelas")
    for j, kol, nilai in (("komponen", "komponen", None), ("total", "komponen", "total"), ("varian", "varian", None)):
        m = ada & (jen == j)
        if kol in V and m.any():
            V.loc[m, kol] = lab[m] if nilai is None else nilai
    for i in np.flatnonzero(ada):
        catatan[i] = (f"Kelas/kolom dibaca dari {lk.sumber.iat[i]} (label parser: {lk.label_asli.iat[i]})"
                      + (f"; {lk.catatan.iat[i]}" if isinstance(lk.catatan.iat[i], str) else ""))
    for i in np.flatnonzero(~ada & lk.catatan.notna().to_numpy()):
        catatan[i] = "Judul kolom tak terbaca; " + lk.catatan.iat[i]

    # 2. kelas dari nama
    KD = pd.read_csv(os.path.join(ROOT, "pilot", "out", "kelas_dari_nama", "kelas_dari_nama.csv.gz"))
    kd = V[["tarif_id"]].merge(KD[["tarif_id", "nama_asli", "kelas_turunan", "nama_layanan_turunan", "sumber_nama", "konsep_turunan"]],
                               on="tarif_id", how="left")
    ada2 = kd.kelas_turunan.notna().to_numpy() & (V.kelas.to_numpy(object) == "Non-kelas")
    V.loc[ada2, "kelas"] = kd.kelas_turunan.to_numpy(object)[ada2]
    pindah = ada2 & kd.konsep_turunan.notna().to_numpy()
    if konsep and "konsep_id_v2" in V and pindah.any():
        V.loc[pindah, "konsep_id_v2"] = kd.konsep_turunan.to_numpy(object)[pindah]
        if "kunci" in V:
            sys.path.insert(0, os.path.join(ROOT, "eksperimen", "nama_baku"))
            from batas_ukuran import tanda_baku
            from normalisasi import norm_name_v2
            V.loc[pindah, "kunci"] = [norm_name_v2(tanda_baku(n))[0] + TANDA_KUNCI for n in kd.nama_layanan_turunan.to_numpy(object)[pindah]]
    for i in np.flatnonzero(ada2):
        nm = kd.nama_layanan_turunan.iat[i]
        t = (f'Kelas {kd.kelas_turunan.iat[i]} diambil dari nama layanan "{kd.nama_asli.iat[i]}"; nama layanan: '
             + (f"{nm} ({kd.sumber_nama.iat[i]})" if isinstance(nm, str) else "tidak tercatat")
             + ("; dipindah ke konsep layanan ini" if pindah[i] and konsep else ""))
        catatan[i] = t if catatan[i] is None else catatan[i] + " · " + t
    V["catatan_turunan"] = catatan
    V["pindah_konsep"] = pindah if konsep else False
    return V
