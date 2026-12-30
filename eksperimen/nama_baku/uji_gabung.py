"""Uji unit aturan penggabungan v1.2 (gabung_ejaan.sama). Pemakaian: python -I eksperimen/nama_baku/uji_gabung.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gabung_ejaan import sama  # noqa: E402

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
    ("tsh lab-46", "tsh"), ("c. crown", "crown"), ("prolaktin 215 000", "prolaktin"), ("8 bno intravenous pyelografi", "bno intravenous pyelografi"),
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
    ("aff hecting 1-5", "aff hecting >15"), ("hematologi rutin", "rutin"), ("hematologi analyzer", "analyzer"),
    ("ct scan 64 slice kepala", "ct scan kepala"), ("vitamin b12", "vitamin"), ("ns1 antigen", "antigen"), ("24 jam observasi", "observasi"), ("askep askeb iii", "askep i askeb i"), ("sinistra iii", "sinistra i iii"), ("operasi sedang ii polipektomi", "operasi sedang iii polipektomi"),
]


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
    print("GAGAL:", gagal)
    sys.exit(1 if gagal else 0)


if __name__ == "__main__":
    main()
