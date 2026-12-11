"""Kamus alias v3: padanan istilah Indonesia -> Inggris berbasis FRASA UTUH dan KONTEKS.

Perbedaan dengan v2 (pilot/src/medterm_id_en.py, dipertahankan untuk baseline):
- Kata tunggal/singkatan yang ambigu tidak lagi diterjemahkan tanpa syarat. Contoh: "sectio"/"seksio" dihapus
  (vena sectio, sectio alta, frozen section bukan seksio sesarea); "sc" hanya berarti seksio sesarea dalam konteks
  kebidanan/operasi, dan berarti injeksi subkutan dalam konteks injeksi.
- Setiap entri bisa punya `konteks` (salah satu tag harus ada di nama/judul/kategori) dan `kecuali` (pola yang
  membatalkan entri).
- Konteks dibaca dari nama layanan + judul bagian + kategori standar.

Semua entri v3 belum divalidasi PMIK. Tabel lengkap untuk ditinjau: pilot/config/kamus_alias_v3.csv
(dibuat dengan: python -I pilot/src/kamus_alias.py).
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from medterm_id_en import PHRASES as V2  # noqa: E402
from medterm_id_en import SUFFIX  # noqa: E402

KONTEKS = {
    "lab": r"laborat|patologi klinik|hematolog|kimia|serolog|imunolog|urin|darah lengkap|darah rutin|elektrolit|fungsi hati"
           r"|fungsi ginjal|lipid|profil|sgot|sgpt|ureum|kreatinin|kolesterol|hemoglobin|glukosa|gula darah|asam urat",
    "patologi": r"patologi|histopatolog|sitolog|jaringan|biopsi|vries|potong beku|frozen",
    "radiologi": r"radiolog|rontgen|r[oö]ntgen|x ?ray|\bfoto\b|\busg\b|\bct\b|ct ?scan|\bmri\b|ultrasono|mammogra|kontras"
                 r"|\bap\b|lateral|\bpa\b|oblique|pencitraan",
    "usg": r"\busg\b|ultrasono|doppler|\becho\b",
    "obgyn": r"kebidanan|obstetri|ginekolog|obgyn|kandungan|bersalin|persalinan|partus|\bvk\b|nifas|hamil|\bkb\b"
             r"|kontrasepsi|caesar|sesar",
    "kb": r"\bkb\b|kontrasepsi|keluarga berencana|akdr|\biud\b|implan",
    "operasi": r"operasi|operatif|\bbedah\b|kamar operasi|anestesi",
    "injeksi": r"injeksi|\binj\b|suntik|\bim\b|\biv\b|intramusk|intraven|subkutan|subcutan|\bdrip\b",
    "mata": r"\bmata\b|oftalm|refraksi|visus|katarak|kornea|retina",
    "rehab": r"rehabilit|fisioterapi|terapi|okupasi|wicara",
    "kateter": r"kateter|catheter|dower|pasang|pemasangan|\baff\b|lepas|ganti",
}
KONTEKS_RX = {k: re.compile(v) for k, v in KONTEKS.items()}
KATEGORI_TAG = {"Laboratorium": "lab", "Radiologi": "radiologi", "Kebidanan": "obgyn", "Rehab Medik": "rehab"}

# alias v2 yang dihapus (alasan dicatat di tabel tinjauan)
HAPUS = {
    "sectio": "kata tunggal; juga muncul di vena sectio, sectio alta, frozen section",
    "seksio": "kata tunggal; sama dengan 'sectio'",
    "sc": "singkatan ambigu (seksio sesarea / subkutan); diganti entri berkonteks",
    "speak": "bukan istilah layanan",
    "ogd@upper gastrointestinal series": "alias 'ogd' terdaftar dua kali dengan arti berbeda; dipertahankan arti endoskopi",
}
# alias v2 yang dipertahankan tetapi wajib konteks: alias -> (konteks, kecuali)
BERSYARAT = {
    "k": ({"lab"}, None), "na": ({"lab"}, None), "cl": ({"lab"}, None), "ht": ({"lab"}, None), "pt": ({"lab"}, None),
    "led": ({"lab"}, None), "rf": ({"lab"}, None), "ana": ({"lab"}, None), "gram": ({"lab", "patologi"}, r"per gram|/ ?gram"),
    "foto": ({"radiologi"}, r"copy|kopi|klinis|dokumentasi|pas foto"),
    "photo": ({"radiologi"}, r"copy|kopi|klinis|dokumentasi"),
    "kepala": ({"radiologi"}, None), "tangan": ({"radiologi"}, None), "kaki": ({"radiologi"}, r"diabet"),
    "dada": ({"radiologi"}, None), "perut": ({"radiologi"}, None), "paha": ({"radiologi"}, None),
    "lutut": ({"radiologi"}, None), "bahu": ({"radiologi"}, None), "panggul": ({"radiologi"}, None),
    "cervical": ({"radiologi"}, r"serviks|cervix|portio"), "servikal": ({"radiologi"}, r"serviks|cervix|portio"),
    "obstetri": ({"usg"}, None), "kehamilan": ({"usg"}, None), "janin": ({"usg"}, None),
    "tvs": ({"usg", "obgyn", "radiologi"}, None), "spiral": ({"kb", "obgyn"}, r"\bct\b|ct ?scan"),
    "vc": ({"patologi", "lab"}, None), "dc": ({"kateter"}, r"shock|syok"), "ark": ({"mata"}, None),
    "bno": ({"radiologi"}, None), "latihan": ({"rehab"}, None),
}
# arti v2 yang diganti
GANTI_ARTI = {"hernia": "hernia repair", "transvaginal": "transvaginal ultrasound", "tvs": "transvaginal ultrasound"}
# entri baru: (alias dipisah '|', padanan, konteks atau None, kecuali atau None, catatan)
BARU = [
    ("sectio caesarea|sectio caesaria|sectio cesarea|sectio sesarea|sectio sesaria|seksio sesarea|seksio sesaria"
     "|seksio caesarea|seksio cesarea|sectio caesar|sectio secaria|operasi caesar|operasi sesar|operasi sc|caesarean"
     "|cesarean|sc elektif|sc cito|sc emergency|re sc|resc", "cesarean section delivery", None, None,
     "frasa utuh seksio sesarea"),
    ("sc", "cesarean section delivery", {"obgyn", "operasi"}, r"injeksi|\binj\b|suntik|\bim\b|\biv\b",
     "SC = seksio sesarea hanya dalam konteks kebidanan/operasi"),
    ("sc", "subcutaneous injection", {"injeksi"}, None, "SC = subkutan dalam konteks injeksi"),
    ("vena sectio|vena seksi|venaseksi|venesectio|venasectio|vena sectie|vena section", "venous cutdown", None, None,
     "bukan seksio sesarea"),
    ("sectio alta|seksio alta", "suprapubic cystotomy", None, None, "bukan seksio sesarea"),
    ("frozen section|potong beku", "frozen section pathology", None, None, "bukan seksio sesarea"),
    ("injeksi im|im injeksi|intramuskular|intramuscular|intra muskular", "intramuscular injection", None, None, ""),
    ("injeksi iv|iv injeksi|intravena|intravenous|intra vena", "intravenous injection", None, None, ""),
    ("subkutan|subcutan|sub kutan|subcutaneous|injeksi sc", "subcutaneous injection", None, None, ""),
    ("intrakutan|intracutan|intra kutan|injeksi ic", "intradermal injection", None, None, ""),
    ("hernia inguinalis|hernia inguinal|hil|hernia skrotalis|hernia scrotalis", "repair of inguinal hernia", None, None,
     "hernia dirinci per jenis"),
    ("hernia umbilikalis|hernia umbilical|hernia umbilicalis", "repair of umbilical hernia", None, None, ""),
    ("hernia femoralis|hernia femoral", "repair of femoral hernia", None, None, ""),
    ("hernia insisional|hernia incisional|hernia ventralis|hernia ventral", "repair of incisional ventral hernia", None,
     None, ""),
    ("serviks|cervix|servix|portio", "cervix uteri", None, None, ""),
    ("cervical|servikal", "cervix uteri", {"obgyn"}, None, "cervical dalam konteks kebidanan = serviks"),
    ("dc shock|dc-shock|dc syok", "cardioversion defibrillation", None, None, ""),
    ("omd", "upper gastrointestinal series", {"radiologi"}, None, "pengganti 'ogd' arti radiologi"),
]


def _entries():
    out = []
    for key, en in V2.items():
        for a in key.split("|"):
            if a in HAPUS or f"{a}@{en}" in HAPUS:
                continue
            kon, kec = BERSYARAT.get(a, (None, None))
            src = "v2+konteks" if a in BERSYARAT else "v2"
            out.append(dict(alias=a, padanan=GANTI_ARTI.get(a, en), konteks=kon, kecuali=kec,
                            sumber="v2 (arti diganti)" if a in GANTI_ARTI else src, catatan=""))
    for aliases, en, kon, kec, note in BARU:
        for a in aliases.split("|"):
            out.append(dict(alias=a, padanan=en, konteks=kon, kecuali=kec, sumber="v3", catatan=note))
    # frasa terpanjang dulu; entri berkonteks sebelum entri bebas konteks untuk alias yang sama
    out.sort(key=lambda e: (-len(e["alias"]), e["konteks"] is None))
    for e in out:
        e["rx"] = re.compile(rf"(?<![a-z0-9]){re.escape(e['alias'])}(?![a-z0-9])")
        e["kec_rx"] = re.compile(e["kecuali"]) if e["kecuali"] else None
    return out


ENTRIES = _entries()


def _norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^0-9a-z/]+", " ", str(s).lower())).strip()


def tags_konteks(nama, judul="", kategori_std=""):
    t = f" {_norm(nama)} {_norm(judul)} "
    tags = {k for k, rx in KONTEKS_RX.items() if rx.search(t)}
    if kategori_std in KATEGORI_TAG:
        tags.add(KATEGORI_TAG[kategori_std])
    return tags


def translate_v3(nama, judul="", kategori_std="", rest=True):
    """-> (teks terjemahan, daftar alias yang dipakai). Frasa yang cocok dibuang dari teks sebelum frasa berikutnya."""
    tags = tags_konteks(nama, judul, kategori_std)
    full = f" {_norm(nama)} {_norm(judul)} "
    s = " " + _norm(nama) + " "
    found, used = [], []
    for e in ENTRIES:
        if not e["rx"].search(s):
            continue
        if e["konteks"] and not (e["konteks"] & tags):
            continue
        if e["kec_rx"] and e["kec_rx"].search(full):
            continue
        found.append(e["padanan"])
        used.append(f"{e['alias']}->{e['padanan']}")
        s = e["rx"].sub(" ", s)
    words = []
    if rest:
        for w in s.split():
            for a, b in SUFFIX:
                if len(w) > len(a) + 2 and w.endswith(a):
                    w = w[: -len(a)] + b
                    break
            words.append(w)
    return re.sub(r"\s+", " ", " ".join(dict.fromkeys(found)) + " " + " ".join(words)).strip(), used


def tulis_tabel(path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["alias", "padanan_en", "konteks_wajib", "kecuali_bila", "sumber", "catatan", "status_validasi"])
        for e in sorted(ENTRIES, key=lambda e: (e["sumber"] == "v2", e["alias"])):
            w.writerow([e["alias"], e["padanan"], ";".join(sorted(e["konteks"])) if e["konteks"] else "",
                        e["kecuali"] or "", e["sumber"], e["catatan"], "belum divalidasi"])
        for a, why in HAPUS.items():
            w.writerow([a.split("@")[0], "(dihapus)", "", "", "dihapus dari v2", why, "belum divalidasi"])


if __name__ == "__main__":
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "config", "kamus_alias_v3.csv")
    tulis_tabel(p)
    n = {}
    for e in ENTRIES:
        n[e["sumber"]] = n.get(e["sumber"], 0) + 1
    print("entri:", len(ENTRIES), n, "->", p)
    tests = [("sectio caesaria", "", "Kebidanan"), ("vena sectio", "", "Tindakan Lain"), ("sectio alta", "BEDAH UROLOGI", ""),
             ("injeksi im iv sc ic", "", "Tindakan Lain"), ("sc elektif", "", "Kebidanan"), ("sc", "TINDAKAN KEBIDANAN", ""),
             ("sc", "", "Tindakan Lain"), ("frozen section semua jaringan", "PATOLOGI ANATOMI", ""),
             ("pemasangan spiral", "KB", ""), ("spiral ct thorax", "RADIOLOGI", "Radiologi"), ("foto copy rekam medis", "", ""),
             ("foto thorax", "RADIOLOGI", "Radiologi"), ("k", "ELEKTROLIT", "Laboratorium"), ("k", "", "Tindakan Lain"),
             ("biopsi servikal", "", "Kebidanan"), ("vertebra cervical ap lat", "RADIOLOGI", "Radiologi"),
             ("dc shock", "", ""), ("pasang dc", "", ""), ("hernia umbilikalis", "", "")]
    for t in tests:
        print(f"  {t[0]!r:32} judul={t[1]!r:22} -> {translate_v3(*t)[0]}")
