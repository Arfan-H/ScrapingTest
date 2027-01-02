"""Uji unit penjaga dan aturan lapis varian (eksperimen nama baku). Pemakaian: python -I eksperimen/nama_baku/uji_penjaga.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bangun_nama_baku import generik, lepas_varian, tolak  # noqa: E402
from normalisasi import norm_name_v2  # noqa: E402

HARUS_TOLAK = [("kolesterol hdl", "kolesterol ldl"), ("gtt", "gamma gt"), ("ggt", "gtt"), ("foto genu kanan", "foto genu kiri"),
               ("jahit luka < 5 cm", "jahit luka 5 - 10 cm"), ("operasi sedang", "operasi sederhana"),
               ("aff dower kateter", "pasang dower kateter"), ("aff niv", "niv"), ("ekstraksi forceps", "ekstraksi vakum"),
               ("ct scan kepala dengan kontras", "ct scan kepala tanpa kontras"), ("bilirubin direk", "bilirubin indirek"),
               ("igm anti dengue", "igg anti dengue"), ("dengue ig g", "dengue ig g ig m"), ("ig m dengue", "dengue ig g ig m"),
               ("elektrolit k", "elektrolit na k cl"), ("elektrolit na k cl ca mg", "elektrolit na k cl"),
               ("elektrolit na k cl", "elektrolit na k cl urine"), ("cranium ap lat", "cranium lat"),
               ("thorax ap lat", "thorax pa"), ("lat fisik general", "lat fisik general lateral"),
               ("sectio caesaria mow", "sectio caesaria"), ("sectio caesarea histerektomi", "sectio caesarea"),
               ("angkat jahitan > 10", "angkat jahitan < 10"), ("angkat jahitan kurang dari 5", "angkat jahitan lebih dari 5"),
               ("amputasi jari >1", "amputasi 1 jari"), ("perawatan luka bakar >", "perawatan luka bakar"), ("angkat jahitan > 10 cm", "angkat jahitan > 10 jahitan"),
               ("cantharidin < 5 lesi > 5 lesi", "cantharidin < 5 lesi")]
HARUS_TERIMA = [("cholesterol hdl", "hdl cholesterol"), ("sinuskopi", "sinuscopy"), ("supositoria", "suppositoria"),
                ("aptt masa thromboplastin parsial", "aptt masa tromboplastin parsial"), ("chlorida urine", "chlorida urin"),
                ("elektrolit na k cl", "na k cl elektrolit"), ("elektrolit na k ci", "elektrolit na k cl"),
                ("dengue ig g ig m", "ig m ig g dengue"), ("glukosa toleransi test", "tes toleransi glukosa"),
                ("v.lumbosacral ap lateral", "v.lumbosacral ap lat"), ("vert. cervical ap lat", "vert. cervical ap lateral"),
                ("sternum lat", "sternum lateral"), ("angkat jahitan < 10 jahitan", "angkat jahitan <10"),
                ("jahit luka kurang dari 5", "jahit luka < 5"), ("observasi max 6 jam", "observasi < 6 jam"), ("lat. aktivitas kehidupan sehari hari", "lat aktivitas kehidupan sehari hari")]
VARIAN = [("sectio caesarea cito", ("sectio caesarea", "cito")), ("sectio caesarea elektif", ("sectio caesarea", "elektif")),
          ("konsultasi dokter spesialis luar jam", ("konsultasi dokter spesialis", "luar_jam")),
          ("cito", ("cito", "cito"))]
GENERIK = [("operasi kecil", True), ("visite dokter umum", True), ("tindakan sedang", True), ("appendektomi", False),
           ("ct scan thorax", False)]
NORM = [("Injeksi IM/IV/SC", "injeksi im / iv / subkutan"), ("DC Shock", "dc shock"), ("Pasang DC", "pasang dower kateter"),
        ("SC Cito", "sectio caesarea cito")]

gagal = 0
for a, b in HARUS_TOLAK:
    r = tolak(a, b)
    ok = bool(r)
    gagal += not ok
    print(f"{'OK ' if ok else 'GAGAL'} tolak   {a!r} vs {b!r}: {r or '-'}")
for a, b in HARUS_TERIMA:
    r = tolak(a, b)
    ok = not r
    gagal += not ok
    print(f"{'OK ' if ok else 'GAGAL'} terima  {a!r} vs {b!r}: {r or '-'}")
for n, exp in VARIAN:
    got = lepas_varian(n)
    ok = got == exp
    gagal += not ok
    print(f"{'OK ' if ok else 'GAGAL'} varian  {n!r} -> {got}")
for n, exp in GENERIK:
    ok = generik(n) == exp
    gagal += not ok
    print(f"{'OK ' if ok else 'GAGAL'} generik {n!r} -> {generik(n)}")
for n, exp in NORM:
    got = norm_name_v2(n)[0]
    ok = got == exp
    gagal += not ok
    print(f"{'OK ' if ok else 'GAGAL'} norm    {n!r} -> {got!r}")
print("GAGAL:", gagal)
sys.exit(1 if gagal else 0)
