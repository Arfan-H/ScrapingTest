"""Normalisasi nama berkonteks (nama_norm_v2) untuk eksperimen nama baku.

Sama dengan pilot/src/normalize.py:norm_name (dipakai parser beku), KECUALI dua singkatan yang dulu diekspansi tanpa
konteks dan terbukti salah:
  sc : "injeksi im/iv/sc"        -> subkutan          (dulu: sectio caesarea; 131 baris injeksi, 50 RS)
       konteks kebidanan/operasi -> sectio caesarea
       tanpa konteks             -> tetap "sc"
  dc : "dc shock" / "dc syok"    -> tetap "dc shock" (defibrilasi; dulu: dower kateter shock; 355 baris, 122 RS)
       konteks kateter           -> dower kateter
       tanpa konteks             -> tetap "dc"
Konteks dibaca dari nama asli + judul tabel baris itu sendiri (bukan judul yang diteruskan).
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "pilot", "src"))
from normalize import ABBR, split_glued, std_category  # noqa: E402,F401

RX_INJEKSI = re.compile(r"injeksi|injection|\binj\b|suntik|\bim\b|\biv\b|\bic\b|intramusk|intraven|subkutan|subcutan|\bdrip\b")
RX_OBGYN = re.compile(r"kebidanan|obstetri|ginekolog|obgyn|obsgyn|kandungan|bersalin|persalinan|partus|\bvk\b|nifas|"
                      r"hamil|caesar|sesar|sectio|seksio|operasi|operatif|\bbedah\b|\bok\b|anestesi|elektif|cito|miomektomi|"
                      r"tubektomi|histerektomi|\bmow\b|plasenta|perineum|pervaginam|bayi|neonat")
RX_SHOCK = re.compile(r"\bdc\W{0,3}(?:shock|syok|schock)|defibril|kardioversi|cardiovers")
RX_KATETER = re.compile(r"kateter|catheter|dower|folley|foley|urin|\bpasang|pemasangan|\baff\b|lepas|ganti|bladder|\bbak\b")


def norm_name_v2(nama_asli, judul=""):
    """-> (nama_norm_v2, alasan perubahan atau '')."""
    s = split_glued(str(nama_asli)).lower()
    ctx = f"{s} {str(judul).lower()}"
    s = re.sub(r"[()\[\],;:+*]", " ", s)
    s = re.sub(r"\s*/\s*", " / ", s)
    s = re.sub(r"[^a-z0-9/<>\-. ]", " ", s)
    out, why = [], ""
    toks = s.split()
    for i, t in enumerate(toks):
        if t == "sc":
            if RX_INJEKSI.search(ctx):
                out.append("subkutan")
                why = "sc->subkutan (konteks injeksi)"
            elif RX_OBGYN.search(ctx):
                out.append("sectio caesarea")
            else:
                out.append("sc")
                why = "sc dibiarkan (tanpa konteks)"
            continue
        if t == "dc":
            if RX_SHOCK.search(ctx):
                out.append("dc")
                why = "dc shock dibiarkan (defibrilasi)"
            elif RX_KATETER.search(ctx):
                out.append("dower kateter")
            else:
                out.append("dc")
                why = "dc dibiarkan (tanpa konteks)"
            continue
        out.append(ABBR.get(t, t))
    return re.sub(r"\s+", " ", " ".join(out)).strip(" .-"), why


if __name__ == "__main__":
    for n, j in [("Injeksi IM/IV/SC/IC", ""), ("Memberikan injeksi IM / SC", ""), ("SC elektif", ""), ("Pendamping SC", ""),
                 ("Pendamping SC", "TINDAKAN KEBIDANAN"), ("DC Shock", ""), ("DC syok / kardioversi", "IGD"),
                 ("Pasang DC", ""), ("Aff DC", ""), ("Set SC", ""), ("USG Abdomen", "")]:
        print(f"{n!r:34} judul={j!r:22} -> {norm_name_v2(n, j)}")
