"""Arti kolom harga dari judul kolomnya: kelas, komponen, total, atau varian.

arti(path): path = daftar judul bertingkat dari atas ke bawah (["KELAS 2", "JRS"]) ->
dict(kelas, komponen, total (bool), varian, teks). Dipakai bersama lanjutan judul antar-halaman (rapikan_kepala).
"""
import re

KOMP = [
    ("jasa sarana", r"sarana|prasarana|\bj\.?\s*r\.?\s*s\b|\bj\.?\s*s\b|\bjasa\s*(rumah\s*sakit|rs|rsud|r\.?s\.?)\b|\brumah\s*sakit\b|\bblud\b|\bhospital\b"),
    ("jasa paramedis", r"paramedi[sk]|keperawatan|perawat\b|bidan|asisten|penata|non\s*medi[sk]|tenaga"),
    ("jasa medis", r"\bj\.?\s*m\b|jasa\s*(medi[sk]|dokter|dr)\b|\bmedi[sk]\b(?!.*paramedi)|operator|opreator"),
    ("jasa anestesi", r"anest|anast"),
    ("jasa pelayanan", r"pelayanan|pel\b|layanan|japel|jaspel|\bj\.?\s*p\b|\bjasa\b"),
    ("abodemen", r"abodemen|abonemen"),
    ("bhp", r"\bbhp\b|\bbmhp\b|bakhp|habis\s*pakai|bahan|\balat\b|alkes|obat|farmasi|reagen|film|\bbbm\b"),
    ("akomodasi", r"akomodasi|kamar|makan|gizi|sewa"),
]
KOMP = [(a, re.compile(b, re.I)) for a, b in KOMP]
TOTAL = re.compile(r"\b(tarif|tarip|tarf|jumlah|jml|total|totat|harga|biaya|besar(?:an|nya)?|nilai|retribusi|rupiah|rp)\b", re.I)
KELAS_RX = [
    ("Non-VIP", r"\bnon\s*[-–]?\s*[vw]\.?\s*i\.?\s*p\b"), ("Non Kelas", r"\bnon\s*-?\s*kelas\b"), ("Non Paviliun", r"\bnon\s*-?\s*pav\w*"),
    ("Super VIP", r"super\s*[vw]\.?i\.?p|svip|[vw]{3}ip"), ("VVIP", r"\b[vw]{2}\.?\s*i\.?p\b|\bwip\b|\bwvip\b|\bvwip\b"),
    ("VIP A", r"\bv\.?i\.?p\.?\s*a\b"), ("VIP B", r"\bv\.?i\.?p\.?\s*b\b"), ("VIP Utama", r"\bvip\s*utama\b"), ("VIP", r"\bv\.?\s*i\.?\s*p\b"),
    ("Paviliun III", r"\bpav(?:il|iliun)?\.?\s+(iii|3|111|i1i|ii1|1ii)\b"), ("Paviliun II", r"\bpav(?:il|iliun)?\.?\s+(ii|2|11|i1|1i)\b"),
    ("Paviliun I", r"\bpav(?:il|iliun)?\.?\s+(i|1|l)\b"),
    ("Paviliun", r"\bpav(?:il|iliun|iljun|ilyun)?\b"), ("Utama", r"\butama\b|\but\b"), ("Teladan", r"\bteladan\b"),
    ("III A", r"\b(iii|111|3)\s*-?\s*a\b"), ("III B", r"\b(iii|111|3)\s*-?\s*b\b"), ("II A", r"\b(ii|11|2)\s*-?\s*a\b"), ("II B", r"\b(ii|11|2)\s*-?\s*b\b"),
    ("I A", r"\b(i|1)\s*-?\s*a\b"), ("I B", r"\b(i|1)\s*-?\s*b\b"),
    ("III", r"\b(iii|111|i1i|ii1|1ii|ill|lll|3)\b"), ("II", r"\b(ii|11|i1|1i|il|ll|2)\b"), ("I", r"\b(i|1|l)\b"),
    ("ICU/ICCU", r"\bicu\s*/\s*iccu\b"), ("NICU/PICU", r"\bnicu\s*/?\s*picu\b|\bpicu\s*/?\s*nicu\b"), ("ICCU", r"\biccu\b"), ("NICU", r"\bnicu\b"), ("PICU", r"\bpicu\b"),
    ("ICU", r"\bicu\b"), ("HCU", r"\bhcu\b"), ("Isolasi", r"\bisolasi\b"), ("Rawat Jalan", r"rawat\s*jalan|\bpoli\w*|\brj\b|\brajal\b"), ("Rawat Inap", r"\bri\b|\branap\b|\brinap\b"), ("IGD", r"\bigd\b|\bugd\b"),
]
KELAS_RX = [(a, re.compile(b, re.I)) for a, b in KELAS_RX]
KELAS_KATA = re.compile(r"(?i)\b(kelas|kela8|klas|kls|kl|kelss|klab|ilab|mlas)\b")


def kelas_dari(t):
    """Label kelas dari satu judul kolom pendek; '' bila bukan kelas. Beberapa kelas digabung "III, II, I" -> "III-II-I"."""
    s = re.sub(r"(?i)\(?\s*rp\.?\s*\)?|\brupiah\b", " ", t)
    s = re.sub(r"(?i)\b(tarif|tarip|biaya|harga|jumlah|total|ruang|rawat\s*inap|perawatan|pasien|ina-?cbg'?s?)\b", " ", s).strip(" .:-()")
    ada_kata = bool(KELAS_KATA.search(s))
    s2 = re.sub(r"\s+", " ", KELAS_KATA.sub(" ", s)).strip(" .:-()")
    if not s2:
        return ""
    sisa, out = s2, []
    for lab, rx in KELAS_RX:
        m = rx.search(sisa)
        if m:
            out.append((m.start(), lab))
            sisa = sisa[:m.start()] + " " * (m.end() - m.start()) + sisa[m.end():]
    if not out:
        return ""
    lain = re.sub(r"(?i)\b(dan|atau|s/d|sd)\b|[\s/,&.\-()+]+", "", sisa)
    if len(lain) > (4 if ada_kata else 1):
        return ""
    out.sort()
    return "-".join(dict.fromkeys(x for _, x in out))


def arti(path):
    teks = [re.sub(r"\s+", " ", p).strip() for p in path if p and re.search(r"[A-Za-z0-9]", p)]
    kelas, komponen, total, varian = "", "", False, []
    for p in teks:
        if re.fullmatch(r"(?i)\W*(kelas|ruang|klas)?\s*(perawatan|rawat\s*inap|pelayanan)?\W*", p) and re.search(r"(?i)kelas|klas|ruang|perawatan|inap", p):
            continue                                    # judul kelompok kelas tanpa kelas tertentu
        k = kelas_dari(p)
        if k:
            kelas = k if not kelas else kelas
            if TOTAL.search(p):
                total = True
            continue
        c = next((a for a, rx in KOMP if rx.search(p)), "")
        q = re.sub(r"(?i)\(?\s*(dalam\s*)?rp\.?\s*\)?|\brupiah\b", " ", p).strip(" .:-()")
        if c and not (TOTAL.search(q) and re.search(r"(?i)\b(tarif|jumlah|total|biaya|besar\w*)\b.*\b(pelayanan|layanan|tindakan|pemeriksaan|rumah sakit|rsud|retribusi)\b", q)
                      and not re.search(r"(?i)jasa|sarana|bahan|bhp", q)):
            komponen, total = re.sub(r"[^a-z0-9/& ]+", " ", q.lower()).strip(), False
            kom_std = c
            continue
        if TOTAL.search(p):
            total = True
            komponen = "" if re.search(r"(?i)\b(jumlah|total|tarif)\b", p) else komponen
            v = re.sub(r"(?i)\bina\W*(?:cb)?g?'?s?\b|\bcbg'?s?\b", " ", TOTAL.sub(" ", q))
            v = re.sub(r"\s+", " ", v).strip(" .:-()/")
            if len(re.sub(r"[^A-Za-z]", "", v)) >= 3 and not re.search(r"(?i)^(pelayanan|layanan|tindakan|pemeriksaan|per|untuk|yang|baru|satuan|kelas|dan|paket)\b", v):
                varian.append(v)
            continue
        if re.search(r"[A-Za-z]{2}", q):
            varian.append(q)
    del teks
    if not komponen:
        total = True
    return dict(kelas=kelas, komponen=komponen, komponen_std=kom_std if komponen else "", total=total and not komponen, varian=" ".join(varian), teks=" > ".join(path))
