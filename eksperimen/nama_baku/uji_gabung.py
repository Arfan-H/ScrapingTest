"""Uji unit aturan penggabungan v1.2 (gabung_ejaan.sama). Pemakaian: python -I eksperimen/nama_baku/uji_gabung.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gabung_ejaan import hanya_kode, sama  # noqa: E402

HARUS_SAMA = [
    ("sectio caesaria", "sectio caesarea"), ("sectio caesaria", "section caesaria"), ("vena sectio", "vena section"),
    ("seksio sesaria sectio caesaria", "sectio caesaria"), ("operasi sectio caesarea", "sectio caesarea"),
    ("section caesaria dengan penyulit", "sectio caesarea dengan penyulit"),
    ("sgpt alt serum glutamic pyruvic transaminase", "sgpt alt"), ("serum glutamic pyruvic transaminase sgpt alt", "sgpt alt"),
    ("laboratorium sgpt alt", "sgpt alt"), ("pemeriksaan sgpt alt", "sgpt alt"), ("kimia klinik sgpt alt", "sgpt alt"),
    ("kimia darah sgpt alt", "sgpt alt"), ("pelayanan sgpt alt", "sgpt alt"), ("alt sgpt alt", "sgpt alt"),
    ("fungsi hati sgpt alt", "sgpt alt"), ("kolesterol total", "kolestrol total"), ("glukosa puasa", "glukose puasa"),
    ("ct scan kepala", "ctscan kepala"), ("aspiration biopsi", "aspirasi biopsi"),
    ("elektrokardiogram elektrokardiografi", "elektrokardiografi"), ("mammogram", "mamografi"), ("vena sectie", "vena seksi"),
    ("sgpt alt 35 000", "sgpt alt"), ("4- sgpt alt 26-500", "sgpt alt"), ("lb.lak.008 sgpt alt", "sgpt alt"),
    ("1 4 .1 4 2 40 prosedur tonsil adenoid anak", "prosedur tonsil adenoid anak"), ("gm.68 labioplasti unilateral lokal", "labioplasti unilateral lokal"),
    ("notht15 caustik kimia", "caustik kimia"), ("j-4-16-iii simple pneumonia whooping cough", "simple pneumonia whooping cough"),
    ("tsh lab-46", "tsh"), ("c. crown", "crown"), ("prolaktin 215 000", "prolaktin"), ("ppmpk90 kreatinin", "kreatinin"), ("lab 12 g6pd kuantitatif", "g6pd kuantitatif"), ("irm.78 terapi gangguan", "terapi gangguan"),
    ("ro52 kecepatan hantar syaraf", "kecepatan hantar syaraf"), ("ombds01 1. lama operasi", "lama operasi"), ("8 bno intravenous pyelografi", "bno intravenous pyelografi"),
    ("1 2 5 2 4 23 buka tampon telinga 247.00 0 r p", "buka tampon telinga"), ("hematologi analyzer lab-58", "hematologi analizer"),
]
HARUS_BEDA = [
    ("kalium", "kalsium"), ("ilium", "ileum"), ("ureter", "uretra"), ("kreatinin", "kreatin"), ("sgpt alt i", "sgpt alt"),
    ("sectio caesarea dengan penyulit", "sectio caesarea tanpa penyulit"), ("sectio caesarea dengan penyulit", "sectio caesarea"),
    ("sectio caesarea mow", "sectio caesarea"), ("pendamping operasi sectio caesarea", "sectio caesarea"),
    ("fungsi hati sgot ast sgpt alt", "sgpt alt"), ("foto thorax ap", "foto thorax pa"), ("kolesterol hdl", "kolesterol ldl"),
    ("ct scan cervical thoracal", "ct scan"), ("sectio alta", "sectio caesarea"), ("jahit luka 5 cm", "jahit luka 10 cm"),
    ("gula darah puasa", "gula darah sewaktu"), ("elektrolit k", "elektrolit na k cl"),
    ("injeksi keloid", "injeksi koloid"), ("lpb", "l.ppb"), ("2 jam pp gula darah", "gula darah"), ("1 kali pertemuan", "pertemuan"),
    ("aff hecting 1-5", "aff hecting >15"), ("1)1-30 kuisioner", "31-50 kuisioner"), ("1-30 kuisioner", "kuisioner"), ("h. pylori", "pylori"), ("4. h. pylori", "pylori"), ("1 - 2 tahun terakhir", "2 tahun terakhir"), ("hematologi rutin", "rutin"), ("hematologi analyzer", "analyzer"),
    ("ct scan 64 slice kepala", "ct scan kepala"), ("vitamin b12", "vitamin"), ("ns1 antigen", "antigen"), ("24 jam observasi", "observasi"), ("askep askeb iii", "askep i askeb i"), ("sinistra iii", "sinistra i iii"), ("operasi sedang ii polipektomi", "operasi sedang iii polipektomi"),
]


KODE_SAJA = [("NOJW04", True), ("LAB 118", True), ("OKl.08", True), ("OK 176 t", True), ("P-8-07-II", True), ("Im-a-12-1", True), ("LAB.73", True),
             ("G6PD", False), ("CD 4", False), ("HbA1c", False), ("TSH3", False), ("USG 4D", False), ("Paket 1", False), ("CA 15-3", False),
             ("LAB 12 G6PD", False), ("LAB 5 T3", False), ("OK 3 jam", False), ("Hecting 1-5", False), ("S1/D-IV", False), ("SCL-90", False), ("Ca 125", False)]


def main():
    gagal = 0
    for a, b in HARUS_SAMA:
        ok = sama(a, b)
        gagal += not ok
        print(("OK " if ok else "GAGAL") + " sama  ", repr(a), repr(b))
    for a, b in HARUS_BEDA:
        ok = not sama(a, b)
        gagal += not ok
        print(("OK " if ok else "GAGAL") + " beda  ", repr(a), repr(b))
    for a, mau in KODE_SAJA:
        ok = hanya_kode(a) == mau
        gagal += not ok
        print(("OK " if ok else "GAGAL") + " kode  ", repr(a), mau)
    print("GAGAL:", gagal)
    sys.exit(1 if gagal else 0)


if __name__ == "__main__":
    main()
