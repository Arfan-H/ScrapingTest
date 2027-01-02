"""Uji unit batas ukuran (batas_ukuran.py). Pemakaian: python -I eksperimen/nama_baku/uji_batas.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from batas_ukuran import batas, tanda_baku  # noqa: E402

BATAS = [
    ("Angkat jahitan > 10 jahitan", (("10", ">"),)), ("Angkat Jahitan<5", (("5", "<"),)), ("Operasi ≤ 3 cm", (("3", "<"),)),
    ("AFF HECTING ≥ 5", (("5", ">"),)), ("AFF HECTING ˂ 5", (("5", "<"),)), ("Tindakan Hecting <=5 OK", (("5", "<"),)),
    ("keratosis seboroika >= 10cm", (("10", ">"),)), ("Jahit luka kurang dari 5", (("5", "<"),)),
    ("Operasi lebih dari 4 jam", (("4", ">"),)), ("Operasi Kranioplasti Kurang 4 jam", (("4", "<"),)),
    ("LUKA BAKAR LEBIH 30%", (("30", ">"),)), ("lebih besar dari 5 cm", (("5", ">"),)), ("lebih kecil dari 5 cm", (("5", "<"),)),
    ("Luka bakar dibawah 10 % tanpa komplikasi", (("10", "<"),)), ("LINEN DIATAS 5 KG", (("5", ">"),)),
    ("Observasi (Max 6 jam)", (("6", "<"),)), ("Psikoterapi (min 60 menit)", (("60", ">"),)), ("maksimal 2 bulan", (("2", "<"),)),
    ("Lama Operasi s.d. 4 jam", (("4", "<"),)), ("Sampai dengan 24 jam", (("24", "<"),)), ("Jahitan s/d 5 Jahitan", (("5", "<"),)), ("jahitan s d 5 jahitan", (("5", "<"),)),
    ("sId 12 minggu", (("12", "<"),)), ("per bulan/OrangMinimal1 kamar", (("1", ">"),)), ("s/d 20 orang) < 2 jam", (("2", "<"), ("20", "<"))),
    ("Sitologi Cairan, 3 botol/lebih", (("3", ">"),)), ("Gabungan 2 Atau Lebih Operasi", (("2", ">"),)),
    ("Dari 3 Saluran Akar Lebih", (("3", ">"),)), ("PSIKOTERAPI 60 MENIT KEATAS", (("60", ">"),)),
    ("Menyambung tendon lebih dari satu", (("1", ">"),)), ("Odontotectomy lebih dua elemen", (("2", ">"),)),
    ("Cantharidin < 5 lesi / > 5 lesi", (("5", "<>"),)), ("combustion >25-<25%", (("25", "<>"),)),
    ("Tumor < 1/3 palpebra", (("1", "<"),)), ("Eksisi Keloid « 5cm", (("5", "<"),)), ("Aff Hecting Besar(»10 cm)", (("10cm", ">"),)),
    ("Hecting (»20)", (("20", ">"),)), ("» 10Jahitan", (("10", ">"),)), ("> 0,5 cm", (("0", ">"),)), ("> 0.5 cm", (("0", ">"),)),
    ("TUMOR KULIT > IO CM BE III", (("10", ">"),)), ("Ekstirpasi mucocele < l cm", (("1", "<"),)), ("Biopsy Mamma ukuran <lcm", (("1", "<"),)),
    ("Angkat Jahitan » 10 Cm", (("10cm", ">"),)), ("LEPAS JAHITAN (< 5 CM)", (("5cm", "<"),)), ("Aff Heacting < 5 cm", (("5cm", "<"),)),
    ("Eksisi Keloid < 5 cm", (("5", "<"),)), ("Perawatan luka > 10 cm", (("10", ">"),)),
    ("Amputasi jari >", (("?", ">"),)), ("Perawatan Luka Bakar <", (("?", "<"),)), ("Terapi Oxigen (>)", (("?", ">"),)),
    ("1-5 lesi dan >5 lesi", (("5", ">"),)), ("insisi abses < 5 cm | bedah", (("5", "<"),)),
    # rentang, derau, dan kata yang bukan batas
    ("Angkat Jahitan > 5-10 Jahitan", ()), ("Rawat Luka Bakar ≥ 5 - 10 %", ()), ("luas diatas 5 s/d 10 meter", ()), ("5 - < 10 cm", ()), ("1 s d 5 jahitan", ()),
    ("Ganti Verban Sedang (16 cm s/d 50 cm)", ()), ("An<>kat Plate", ()), ("Scallin<>", ()), ("»3 Operasi Pemasangan Traksi", ()), ("IMRI «1.5 tesla", ()),
    ("Foto Ekstremitas Atas 2 posisi", ()), ("Laser Lengan Bawah 3x tindakan", ()), ("minimal care ruang HCU / hari", ()),
    ("PERAWATAN WSD 15%", ()), ("Crown E-max", ()), ("Jahit luka 5 cm", ()), ("Hecting Kecil (-5 cm)", ()), ("hecting s 5", ()),
    ("PSIKOTERAPI IO S/D 30 MENIT", ()), ("Syringe pump />12 – 24 jam", ()), ("USG <EPALA (BAYI)", ()), ("TUMORKULIT<TCM 4 r", ()),
    ("D-III s/d S-1", ()), ("3»00 300 24", ()), ("Surat Rujukan ke Atas Kasus", ()),
]
TANDA = [("Lepas Jahitan ≤ 10", "Lepas Jahitan < 10"), ("LESI ˃10 cm", "LESI >10 cm"), ("Rawat Luka » 10 Cm", "Rawat Luka > 10 Cm"),
         ("»3 Operasi", "»3 Operasi"), ("SGOT", "SGOT")]

if __name__ == "__main__":
    gagal = 0
    for n, mau in BATAS:
        dapat = batas(n)
        gagal += dapat != mau
        print("OK   " if dapat == mau else "GAGAL", "batas", repr(n), dapat, "" if dapat == mau else f"seharusnya {mau}")
    for n, mau in TANDA:
        dapat = tanda_baku(n)
        gagal += dapat != mau
        print("OK   " if dapat == mau else "GAGAL", "tanda", repr(n), "->", repr(dapat))
    print("GAGAL:", gagal)
    sys.exit(1 if gagal else 0)
