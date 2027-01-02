"""Rakit baris tarif dataset dari hasil struktur tabel (kumpul_baris.py), per PDF.

Untuk tiap baris tabel:
- Arti kolom harga dari judul kolomnya (arti_kolom.py). Tabel lanjutan tanpa judul memakai judul tabel sebelumnya bila
  letak kolomnya sama; tanpa judul sama sekali dipakai hitungan (kolom terakhir = jumlah kolom sebelumnya -> total).
- Nama: teks sel nama. Parser beku (parser_bersih.py) memberi kategori, konteks kelas dari judul, dan nama untuk butir
  yang bergantung pada judulnya ("Sedang" -> "Operasi Gigi - Sedang"). Baris yang hanya berisi kelas ("a) Kelas III")
  memakai judul terakhir di tabelnya sebagai nama, kelasnya dari baris itu.
- Harga: satu baris keluaran per kolom total (per kelas/varian). Kolom komponen disimpan di rincian dan dipakai memeriksa
  jumlah. Tabel yang hanya punya komponen tanpa total menghasilkan baris per komponen.
"""
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from arti_kolom import arti, kelas_dari  # noqa: E402
from baris_tabel import KELAS, KODE, SATUAN  # noqa: E402
from hierarki_butir import KELOMPOK, UNIT, besar, daftar_tanpa_harga, isi_kelompok, satu, susun_induk  # noqa: E402
from to_standard import COMP_NAME, FRAGMENT, std_kelas  # noqa: E402
from to_standard import clean_name as clean_name_parser  # noqa: E402

BUKAN_TARIF = re.compile(r"(?i)^\W*(?:tanggal|nomor|tahun|no\.?\s*:|lampiran|peraturan|ditetapkan|diundangkan|pada tanggal|berita daerah|lembaran daerah|nip)\b(?!.*\b(?:tarif|rp)\b)")
NOMOR_DEPAN = re.compile(r"^\s*(?:\(?\d{1,4}\s*[.)}\]]\s*|\(?(?:([A-Za-z])\1{1,2})\s*[.)]\s*|\(?[A-Za-z]\s*[.)]\s+|\(?[a-z]\s*[.)]\s*(?=[A-Z0-9(<>≤≥])|\(?[ivxIVX]{1,7}\s*[.)]\s*|[IVX]{1,5}\s+[IVX]{1,3}\s+(?=[A-Z]{4})|[A-Z]\s+[IVX]{1,5}\s+(?=[A-Z]{4})|\d{1,3}(?:\.\d{1,3})+\.?\s+|[-–•*·+]\s*)")
FRAG2 = re.compile(r"(?i)^(ringan|sedang|berat|kecil|besar|khusus|sederhana|canggih|minor|mayor|mudah|sulit|umum|spesialis|sub\s*spesialis|dokter umum|dokter spesialis|"
                   r"(dengan|tanpa|non)[\s-]*(kontras|penyulit|komplikasi|operasi|anestesi|narkose|narcose|bius)|pagi|siang|sore|malam|dewasa|anak(-anak)?|bayi|cito|elektif|"
                   r"baru|lama|pasien (baru|lama)|i{1,3}|iv|[a-d]|\d{1,2})(\s+([a-d1-4]|i{1,3}))?$")


# nama yang tidak berarti tanpa judul di atasnya
PECAHAN = re.compile(r"(?i)^\W*(?:(?:dengan|dgn|tanpa|oleh|untuk|pada|per|dan|atau|di(?:atas|bawah)?|lebih|kurang|maksimal|minimal|setiap|tiap|termasuk|tidak|non|ke)\b.*|"
                     r"[<>≤≥]?\s*\d+(?:[.,]\d+)?\s*(?:-|–|s/?d\.?|sampai|sd)?\s*\d*\s*(?:m3|m³|tahun|thn|th|bulan|bln|hari|hr|jam|menit|kg|gram|gr|cm|mm|m|km|ml|cc|liter|%|jahitan|lokasi|x|kali|orang|sisi|posisi|"
                     r"gigi|film|jari|titik|lesi|buah|elemen|rahang|regio|kuadran|lembar|kantong|unit|kunjungan|sesi)(?:\b|(?<=%)).*|"
                     r"(?:luas|ukuran|diameter|panjang|berat)\s*[<>≤≥]?\s*\d.*|(?:derajat|grade|tingkat|tk|golongan|gol|tipe|type|kategori|kelompok|stadium|tahap|level)\.?\s*(?:[ivx]{1,4}|\d|[a-d]|khusus)\b.*|"
                     r"(?:ap|pa|lat|lateral|oblique|ap\s*[/+&-]\s*lat(?:eral)?|dekstra|sinistra|kanan|kiri|bilateral|unilateral)|"
                     r"(?:s\s?[-.]?\s?[123]|d\s?[-.]?\s?(?:i{1,3}|iv|[1-4])|diploma\s*(?:[1il|]{1,3}v?|iv|[1-4])|strata\s*\S{1,3}|sma|smk|smu|slta|sltp|smp)\b.{0,25}|"
                     r"(?:minimal|partial|parsial|total|intermediate|self|full)\s*care|(?:perawatan|rawat|ruang)\s*(?:reguler|intensi[fv]|isolasi|biasa|khusus|gabung)|(?:bayi\s+)?(?:fisiologis?|patologis?|normal)|"
                     r"(?:laki[\s-]*laki|pria|wanita|perempuan|hidup|mati|meninggal)|pemeriksaan\s*(?:luar|dalam)?\s*\((?:luar\s+)?jam\s+(?:dinas|kerja)\)|zona\s*(?:[ivx]{1,4}|\d)\b.*|(?:sub\s*|grand\s*)?(?:total|jumlah)(?:\s+(?:total|biaya|tarif|paket|harga|keseluruhan))?|(?:dalam|luar)\s+(?:kota|daerah|provinsi|propinsi|wilayah|negeri|pulau|jam\s+(?:kerja|dinas))\b.*|(?:tarif|tarip|biaya|cyto|cito|gabungan(?:/bersama)?|biasa|elektif|reguler)|"
                     r"(?:pasang|pemasangan|cabut|pencabutan|lepas|aff|kontrol|perawatan|baru|lama|hamil|otomatis|manual)|(?:perawat|bidan|dokter|dokter (?:umum|spesialis|sub\s*spesialis|gigi|jaga|ahli))|"
                     r"(?:(?:ringan|sedang|berat|kecil|besar|khusus|sederhana|canggih|kompleks|komp(?:re|er)hensif|sedikit|banyak)\s*(?:/|dan\b|&)?\s*){1,3}|"
                     r"(?:sangat\s+)?(?:ringan|sedang|berat|kecil|besar|khusus|sederhana|canggih|luas|sulit|mudah|pendek|panjang|dalam|lengkap|rutin)(?:\s*(?:i{1,3}|[1-4a-d]))?(?:\s*(?:\([^)]{1,60}\)|[<>≤≥]\s*\d.{0,20}))?)\W*$")


GENERIK = re.compile(r"(?i)^\W*(?:(?:jenis|macam|daftar|bidang)\s+)?(?:tindakan|pemeriksaan|pelayanan|layanan|lain[\s-]*lain(?:nya)?|uraian|umum|tarif|tarip|biaya|okupasi terapi|terapi (?:okupasi|wicara)|psikologi)\W*$")
GENERIK2 = re.compile(r"(?i)^\W*(?:(?:jenis|macam|daftar|bidang)\s+)?(?:tindakan|pemeriksaan|pelayanan|layanan|lain[\s-]*lain(?:nya)?|uraian|umum|tarif|tarip|biaya)\W*$")
# judul kolom yang terbaca sebagai baris, dan judul dokumen: bukan judul kelompok layanan
JUDUL_KOLOM = re.compile(r"(?i)^\W*(?:tarif|tarip|harga|biaya)\W*(?:rupiah|rp)\W*$|^\W*(?:kelas|klas|kls)\W*$|^\W*(?:(?:no|nomor)\b\W*)?(?:(?:jenis|nama|uraian|kat[ae]gori|macam|rincian)\b\W*)(?:(?:pelayanan|layanan|tindakan|pemeriksaan|operasi|kegiatan|jasa|medis|kesehatan|dan|penerimaan)\b\W*)*"
                         r"(?:(?:kode|satuan|tarif|tarip|jumlah|kelas|ket\w*|besar\w*|non|executive|jasa|rumah|sakit|sarana|perawatan|medi[sk]|layanan|pelayanan|vv?ip|utama|i{1,3})\b\W*)*$|^\W*(?:no|nomor)\W*$|"
                         r"^\W*(?:kelas|klas|kls)\s+(?:perawatan|rawat\w*|ruang\w*)\W*$")
JUDUL_DOK = re.compile(r"(?i)^\W*(?:[IVX]{0,4}\W*)(?:pola\s*tarif|struktur\s*dan\s*besar\w*|penyesuaian\s*tarif|lampiran|peraturan\s*(?:daerah|bupati|gubernur|wali)|jenis\s*penerimaan\s*negara|badan\s*layanan\s*umum|rumah\s*sakit\s*umum\s*daerah|"
                       r"(?:provinsi|kabupaten|kota|nomor|tahun|tentang)\b|tentang\s*tari[fp]|tarif\s*(?:retribus\w*\s*)?(?:pelayanan|layanan)(?:\s*kesehatan)?(?:\s*(?:(?:pada|di)\s*)?(?:badan|blud|rsud|rumah\s*sakit|kelas\s*iii).*)?$|(?:daftar\s*)?tarif\W*$)")
UKURAN = re.compile(r"(?i)\b(ringan|sedang|berat|kecil|besar|khusus|sederhana|canggih)\b")


KATA_KOLOM = ("no nomor jenis nama uraian kategori katagori macam pelayanan layanan tindakan pemeriksaan jasa sarana prasarana rumah sakit tarif tarip jumlah total bhp bahan habis pakai satuan "
              "kode keterangan ket biaya rp rupiah kegiatan lama medis medik paramedis non executive kelas tujuan besaran volume harga operasional komponen vip vvip utama ruang perawatan jrs japel klp hari pe pak").split()
KOLOM_KUAT = {"no", "nomor", "jumlah", "total", "satuan", "bhp", "keterangan", "ket"}


def kepala_kolom(t):
    """Judul kolom yang terbaca sebagai satu baris teks: "JASA JASA No KATAGORI PELAYANAN TARIF RUMAH SAKIT PELAYANAN"."""
    from difflib import SequenceMatcher
    if re.match(r"(?i)^\W*jenis\s+\w+\s+bahan\s+bakar\b", t):
        return True
    k = re.findall(r"[A-Za-z]{2,}", t.lower())
    if len(k) < 3:
        return False
    kena = sum(any(w == v or (len(w) > 4 and SequenceMatcher(None, w, v).ratio() >= 0.8) for v in KATA_KOLOM) or w == "jenispelayanan" for w in k)
    inti = [w for w in k if w in KOLOM_KUAT or w in ("jasa", "sarana", "tarif", "tarip", "biaya", "rp", "uraian", "bahan", "harga")]
    if kena == len(k) and {"rp", "habis", "pakai", "jenispelayanan"} & set(k):
        return True
    return kena >= 0.85 * len(k) and (len(inti) >= 4 or (len(inti) >= 2 and any(w in KOLOM_KUAT for w in inti)))


# baris jumlah paket: namanya judul paketnya, bukan butir di atasnya
JUMLAH = re.compile(r"(?i)^\W*(?:[a-z0-9]{1,2}\s*[.)]\s*)?(?:sub\s*|grand\s*)?(?:total|jumlah)\b")


KEPALA_SATU = re.compile(r"(?i)^\W*(?:tarif|biaya|harga|jumlah|total|satuan|keterangan|uraian|nomor|no|rp|pakai|habis\s*pakai|bahan|jenis\s*pelayanan|jenis\s*tindakan)\W*$")


SEL_HARGA = re.compile(r"(?i)^\W*(?:(?:sesuai|dengan|harga|bahan|saat|itu|tarif|obat|yang|berlaku)\b\W*){2,}$")


HURUF_ISTILAH = re.compile(r"(?i)^\W*([a-zβα])\s*[-–]\s*(?=(?:dimer|pept|reakt|react|hcg|hbdh|arm|slab|file|tube|pap)\w*)")


def clean_name(t):
    """Pembersihan nama milik parser, tetapi satuan harga di ujungnya ("PEMAKAIAN VENTILATOR PER JAM") dipertahankan: harga per jam dan
    harga per hari bukan hal yang sama."""
    m = re.search(r"(?i)\s+per\s+(?:hari|kali|jam|orang|lembar|sesi|unit|paket)\s*$", t)
    out = clean_name_parser(t)
    return f"{out}{m.group(0).rstrip()}" if m and out and not out.lower().endswith(m.group(0).strip().lower()) else out


def mirip_kata(a, b):
    from difflib import SequenceMatcher
    return a == b or (min(len(a), len(b)) >= 4 and SequenceMatcher(None, a, b).ratio() >= 0.85)


# "Ringan 1-10 Jahitan", "Sedang (7 - 12)", "Kecil < 5 cm": ukuran yang diberi batas angka
UKURAN_ANGKA = re.compile(r"(?i)^\W*(?:[a-z0-9]\s*[.)]\s*)?(?:ringan|sedang|berat|kecil|besar|khusus|sederhana|kompleks|canggih)\s*[(:<>≤≥-]*\s*\d")


# jenjang pendidikan / asal peserta di tabel diklat dan penelitian: tidak berarti tanpa kegiatannya
JENJANG = re.compile(r"(?i)^\W*(?:(?:program\s+(?:studi\s+)?)?(?:pasca\s*sarjana|sarjana|doktoral|doktor|magister|strata|profesi|ppds|spesialis)|mahasiswa|siswa|koas|co-?ass|s(?:\s?[-.]\s?i{1,3}|\s?[-.]?\s?[123])|d(?:\s?[-.]\s?(?:i{1,3}v?|iv)|\s?[-.]?\s?[1-4])|"
                     r"dosen|peneliti|instansi|umum|pelajar|ners(?:/\s*psik)?|akademi)\b(?:\W*(?:/|,|dan|atau|&)?\W*(?:sarjana|magister|doktor|diploma|s\s?[-.]?\s?(?:i{1,3}|[123])|d\s?[-.]?\s?(?:i{1,3}v?|iv|[1-4])|ners|profesi|ppds(?:\s*i{1,2})?|sederajat|asing|swasta|negeri|pemerintah|keperawatan|kedokteran|kebidanan))*\W*$")


def pecahan(t):
    return bool(FRAG2.match(t) or PECAHAN.match(t) or FRAGMENT.match(t) or PELAKU.match(t) or UKURAN_ANGKA.match(t) or JENJANG.match(t))


PELAKU = re.compile(r"(?i)^\W*(?:[a-z0-9]\s*[.)]\s*)?(?:(?:di)?(?:tolong|lakukan|tangani)?\s*(?:oleh)?\s*)?(?:dokter|dr\b\.?|drg\b\.?|perawat|bidan|paramedi[sk]|ners|fisioterapis|psikolog|apoteker)\b.{0,32}$")


def rangkai(nama, jalur, lipat="", bulir=False):
    """Nama lengkap: nama yang melipat disambung; pecahan dan anak butir diberi judul induknya; sub-judul pelaku ("Dokter Umum",
    "Perawat") yang menaungi beberapa tindakan menjadi akhiran. -> (nama, asal, judul terpakai)"""
    if lipat and huruf(lipat) not in huruf(nama):
        return f"{lipat} {nama}", "lipat", []
    pakai = []
    J = [(t, b, rk) for t, b, k, rk in jalur if not k]
    out, asal = nama, "sel"
    if J and J[-1][2] == 2 and PELAKU.match(J[-1][0]) and not pecahan(out) and not PELAKU.match(out):
        t = bersih_nama(J[-1][0])
        if huruf(t) not in huruf(out):
            out, asal = f"{out} - {t}", "judul"
        pakai.append(J[-1][0])
        J = J[:-1]
        if J and J[-1][1] and (GENERIK.match(J[-1][0]) or UNIT.match(J[-1][0])):
            return out, asal, pakai
    if J and bulir and not J[-1][1] and not pecahan(out) and not GENERIK.match(J[-1][0]) and not JUDUL_DOK.match(J[-1][0]):
        # "- Urine" di bawah "KULTUR DAN SENSITIVITY MANUAL": anak bertanda hubung tidak berdiri sendiri
        t = bersih_nama(J[-1][0])
        ka, kb = re.findall(r"[a-z]{3,}", t.lower()), re.findall(r"[a-z]{3,}", out.lower())
        if huruf(t) not in huruf(out) and sum(any(mirip_kata(x, y) for y in kb) for x in ka) < 0.7 * max(len(ka), 1):
            return f"{t} - {out}", "judul", pakai + [J[-1][0]]
    if J and J[-1][1] and not UNIT.match(J[-1][0]):       # anak butir bernomor
        t0 = J[-1][0]
        a, b = huruf(t0), huruf(out)
        ka, kb = re.findall(r"[a-z]{3,}", t0.lower()), re.findall(r"[a-z]{3,}", out.lower())
        sama = sum(any(mirip_kata(x, y) for y in kb) for x in ka) / max(len(ka), 1)
        bentrok = bool(ka and kb and mirip_kata(ka[0], kb[0]) and UKURAN.search(t0) and UKURAN.search(out)) or (len(ka) >= 2 and ka[:2] == kb[:2] and not pecahan(out) and not set(ka[2:]) - {"umum", "lain", "lainnya"})
        if GENERIK.match(t0):
            pass
        elif a not in b and sama < 0.7 and not bentrok:
            out, asal = f"{bersih_nama(t0)} - {out}", "judul"
            pakai.append(t0)
            J = J[:-1]
            if not pecahan(out.split(" - ")[0]):
                return out, asal, pakai
        elif not pecahan(out.split(" - ")[0]):
            return out, asal, pakai + [t0]
    while pecahan(out.split(" - ")[0]) and J:
        t0 = J.pop()[0]
        t = bersih_nama(t0)
        if not huruf(t) or hanya_kelas(t) or (GENERIK2.match(t) and J) or re.match(r"(?i)^\W*tentang\b", t):
            continue
        if huruf(t) in huruf(out):
            if not pecahan(t):
                break                                      # judulnya sudah tercakup di nama
            continue
        out, asal = f"{t} - {out}", "judul"
        pakai.append(t0)
    return out, asal, pakai


KATA_PARAF = re.compile(r"(?i)^(?:perancang\w*|[rp]eraturan|per|uu|undang\w*|kabag|kasu?b?bag|kabid|hukum|asis\w*|en|sekretaris\w*|sekda|setda|daerah|kota|kabupaten|paraf\w*|koordinasi|hierarki|kepala|bagian|sub|staf|wakil|"
                        r"bupati|walikota|gubernur|direktur|dir|rsud|telah|diperiksa|tanggal|jabatan|pejabat|pengelola|pemrakarsa|skpd|opd|dinas|kesehatan|dan|[ivx]{1,3}|\d+)$")


def paraf(t):
    """Kotak paraf di kaki halaman ("Perancang Peraturan Per UU | Kabag Hukum | Asisten 1 | Sekretaris Daerah")."""
    k = re.findall(r"[A-Za-z0-9]+", t)
    if not k or not re.search(r"(?i)kabag|kasu?b?bag|perancang|sekretaris|sekda|asisten|paraf|pemrakarsa", t):
        return False
    return len(k) <= 18 and (sum(bool(KATA_PARAF.match(w)) for w in k) >= 0.7 * len(k) or (bool(re.search(r"(?i)\bka(?:su?b?)?bag\b", t)) and len(k) <= 6))


def nomor_rapi(no):
    t = re.sub(r"[^A-Za-z0-9.]", "", no or "").strip(".")
    if re.fullmatch(r"\d{1,4}|[A-Za-z]|[ivxIVX]{1,6}|\d{1,3}(\.\d{1,3})+|[A-Z](\.\d{1,2})+", t):
        return t + "."
    return ""


def bersih_nama(t):
    """Nama tanpa penomoran depan dan sisa tanda; isi lain dibiarkan."""
    s = re.sub(r"\s+", " ", t).strip()
    for _ in range(2):
        s2 = NOMOR_DEPAN.sub("", s)
        if len(re.sub(r"[^A-Za-z0-9]", "", s2)) < 1:
            break
        s = s2
    s = re.sub(r"(?i)[\s,;:]*(?:yang\s+)?terdiri\s+(?:dari|atas)(?:\s+tindakan)?(?:\s+antara\s+lain)?\W*$", "", s) or s
    s = re.sub(r"\s*\*{1,3}\)?\s*$", "", s) or s
    return s.strip(" :;,|_~").lstrip(". ")


def kode_rapi(k, nama=""):
    """Kode INA-CBG: "G-1-10-1I" -> "G-1-10-II" (I terbaca 1/l); tingkat dicocokkan dengan RINGAN/SEDANG/BERAT di namanya."""
    t = re.sub(r"\s+", "", str(k or "")).upper().replace("–", "-").replace("_", "-")
    m = re.fullmatch(r"([A-Z01])-?([\dOIL])-?([\dOIL]{2})-?([I1L|]{1,4}|0|O)", t)
    if not m:
        return re.sub(r"\s+", " ", str(k or "")).strip()
    a = {"0": "O", "1": "I"}.get(m.group(1), m.group(1))
    ang = lambda x: x.replace("O", "0").replace("I", "1").replace("L", "1")  # noqa: E731
    e = "0" if m.group(4) in ("0", "O") else "I" * min(len(m.group(4)), 3)
    t_ = {"ringan": "I", "sedang": "II", "berat": "III"}
    w = re.search(r"(?i)\b(ringan|sedang|berat)\b\W*$", nama or "")
    if w and e != "0":
        e = t_[w.group(1).lower()]
    return f"{a}-{ang(m.group(2))}-{ang(m.group(3))}-{e}"


def huruf(t):
    return re.sub(r"[^a-z0-9]", "", str(t).lower())


def rapi_kelas(t):
    """"Kelas ( 1, 2, 3 )" -> "Kelas 1, 2, 3"; "V I P" -> "VIP"; "Kelas 1 , 2" -> "Kelas 1, 2"."""
    s = re.sub(r"(?i)\bhigh\s*care\s*unit\b", "HCU", t)
    s = re.sub(r"(?i)\b(?:v\s*v\s*i\s*p|w\s*ip|vwip|wvip)\b", "VVIP", s)
    s = re.sub(r"(?i)\bv\s*i\s*p\b", "VIP", s)
    s = re.sub(r"(?i)^(\W*(?:kelas|klas|kls)\.?\s*)[(\[{]\s*([^()\[\]{}]*?)\s*[)\]}]\s*$", r"\1\2", s)
    return re.sub(r"\s+([,/])", r"\1", s)


TAMBAHAN_KELAS = re.compile(r"(?i)\s*(?:\([^()]*\b(?:tempat tidur|tt|bed|orang|pasien|biasa|menengah|utama|standar\w*|deluxe|ac)\b[^()]*\)|\b(?:suite(?:\s*room)?|biasa|menengah|deluxe|standard?|junior|superior|executive|eksekutif)\b)\s*$")


def inti_kelas(t):
    """"VVIP SUITE ROOM" -> ("VVIP", "SUITE ROOM"); "VIP A (Biasa)" -> ("VIP A", "Biasa"); "Kls I-A (1 tempat tidur)" -> (..., "1 tempat tidur")."""
    s, tambah = t, []
    while True:
        m = TAMBAHAN_KELAS.search(s)
        if not m or not re.search(r"(?i)\b(?:kelas|klas|kls|vv?ip|utama|i{1,3})\b", s[:m.start()]):
            return s.strip(), " ".join(tambah)
        tambah.insert(0, m.group(0).strip(" ()"))
        s = s[:m.start()]


_K = r"(?:VVIP|VIP(?:\s+Utama)?|Utama|I{1,3}|Poli(?:klinik)?|ICU|ICCU|HCU|NICU|PICU|IGD|Isolasi|Rawat\s+Jalan)"
EKOR_KELAS = re.compile(rf"^(?P<n>.{{3,}}?[A-Za-z)])[\s,]+(?:(?:kelas|kls|klas)\.?\s*)?(?P<k>(?:VVIP|VIP(?:\s+Utama)?|Utama|I{{1,3}})(?:\s*(?:,|/|&|-|\bdan\b|\band\b)\s*(?:(?:kelas|kls|klas)\.?\s*)?{_K})+)\s*$", re.I)
DALAM_KELAS = re.compile(r"(?i)[\s\-–(]*\b(?:kelas|kls|klas)\.?\s*(VVIP|VIP|Utama|III|II|I|[123])\b(?!\s*[-/&,]\s*(?:I|V|\d))\)?")
# "klas I" pada tindakan gigi adalah klasifikasi kavitas/impaksi, bukan kelas kamar
KELAS_GIGI = re.compile(r"(?i)odont|[tn]ambal|komposit|karies|caries|kavitas|\bgic?\b|glass|inlay|onlay|maloklusi|impak|amalgam|ortodon|angle|fissur|gigi|\bLC\b")


def kelas_di_nama(nama):
    """Kelas kamar yang tertulis di nama layanan -> (nama tanpa kelas, label kelas) | None."""
    if re.search(r"(?i)\bkelasi\b", nama):           # kelasi besi
        return None
    m = EKOR_KELAS.match(nama)
    # "Tk I & II", "Grade I - II", "Diploma I, II, III" bukan kelas: ekor harus memuat kata kelas atau VIP/poliklinik/ICU
    if m and re.search(r"(?i)vip|poli|icu|hcu|igd|isolasi|utama|rawat|kelas|kls|klas", nama[len(m.group("n")):]):
        k = [x for x in re.split(r"(?i)\s*(?:,|/|&|-|\bdan\b|\band\b)\s*(?:(?:kelas|kls|klas)\.?\s*)?", m.group("k")) if x]
        return m.group("n").strip(" ,-"), "-".join(x.upper() if re.fullmatch(r"(?i)[ivp]+|n?h?p?i?c+u|igd", x) else x.title() for x in k)
    if KELAS_GIGI.search(nama):
        return None
    m = DALAM_KELAS.search(nama)
    if m and len(DALAM_KELAS.findall(nama)) == 1:
        n = re.sub(r"\s+", " ", nama[:m.start()] + " " + nama[m.end():]).strip(" ,-")
        if len(re.sub(r"[^A-Za-z]", "", n)) >= 3:
            return n, label_kelas(m.group(1))
    return None


def hanya_kelas(t):
    """'a) Kelas III', 'VIP', 'Kls I, VIP' -> True; 'III' telanjang juga (kolom kelas)."""
    s = bersih_nama(rapi_kelas(inti_kelas(t)[0]))
    s = re.sub(r"(?i)^((?:(?:kelas|kls|klas)\.?\s*)?(?:vv?ip|utama|i{1,3}|[123]))\s*[-.]\s*[A-D]$", r"\1", s)            # "Kls I-B"
    return bool(KELAS.match(s)) and bool(re.search(r"(?i)kelas|klas|kls|vip|utama|iii|ii|\bi\b|pav|icu|iccu|hcu|isolasi|teladan|peristi|perinat|[123]", s))


def judul_kelas(t):
    """Judul yang isinya hanya kelas. "14. RUANG PERINATOLOGI" adalah judul unit, bukan kelas."""
    return hanya_kelas(t) and (bool(re.search(r"(?i)kelas|klas|kls|vip|utama", t)) or not re.search(r"(?i)\bruang(?:an)?\b", t))


SUB_KELAS = re.compile(r"(?i)^\W*(?:(?:kelas|kls|klas)\.?\s*)?(?:vv?ip|utama|i{1,3}|[123])\s*[-. ]?\s*([A-D])\b\W*(?:\(.*\))?\W*$")


# sisa kepala kolom kelas yang terbaca sebagai satu baris ("VIP Utama I II m")
DERET_KELAS = re.compile(r"(?i)^\W*(?:(?:kelas(?:\s+perawatan)?|klas|kls|non|vv?ip|utama|i{1,3}|[1lm|]{1,3}|icu|hcu|iccu|nicu|picu|pavil\w*|tarif|no|super|perina\w*)\b[\s/,.]*){2,}$")


def sub_kelas(t):
    """"VVIP A" -> "A"; "Kls I-B (2 tempat tidur)" -> "B"; selain itu ""."""
    a, b = inti_kelas(t or "")
    m = SUB_KELAS.match(rapi_kelas(a))
    return " ".join(x for x in (m.group(1).upper() if m else "", b) if x)


def label_kelas(t):
    s = bersih_nama(rapi_kelas(inti_kelas(t)[0]))
    s = re.sub(r"(?i)^((?:(?:kelas|kls|klas)\.?\s*)?(?:vv?ip|utama|i{1,3}|[123]))\s*[-. ]?\s*[A-D]$", r"\1", s)      # "VIP A", "Kls I-B": A/B menjadi varian
    k = std_kelas(s)
    if re.search(r"(?i)[a-z]\s*(?:-|,|/|&|\bdan\b)\s*(?:v|i|kelas|kls)", s):          # "VIP-VVIP", "Kelas I-III"
        k = kelas_dari("Kelas " + re.sub(r"(?i)\b(?:kelas|kls|klas)\b\.?", " ", s)) or k
    if re.fullmatch(r"(?i)non\s*-?\s*kelas", s):
        return "Non-kelas"
    if re.fullmatch(r"(?i)(?:ruang\w*\s*)?perinat\w*", s):
        return "Perinatologi"
    if re.fullmatch(r"(?i)peristi|isolasi", s):
        return s.title()
    if k == s.strip() or not k:
        k2 = kelas_dari(s if re.search(r"(?i)kelas|klas|kls", s) else "Kelas " + s)
        k = k2 or s
    return k


def muat_kepala(p=os.path.join(HERE, "..", "config", "kepala_manual_ocr.csv")):
    """Judul kolom yang dibaca langsung dari gambar: {awalan file: [(hal awal, hal akhir, n kolom, pola judul kiri, [[judul
    bertingkat]], (y awal, y akhir) | None)]}. Judul "=Nama" berarti kolom itu sebuah layanan (tabel kelas x layanan: barisnya
    kelas; "{baris}" diganti nama baris, kelasnya dari judul di atasnya). y: berlaku hanya untuk baris di rentang tinggi itu."""
    import csv
    out = {}
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8"), delimiter=";"):
            out.setdefault(r["file"], []).append((int(r["hal_awal"]), int(r["hal_akhir"]), int(r["n_kolom"]), r["kiri"],
                                                  [[x.strip() for x in k.split(">")] for k in r["label"].split("|")],
                                                  (float(r["y_awal"] or 0), float(r["y_akhir"] or 1e9)) if r["y_awal"] or r["y_akhir"] else None))
    return out


def arti_manual(path):
    if path[0].startswith("!"):             # "!TARIF BIASA": kolom tanpa kelas walau judul kelas di atasnya ("PAVILIUN") belum tertutup
        return dict(arti([path[0][1:]]), kelas="Non-kelas")
    if path[0].startswith("="):
        return dict(arti(["TARIF"]), layanan=path[0][1:].strip(), teks=path[0][1:].strip())
    return arti(path)


def komponen_tersembunyi(A, baris):
    """Kolom berlabel lain ("CITO") yang ternyata komponen: jumlah komponen + kolom itu = total pada >= 60% baris."""
    tot = [j for j, a in enumerate(A) if a["total"] and not a["varian"]]
    for j, a in enumerate(A):
        if not (a["total"] and a["varian"]):
            continue
        t = [k for k in tot if A[k]["kelas"] == a["kelas"]]
        kom = [k for k, x in enumerate(A) if not x["total"] and x["kelas"] in ("", a["kelas"])]
        if len(t) != 1 or not kom:
            continue
        R = [b["harga"] for b in baris if b["jenis"] == "data" and str(j) in b["harga"] and str(t[0]) in b["harga"]]
        ok = sum(dekat(sum(h[str(k)]["v"] for k in kom if str(k) in h) + h[str(j)]["v"], h[str(t[0])]["v"]) for h in R)
        if R and ok >= 0.6 * len(R):
            A = [dict(x, total=False, komponen=x["varian"].lower(), varian="") if k == j else x for k, x in enumerate(A)]
    return A


class Kepala:
    """Ingatan judul kolom antar-tabel satu dokumen."""

    def __init__(self, manual=()):
        self.ingat = []          # [(pusat relatif kolom, [arti], jumlah kolom, halaman)]
        self.manual = manual

    def cari(self, t, hal):
        L = max(t["x1"] - t["x0"], 1)
        pusat = [((a + b) / 2 - t["x0"]) / L for a, b in t["kh"]]
        for a, b, n, pola, lab, yy in self.manual:
            if yy is None and a <= hal <= b and n == len(pusat) and (not pola or re.search(pola, " ".join(t.get("kiri", [])))):
                A = [arti_manual(x) for x in lab]
                self.ingat.append((pusat, A, n, hal))
                return A, "judul dibaca manual"
        sendiri = [arti(k) if k else None for k in t["kepala"]]
        ada = [a is not None and (a["kelas"] or a["komponen"] or a["varian"] or a["total"]) for a in sendiri]
        if all(ada) and ada:
            # kelas yang hilang di sebagian kolom (judul kelompok tak terbaca) diisi dari tabel sebelumnya yang susunannya sama
            if any(a["kelas"] for a in sendiri) and not all(a["kelas"] for a in sendiri):
                for p, A, n, h in reversed(self.ingat[-8:]):
                    if n == len(pusat) and max(abs(a - b) for a, b in zip(p, pusat)) < 0.03 and all(
                            x["total"] == y["total"] and x["komponen_std"] == y["komponen_std"] and x["kelas"] in ("", y["kelas"])
                            for x, y in zip(sendiri, A)):
                        sendiri = [dict(x, kelas=x["kelas"] or y["kelas"]) for x, y in zip(sendiri, A)]
                        break
            self.ingat.append((pusat, sendiri, len(pusat), hal))
            return sendiri, "judul sendiri"
        # cocokkan tiap kolom ke judul sebelumnya menurut letak relatif
        for p, A, n, h in reversed(self.ingat[-12:]):
            if hal - h > 12 and n != len(pusat):
                continue
            out, pakai = [], set()
            for i, c in enumerate(pusat):
                if ada and ada[i]:
                    out.append(sendiri[i])
                    continue
                j = min(range(len(p)), key=lambda j: abs(p[j] - c))
                if abs(p[j] - c) > 0.05 or j in pakai:
                    out = None
                    break
                pakai.add(j)
                out.append(A[j])
            if out:
                if any(ada):
                    self.ingat.append((pusat, out, len(pusat), hal))
                return out, "judul tabel sebelumnya"
        for p, A, n, h in reversed(self.ingat[-4:]):
            if n == len(pusat) and hal - h <= 3 and max(abs(a - b) for a, b in zip(p, pusat)) < 0.12:
                return A, "judul tabel sebelumnya"
        if any(ada):
            return [a or arti([]) for a in sendiri], "judul sebagian"
        return None, "tanpa judul"


def arti_baris(manual, hal, y, n):
    """Judul kolom manual yang hanya berlaku di rentang tinggi tertentu (tabel yang judul kolomnya berganti di tengah)."""
    for a, b, m, _, lab, yy in manual:
        if yy is not None and a <= hal <= b and m == n and yy[0] <= y < yy[1]:
            return [arti_manual(x) for x in lab]
    return None


def dekat(a, b):
    return abs(a - b) <= max(2, 0.002 * max(a, b))


def arti_hitungan(baris, nk):
    """Tanpa judul: kolom terakhir = jumlah kolom sebelumnya pada >= 70% baris -> komponen + total. Selain itu None."""
    R = [[b["harga"][str(j)]["v"] for j in range(nk)] for b in baris if b["jenis"] == "data" and len(b["harga"]) == nk]
    if nk == 1:
        return [arti(["TARIF"])]
    if len(R) >= 2 and nk >= 3 and sum(dekat(sum(r[:-1]), r[-1]) for r in R) >= 0.7 * len(R):
        return [dict(arti([]), total=False, komponen=f"komponen {j + 1}", komponen_std="") for j in range(nk - 1)] + [arti(["TOTAL"])]
    if len(R) >= 2 and nk >= 3 and sum(dekat(sum(r[1:]), r[0]) for r in R) >= 0.7 * len(R):
        return [arti(["TOTAL"])] + [dict(arti([]), total=False, komponen=f"komponen {j + 1}", komponen_std="") for j in range(nk - 1)]
    return None


MANUAL = os.path.join(HERE, "..", "config", "koreksi_manual_ocr.csv")


def muat_abaikan(p=os.path.join(HERE, "..", "config", "abaikan_judul_ocr.csv")):
    """Daerah halaman yang tulisannya bukan judul tarif (cap, paraf, tanda tangan): {awalan file: [(hal awal, hal akhir, y awal, y akhir)]}."""
    import csv
    out = {}
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8"), delimiter=";"):
            out.setdefault(r["file"], []).append((int(r["hal_awal"]), int(r["hal_akhir"]), float(r["y_awal"]), float(r["y_akhir"])))
    return out


def muat_manual(p=MANUAL):
    """Koreksi hasil membaca gambar scan langsung: {(awalan file, halaman): [dict(y, nama, harga=[...], kelas, buang)]}."""
    import csv
    out = {}
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding="utf-8")):
            out.setdefault((r["file"], int(r["halaman"])), []).append(
                dict(y=float(r["y"]), nama=r["nama"], kelas=r.get("kelas", ""), buang=r.get("buang", "") == "1", judul=r.get("buang", "") in ("judul", "bab"), bab=r.get("buang", "") == "bab", sisip=r.get("buang", "") == "baris", isi=r.get("buang", "") == "isi",
                     harga=[x for x in r.get("harga", "").split(";")] if r.get("harga") else []))
    return out


def terapkan_manual(d, koreksi):
    """Pasangkan tiap koreksi ke baris terdekat (tinggi baris, toleransi 5 pt) dan ganti nama/harganya."""
    semua = [(g, b) for g in d["bagian"] for b in g["baris"]]
    for k in [k for k in koreksi if k["judul"]]:        # judul yang tidak terbaca mesin disisipkan di tinggi y
        # "bab": judul bab di atas tabel (setingkat judul bebas) walau letaknya di dalam kotak tabel yang terbaca
        g = next((g for g in d["bagian"] if g["jenis"] == "tabel" and g["y0"] - 3 <= k["y"] <= g["y1"] + 3), None) if not k["bab"] else None
        if g is None:
            g = next((g for g in d["bagian"] if g["jenis"] == "bebas"), None)
            if g is None:
                g = dict(jenis="bebas", y0=k["y"], baris=[])
                d["bagian"].append(g)
        g["baris"].append(dict(jenis="judul", y0=k["y"], y1=k["y"] + 8, x0=0, x1=0, no=k["kelas"], nama=[k["nama"]], induk=[], ket=[], tanda=["manual"], nama_i=[], nama_st="manual", nama_skor=100, harga={}))
        g["baris"].sort(key=lambda b: b["y0"])
        g["y0"] = min(g["y0"], k["y"])
    for k in [k for k in koreksi if k.get("sisip")]:    # butir yang sel harganya menyatu dengan butir di atasnya: baris sendiri dengan harga yang sama
        g = next((g for g in d["bagian"] if g["jenis"] == "tabel" and g["y0"] - 3 <= k["y"] <= g["y1"] + 3), None)
        if g is None:
            k["lepas"] = True
            continue
        H = {str(j): dict(i=-99, x0=0, x1=0, yc=k["y"], m=None, l=None, s=None, calon=None, v=int(t), t=t, st="manual") for j, t in enumerate(k["harga"]) if t.strip()}
        g["baris"].append(dict(jenis="data", y0=k["y"], y1=k["y"] + 8, no=k["kelas"], nama=[k["nama"]], induk=[], ket=[], tanda=["manual"], nama_i=[], nama_st="manual", nama_skor=100, harga=H, kode="", satuan=""))
        g["baris"].sort(key=lambda b: b["y0"])
    lagi = []
    for k in koreksi:
        if k["judul"] or k.get("sisip") or k.get("isi"):
            continue
        if not semua:
            break
        # koreksi nama/harga untuk baris berharga: baris judul di tinggi yang sama tidak boleh menyerobot
        dkt = [gb for gb in semua if abs(gb[1]["y0"] - k["y"]) <= 5]
        if not k["buang"] and any(gb[1]["jenis"] == "data" for gb in dkt):
            dkt = [gb for gb in dkt if gb[1]["jenis"] == "data"]
        g, b = min(dkt or semua, key=lambda gb: (abs(gb[1]["y0"] - k["y"]), gb[1]["jenis"] != "data"))
        if abs(b["y0"] - k["y"]) > 5:
            k["lepas"] = True
            continue
        if k["buang"]:
            b["jenis"], b["nama"], b["harga"], b["induk"] = "judul", [], {}, []
            continue
        if k["nama"].startswith("="):           # "=Nama": nama berdiri sendiri, tidak ditempeli judul di atasnya
            k["nama"], b["utuh"] = k["nama"][1:].strip(), True
        if k["nama"]:
            if b["jenis"] == "judul" and re.search(r"[A-Za-z]{3}", b.get("no") or "") and not re.fullmatch(r"\W*[IVXivx]+\W*", b["no"]):
                b["no"] = ""                    # bagian judul yang terpotong garis kolom nomor sudah tercakup di koreksinya
            if b["jenis"] == "data" and b.get("no") and re.match(r"\s*(?:\d{1,3}|[A-Za-z])\s*[.)]\s", k["nama"]):
                b["no"] = ""                    # koreksinya memuat nomornya sendiri (sel nomornya salah baca)
            b["nama"], b["induk"], b["nama_st"], b["nama_skor"] = [k["nama"]], [], "manual", 100
            for g2, b2 in semua:
                if g2["jenis"] == "bebas" and b2 is not b and b2["jenis"] == "judul" and abs(b2["y0"] - k["y"]) < 9 and huruf(" ".join(b2["nama"])) and (
                        huruf(" ".join(b2["nama"])) in huruf(k["nama"]) or huruf(k["nama"]) in huruf(" ".join(b2["nama"]))):
                    b2["jenis"] = "catatan"
        if k["kelas"] and b["jenis"] == "judul":
            b["no"] = k["kelas"]                # pada judul, kolom kelas berisi nomornya
        elif k["kelas"]:
            # "VIP;VVIP": satu harga untuk beberapa kelas yang garis barisnya tidak terbaca -> satu baris per kelas
            K = [x.strip() for x in k["kelas"].split(";")]
            b["kelas"] = K[0]
            b["kelas_manual"] = True
            lagi += [(g, dict(b, kelas=x, y0=b["y0"] + 0.1 * i, y1=b["y1"] + 0.1 * i), k) for i, x in enumerate(K[1:], 1)]
        if k["harga"]:
            H = {}
            for j, t in enumerate(k["harga"]):
                ragu = t.endswith("?")
                t = t.rstrip("?").strip()
                if not t:
                    continue
                lama = b.get("harga", {}).get(str(j), {})
                H[str(j)] = {**dict(i=-99, x0=0, x1=0, yc=b["y0"], m=None, l=None, s=None, calon=None), **lama, "v": int(t), "t": t, "st": "manual_ragu" if ragu else "manual"}
            b["harga"], b["jenis"] = H, "data"
            for x in ("kode", "satuan"):
                b.setdefault(x, "")
    for g, b, k in lagi:
        asal = next(x for x in g["baris"] if x["y0"] <= b["y0"] and x.get("kelas_manual") and b["y0"] - x["y0"] < 1)
        g["baris"].insert(g["baris"].index(asal) + 1, dict(b, nama=list(asal["nama"]), induk=list(asal.get("induk") or []), nama_st=asal.get("nama_st"), nama_skor=asal.get("nama_skor"),
                                                          jenis=asal["jenis"], harga={j: dict(h) for j, h in asal["harga"].items()}))
    if lagi:
        for g in d["bagian"]:
            g["baris"].sort(key=lambda b: b["y0"])


def tabel_kelas(g):
    k = [x for x in g.get("kiri", []) if not re.fullmatch(r"(?i)\W*(no|nomor)\W*", x)]
    return bool(k) and bool(re.fullmatch(r"(?i)\W*(kelas|klas|kls)(\s+(perawatan|ruangan?|rawat(an)?))?\W*", k[0])) and not any(
        re.search(r"(?i)jenis|uraian|pelayanan|tindakan|pemeriksaan", x) for x in k)


def tabel_tujuan(g):
    return any(re.match(r"(?i)^\W*(?:daerah|kota|tempat|wilayah)?\s*(?:tujuan|jurusan|rute|trayek|wilayah layanan)\b", x) for x in g.get("kiri", []))


def bukan_judul_bebas(b, d):
    """Teks di luar tabel yang bukan judul: coretan paraf, stempel, nomor halaman, blok tanda tangan."""
    t = " ".join(b.get("induk", []) + b.get("nama", [])).strip()
    h = re.sub(r"[^A-Za-z]", "", t)
    if b["jenis"] == "data" and b.get("harga"):
        return False
    bawah = b["y0"] > 0.86 * d["t"]
    kata = [w for w in re.findall(r"[A-Za-z]{3,}", t) if re.search(r"(?i)[aeiou]", w)]
    return len(h) < 4 or not kata or (bawah and len(h) < 14) or (b.get("nama_skor", 100) and b.get("nama_skor", 100) < 70) or bool(
        re.match(r"(?i)^\W*(bupati|walikota|wali kota|gubernur|sekretaris|ditetapkan|diundangkan|ttd|dto|cap\b|salinan|paraf|kepala bagian|kabag|nip|pembina|dipindai)", t))


KALIMAT = re.compile(r"(?i)\b(dihitung|dikenakan|dibebankan|ditambah\w*|di\s?sesuaikan|diseuaikan|berlaku|tersebut|dapat|apabila|jika|maka|harus|wajib|dibayar\w*|dipungut|"
                     r"ditetapkan|menetapkan|digunakan|dilaksanakan|diserahkan|dilakukan oleh|sudah termasuk|dibulatkan|ditanggung|diberikan|berdasarkan|terdiri|meliputi|sebesar|ketentuan|dimaksud|sebagaimana|sesuai dengan|dikarenakan|merupakan)\b")
LABEL_HAL = re.compile(r"(?i)^\W*(?:(?:page|halaman|hal)\b)?\W*\d{1,3}\W*$")
CATATAN = re.compile(r"(?i)^\W*(?:catatan|keterangan|ket|nb|note|n\.b)\b\W*")
BERIKUT = re.compile(r"(?i)\W*(?:adalah\s*)?(?:sebagai\s*)?(?:berikut)?\W*$")


def judul_rapi(t):
    """"Rincian besaran tarif layanan ambulance adalah sebagai berikut:" -> "Layanan ambulance"."""
    if not re.search(r"(?i)\b(adalah|sebagai\s*berikut|sebagai)\W*(berikut)?\W*$", t) and not re.match(r"(?i)^\W*(?:[\dA-Za-z]{1,3}[.)]\s*)?(rincian\s+)?besaran\s+tarif", t):
        return t
    m = re.match(r"^\s*(?:\(?(?:\d{1,3}|[A-Za-z]|[IVXivx]{1,5})\s*[.)]\s*|\d{1,2}(?:\.\d{1,2})+\.?\s*)?", t)
    u = re.sub(r"(?i)\s*(?:,\s*dengan\s+besaran)?\s*(?:adalah)?\s*(?:sebagai)?\s*(?:berikut)?\W*$", "", t[m.end():])
    u = re.sub(r"(?i)^(?:rincian\s+)?(?:besaran\s+)?(?:tarif\s+)?(?:untuk\s+)?", "", u).strip()
    return t[:m.end()] + (u[:1].upper() + u[1:] if u else t[m.end():])


EKOR_NAMA = re.compile(r"(?i)^\W*(?:unilateral|bilateral|sedang|kecil|besar|ringan|berat|khusus|dengan|tanpa|dan|atau|per|pada|untuk|oleh|di|ke|dari|yang)\b")
GANTUNG = re.compile(r"(?i)(?:\b(?:dengan|dan|atau|untuk|pada|per|oleh|di|ke|dari|yang|tanpa)|[/&,+-])\s*$")


def urutkan_halaman(file, halaman, p=os.path.join(HERE, "..", "config", "halaman_tertukar_ocr.csv")):
    """Halaman yang tertukar urutannya di PDF (nomor halaman tercetak terbalik) dikembalikan ke urutan bacanya; nomor halaman PDF tetap."""
    import csv
    T = {}
    for r in csv.DictReader(open(p, encoding="utf-8"), delimiter=";") if os.path.exists(p) else []:
        if r["file"] == file.split("_")[0]:
            T[int(r["hal_a"])], T[int(r["hal_b"])] = int(r["hal_b"]), int(r["hal_a"])
    return sorted(halaman, key=lambda d: T.get(d["hal"], d["hal"]))


def betulkan_nomor(halaman):
    """Sel nomor yang salah baca di tengah daftar berurutan: "7, B, 9" -> 8; "38, 19, 40" -> 39; "8 9" di dua baris berurutan -> 8 lalu 9.
    Hanya bila nomor di sebelum dan sesudahnya berurutan dan mengapit nomor yang hilang."""
    def angka(x):
        x = re.sub(r"[\s.,:;)(]+", "", str(x or ""))
        return int(x) if re.fullmatch(r"\d{1,3}", x) else None
    B = [(d["hal"], b) for d in halaman for g in d["bagian"] if g["jenis"] == "tabel" and g["kh"] for b in sorted(g["baris"], key=lambda b: b["y0"]) if str(b.get("no") or "").strip()]
    B = [b for _, b in B]
    asli = [str(b["no"]) for b in B]
    for i in range(len(B) - 1):                     # satu sel nomor terbaca untuk tepat dua baris
        m = re.fullmatch(r"\s*(\d{1,3})\s+(\d{1,3})\s*", asli[i])
        if m and asli[i] == asli[i + 1] and asli[i] not in asli[max(0, i - 1):i] + asli[i + 2:i + 3] and int(m.group(2)) == int(m.group(1)) + 1:
            B[i]["no"], B[i + 1]["no"] = m.group(1), m.group(2)
    for a, b, c in zip(B, B[1:], B[2:]):
        x, y, n = angka(a["no"]), angka(c["no"]), angka(b["no"])
        if x is not None and y == x + 2 and n not in (x, x + 1, y):
            b["no"] = str(x + 1)
    N = [angka(b["no"]) for b in B]
    for i in range(2, len(B)):                      # dua atau lebih nomor salah berturut-turut, atau nomor terakhir di kaki halaman
        h = (N[i - 1] or 0) + 1
        if N[i - 1] is None or N[i - 2] != h - 2 or N[i] in (h, h - 1) or h in N[i + 1:i + 3] or asli[i] in (asli[i - 1], *asli[i + 1:i + 2]):
            continue
        depan = sum(N[j] is not None and N[j] - j == h - i for j in range(i + 1, min(i + 5, len(B))))
        mirip = N[i] is not None and len(str(N[i])) == len(str(h)) > 1 and sum(x == y for x, y in zip(str(N[i]), str(h))) == len(str(h)) - 1
        if depan >= 3 or (mirip and N[i] in N[max(0, i - 12):i]):
            N[i], B[i]["no"] = h, str(h)


def sambung_halaman(halaman):
    """Nama yang terpotong pergantian halaman: "12 | Secunder Hecting | 137.500" di kaki halaman lalu "Sedang" tanpa nomor dan tanpa
    harga di baris teratas halaman berikutnya -> ekor nama baris itu, bukan judul."""
    akhir = None
    for i, d in enumerate(halaman):
        for g in d["bagian"]:                       # baris yang melipat di halaman yang sama: "( Stroke, CP, ... )", "atas Penuh" di bawah baris berharga
            X = [b for b in sorted(g["baris"], key=lambda b: b["y0"]) if b.get("nama") or b.get("induk") or b.get("harga")] if g["jenis"] == "tabel" else []
            for a, b in zip(X, X[1:]):
                t = " ".join((b.get("induk") or []) + b.get("nama", [])).strip()
                if (a["jenis"] == "data" and b["jenis"] == "judul" and a.get("nama") and t and not b.get("no") and "manual" not in b.get("tanda", []) and b.get("nama_st") != "manual" and a.get("nama_st") != "manual"
                        and len(huruf(t)) >= 4 and not satu(t) and (t[0] == "(" or not pecahan(bersih_nama(t))) and not hanya_kelas(t) and not re.match(r"(?i)\W*(?:ket(?:erangan)?|catatan|nb|jumlah|total)\b", t) and not KELOMPOK.search(a["nama"][-1])
                        and (t[0] == "(" or (t[0].islower() and re.sub(r"^\W*[A-Za-z0-9]{1,2}\s*[.)]\s*", "", a["nama"][-1]).strip()[:1].isupper()))):
                    a["nama"] = a["nama"][:-1] + [f"{a['nama'][-1]} {t}"]
                    b["nama"], b["induk"] = [], []
        T = sorted([g for g in d["bagian"] if g["jenis"] == "tabel" and g["kh"]], key=lambda g: g["y0"])
        B = sorted(T[0]["baris"], key=lambda b: b["y0"]) if T else []
        if B and akhir and akhir[0] == i - 1 and abs(d["hal"] - halaman[i - 1]["hal"]) <= 2 and B[0]["jenis"] == "judul" and not B[0].get("no") and "manual" not in B[0].get("tanda", []) and B[0].get("nama_st") != "manual":
            a, b = akhir[1], B[0]
            t, ta = " ".join((b.get("induk") or []) + b["nama"]).strip(), " ".join(a["nama"]).strip()
            angka = lambda x: int(re.sub(r"\D", "", str(x.get("no") or "")) or 0)  # noqa: E731
            kurung = t.count(")") > t.count("(") or ta.count("(") > ta.count(")")
            urutan = not T[0].get("kiri") and len(B) > 1 and angka(a) and angka(B[1]) == angka(a) + 1 and bool(EKOR_NAMA.match(t) or GANTUNG.search(ta))
            if t and huruf(t) and not satu(t) and (kurung or t[0] == "(" or ((urutan or t[0].islower()) and (not besar(t) or besar(ta)) and not hanya_kelas(t))):
                a["nama"] = a["nama"][:-1] + [f"{a['nama'][-1]} {t}"] if a["nama"] else [t]
                b["nama"], b["induk"] = [], []
        D = sorted([(b["y0"], b) for g in T for b in g["baris"] if (b["jenis"] == "data" and b.get("harga")) or (b["jenis"] == "judul" and huruf(" ".join(b["nama"])) and not paraf(" ".join(b["nama"] + b.get("ket", []))))], key=lambda x: x[0])
        akhir = (i, D[-1][1]) if D and D[-1][1]["jenis"] == "data" else None


def rapikan_bebas(d):
    """Teks di luar tabel: baris yang melipat digabung menjadi satu judul; label halaman, catatan kaki, dan kalimat ketentuan
    dikeluarkan dari daftar judul (jenis 'catatan')."""
    batas_tabel = sorted(g["y0"] for g in d["bagian"] if g["jenis"] == "tabel")
    for g in d["bagian"]:
        if g["jenis"] != "bebas":
            continue
        J = sorted([b for b in g["baris"] if b["jenis"] == "judul" and not b.get("isi_tabel")], key=lambda b: b["y0"])
        tangan_ = [b for b in J if "manual" in (b.get("tanda") or [])]
        for b in J:                                 # baris mesin di tinggi yang sama dengan judul sisipan tangan: sudah terwakili
            if b not in tangan_ and any(abs(b["y0"] - m["y0"]) < 6 for m in tangan_):
                b["jenis"] = "catatan"
        J = [b for b in J if b["jenis"] == "judul"]
        if not J:
            continue
        kanan = max(b.get("x1", 0) for b in J)
        par = []
        for b in J:
            t = " ".join(b.get("induk", []) + b["nama"]).strip()
            if par and b not in tangan_ and par[-1]["b"][0] not in tangan_:
                a = par[-1]
                h = b["y1"] - b["y0"]
                if (b["y0"] - a["y1"] < 0.75 * h and a["x1"] > 0.82 * kanan and not kepala_kolom(a["t"]) and not re.fullmatch(r"[\sIVXivxl0-9().|,]*", a["t"]) and not satu(t, judul=True) and not CATATAN.match(t) and not hanya_kelas(t) and len(a["t"]) < 400
                        and not any(a["y1"] - 3 < y < b["y0"] + 3 for y in batas_tabel) and besar(a["t"]) == besar(t)):
                    a.update(t=a["t"] + " " + t, y1=b["y1"], x1=b.get("x1", 0), b=a["b"] + [b])
                    continue
            par.append(dict(t=t, y0=b["y0"], y1=b["y1"], x1=b.get("x1", 0), b=[b]))
        catat, sebelum, huruf_catat = False, -1e9, False
        for a in par:
            if any(sebelum < y <= a["y0"] for y in batas_tabel):
                catat = False                       # tabel baru mengakhiri catatan
            sebelum = a["y0"]
            t = a["t"]
            berikut = bool(re.search(r"(?i)sebagai\s*berikut\W*$", t))
            tangan = "manual" in (a["b"][0].get("tanda") or [])          # judul yang disisipkan dari gambar selalu judul
            if tangan:
                catat = False
            elif CATATAN.match(t):
                catat, huruf_catat = True, False
            elif catat and re.match(r"^\s*[a-z]\s*[.)]\s*\S", t):
                huruf_catat = True
            elif catat and huruf_catat and re.match(r"^\s*\d{1,2}\s*[.)]\s*[A-Z]", t) and len(t.split()) <= 8 and not KALIMAT.search(t) and not re.search(r"[.;,]\s*$", t):
                catat = False                       # catatan berbutir a., b.; "2. Surat Keterangan" sesudahnya judul berikutnya
            elif catat and (besar(t) or (re.match(r"^\s*[IVX]{1,5}\s*\.\s*(?:\d{1,2}\s*\.?\s*)?[A-Z][a-z]", t) and len(t) < 90 and not re.search(r"[.;]\s*$", t)) or re.match(r"^\s*(?:\d{1,2}\.){1,3}\d{0,2}\s*(?i:tarif|pelayanan|tindakan)", t) or berikut) and not KALIMAT.search(t):
                catat = False
            # "2). Tarif konsul dokter ahli ... berdasarkan kelas perawatan": judul bernomor walau memuat kata ketentuan
            bernomor = bool(satu(t, judul=True)) and bool(re.match(r"(?i)^\W*(?:tarif|biaya|jasa|pelayanan|tindakan|pemeriksaan)\b", satu(t, judul=True)[2])) and len(t) < 140 and not re.search(r"[.;]\s*$", t)
            if bernomor and not catat:
                b = a["b"][0]
                b["nama"], b["induk"], b["y1"] = [judul_rapi(t)], [], a["y1"]
                for x in a["b"][1:]:
                    x["jenis"] = "catatan"
                continue
            buang = not tangan and (LABEL_HAL.match(t) or catat or (KALIMAT.search(t) and not berikut and not (besar(t) and len(t) < 90)) or (len(t) > 170 and not berikut) or (
                not besar(t) and len(t.split()) > 8 and bool(re.search(r"[.;]\W*$", t)) and not berikut))
            for b in a["b"][1:] if not buang else a["b"]:
                b["jenis"] = "catatan"
            if not buang:
                b = a["b"][0]
                b["nama"], b["induk"], b["y1"] = [judul_rapi(t)], [], a["y1"]


def ikut_tabel(d):
    """Baris berharga di luar tabel yang harganya persis segaris dengan kolom harga tabel di dekatnya (garis baris pertama atau
    terakhir halaman tidak terbaca): dipindahkan menjadi baris tabel itu, harganya dipasangkan ke kolomnya."""
    TB = [g for g in d["bagian"] if g["jenis"] == "tabel" and g["kh"]]
    if not TB:
        return
    for g in d["bagian"]:
        if g["jenis"] != "bebas":
            continue
        # baris judul yang di tabel hanya terbaca nomornya ("B"), namanya ("RADIODIAGNOSTIK KONTRAS") di luar tabel
        for b in [b for b in g["baris"] if b["jenis"] == "judul" and len(huruf(" ".join(b["nama"]))) >= 4 and "manual" not in b.get("tanda", [])]:
            j = next((x for t in TB for x in t["baris"] if x["jenis"] == "judul" and x.get("no") and not huruf(" ".join((x.get("induk") or []) + x["nama"])) and abs(x["y0"] - b["y0"]) < 6), None)
            if j:
                j["nama"] = b["nama"]
                g["baris"].remove(b)
        # "7. Baby Massage" tepat di atas tabel yang baris pertamanya bernomor 8: baris teratas yang garis atasnya tidak tercetak
        for b in [b for b in g["baris"] if b["jenis"] == "judul" and b["nama"] and "manual" not in b.get("tanda", [])]:
            s = satu(" ".join(b["nama"]))
            t = min(TB, key=lambda t: abs(t["y0"] - b["y1"]))
            a = t["baris"][0] if t["baris"] else None
            if s and a and s[0].strip(")") == "1" and 0 < t["y0"] - b["y0"] < 30 and not t.get("kiri") and re.sub(r"\D", "", str(a.get("no") or "")) == str(s[1] + 1):
                g["baris"].remove(b)
                t["baris"].insert(0, dict(b, no=f"{s[1]}.", nama=[s[2]], ket=b.get("ket") or []))
        sisa = []
        for b in sorted(g["baris"], key=lambda b: b["y0"]):
            pilih = None
            if b["jenis"] == "data" and b.get("harga"):
                for t in TB:
                    if not (t["y0"] - 70 < b["y0"] < t["y1"] + 70):
                        continue
                    peta = {}
                    for h in b["harga"].values():
                        xc = (h["x0"] + h["x1"]) / 2
                        j = next((j for j, (x0, x1) in enumerate(t["kh"]) if x0 - 6 < xc < x1 + 6), None)
                        if j is None or j in peta:
                            peta = None
                            break
                        peta[j] = h
                    # jumlah kolom yang terisi harus masuk akal: semua, atau tabel itu sendiri sering tidak terisi penuh
                    isi = max([len(x["harga"]) for x in t["baris"] if x["jenis"] == "data"] or [0])
                    if peta and (len(peta) >= 2 or isi <= 2 or len(t["kh"]) == 1):
                        jarak = max(t["y0"] - b["y0"], b["y0"] - t["y1"], 0)
                        if pilih is None or jarak < pilih[0]:
                            pilih = (jarak, t, peta)
            if pilih is None:
                sisa.append(b)
                continue
            _, t, peta = pilih
            b = dict(b, harga={str(j): h for j, h in peta.items()}, tanda=list(b.get("tanda", [])) + ["ikut_tabel"])
            if b["nama"] and not b.get("no"):
                m = re.match(r"^\s*(\d{1,3}|[A-Z]|[a-z])\s*[.)]?\s+(?=\S)", b["nama"][0])
                if m and re.search(r"[A-Za-z]{2}", b["nama"][0][m.end():]):
                    b["no"], b["nama"] = m.group(1), [b["nama"][0][m.end():]] + b["nama"][1:]
            kembar = next((x for x in t["baris"] if x["jenis"] == "data" and abs((x["y0"] + x["y1"]) / 2 - (b["y0"] + b["y1"]) / 2) < 5
                           and not (x.get("kelas_manual") and b.get("kelas_manual") and x["kelas"] != b["kelas"])), None)
            if kembar:                              # potongan baris yang sudah ada di tabel (sebagian selnya tanpa garis)
                for j, h in b["harga"].items():
                    kembar["harga"].setdefault(j, h)
                if not "".join(kembar.get("nama", [])).strip():
                    kembar["nama"] = b["nama"]
                continue
            # baris teratas halaman lanjutan yang garis atasnya hanya ada di kolom nama: nama (atau nomornya) terbaca di tabel sebagai
            # judul tanpa harga, harganya di luar tabel -> satu baris
            yc, kata = (b["y0"] + b["y1"]) / 2, lambda x: len(re.findall(r"[A-Za-z]", " ".join((x.get("induk") or []) + (x.get("nama") or []))))
            isi_ = lambda x: huruf(" ".join((x.get("induk") or []) + (x.get("nama") or [])))  # noqa: E731
            sama = lambda x, y: isi_(x) in isi_(y) or isi_(y) in isi_(x)  # noqa: E731
            j = next((x for x in t["baris"] if x["jenis"] == "judul" and x["y0"] - 4 <= yc <= x["y1"] + 4 and "manual" not in x.get("tanda", []) and ((kata(x) >= 3) != (kata(b) >= 3) or (kata(b) >= 3 and sama(x, b)))), None)
            if j and kata(b) < 3:
                nb = re.sub(r"\D", "", " ".join(b["nama"])) or re.sub(r"\W", "", str(b.get("no") or ""))
                j.update(jenis="data", harga=b["harga"], no=j.get("no") or nb, tanda=list(j.get("tanda") or []) + ["ikut_tabel"], ket=j.get("ket") or [])
                for x in ("kode", "satuan"):
                    j.setdefault(x, "")
                continue
            if j:                                   # di tabel hanya nomornya; namanya ("Pemeriksaan lain ... logam (per | orang)") di luar tabel
                b["no"], b["y1"] = b.get("no") or j.get("no") or "", max(b["y1"], j["y1"])
                for x in sorted(g["baris"], key=lambda x: x["y0"]):
                    if x["jenis"] == "judul" and kata(x) >= 2 and b["y0"] + 4 < x["y0"] < j["y1"] - 3 and x is not b:
                        b["nama"], x["jenis"] = b["nama"] + x["nama"], "catatan"
                b["nama"] = [" ".join(b["nama"])]
                t["baris"].remove(j)
            t["baris"].append(b)
            t["y0"], t["y1"] = min(t["y0"], b["y0"] - 1), max(t["y1"], b["y1"])
        g["baris"] = sisa
    for t in TB:
        t["baris"].sort(key=lambda b: b["y0"])


def susun(file, halaman, manual=None):
    """halaman = [dict hasil kumpul_baris] urut. -> list baris keluaran (dict)."""
    import parser_bersih as PB
    manual = muat_manual() if manual is None else manual
    halaman = urutkan_halaman(file, halaman)
    for d in halaman:
        terapkan_manual(d, manual.get((file.split("_")[0], d["hal"]), []))
    kep = Kepala(muat_kepala().get(file.split("_")[0], ()))
    lewat = muat_abaikan().get(file.split("_")[0], ())
    for d in halaman:
        for g in d["bagian"] if lewat else []:  # cap, paraf, dan coretan di kaki halaman
            g["baris"] = [b for b in g["baris"] if b.get("harga") or "manual" in b.get("tanda", []) or not any(h0 <= d["hal"] <= h1 and y0 <= b["y0"] <= y1 for h0, h1, y0, y1 in lewat)]
        ikut_tabel(d)
        yb = [b["y0"] for g in d["bagian"] if g["jenis"] == "bebas" for b in g["baris"] if b["jenis"] == "data" and b.get("harga")]
        for g in d["bagian"]:
            if g["jenis"] == "bebas":
                for b in g["baris"]:
                    b["isi_tabel"] = sum(abs(y - b["y0"]) < 45 for y in yb) >= 2
        rapikan_bebas(d)
    betulkan_nomor(halaman)
    sambung_halaman(halaman)
    # batang tubuh peraturan (sebelum halaman tabel tarif pertama) dan blok tanda tangan bukan judul
    mulai = next((d["hal"] for d in halaman if sum(b["jenis"] == "data" and bool(b.get("harga")) for g in d["bagian"] if g["jenis"] == "tabel" for b in g["baris"]) >= 3), 0)
    for d in halaman:
        bb = [b for g in d["bagian"] if g["jenis"] == "bebas" for b in g["baris"] if b["jenis"] == "judul"]
        tb = max([g["y1"] for g in d["bagian"] if g["jenis"] == "tabel" and g["kh"]] or [0])
        ttd = min([b["y0"] for b in bb if b["y0"] >= tb - 5 and re.match(r"(?i)^\W*(?:bupati|wali\s*kota|gubernur|direktur|sekretaris\s+daerah)\b(?!.*\d)", " ".join(b["nama"]))] or [1e9])
        for b in bb:
            if d["hal"] < mulai or b["y0"] >= ttd - 1:
                b["jenis"] = "catatan"
    # kepala halaman yang berulang di tinggi yang sama pada >= 3 halaman: hanya kemunculan pertama yang dipakai
    ulang = {}
    for d in halaman:
        for g in d["bagian"]:
            for b in g["baris"] if g["jenis"] == "bebas" else []:
                if b["jenis"] == "judul":
                    ulang.setdefault(huruf(" ".join(b["nama"]))[:60], []).append((d["hal"], b))
    for V in ulang.values():
        V = [(h, b) for h, b in V if sum(abs(b["y0"] - c["y0"]) < 30 for _, c in V) >= 3]
        if len({h for h, _ in V}) >= 3:
            for _, b in V[1:]:
                b["jenis"] = "catatan"
    data, teks_parser, urut = [], [], []       # urut: semua baris (judul dan data) untuk susunan induk-anak
    ekor = None              # layanan terakhir yang kelasnya menempel di namanya
    tg = 0                   # nomor kelompok tabel: naik tiap tabel berjudul kolom sendiri atau yang didahului judul bebas
    bebas_baru = False
    kelas_judul = ""         # kelas dari baris judul yang hanya berisi kelas ("KELAS III")
    judul_akhir = ""         # judul terakhir (baris tabel tanpa harga / teks bebas) untuk baris kelas dan pecahan
    for d in halaman:
        baris_p = []
        # urutan baca: bagian menurut tinggi; halaman berisi dua halaman berdampingan dibaca kiri dulu
        acara = []
        for g in d["bagian"]:
            if g["jenis"] == "tabel":
                art, cara = (None, "") if not g["kh"] else kep.cari(g, d["hal"])
                if g["kh"] and art is None:
                    art = arti_hitungan(g["baris"], len(g["kh"]))
                    cara = "hitungan" if art else "tanpa judul"
                    if art is None:
                        art = [dict(arti([]), varian="") for _ in g["kh"]]
                if art:
                    art = komponen_tersembunyi(art, g["baris"])
                g["art"], g["cara"] = art, cara
                acara.append((g["y0"], "kepala", g, None))
            cbg = [b for b in g["baris"] if b["jenis"] == "data" and re.match(r"^\W*[A-Z01]-?[\dOIl]{1,2}-?[\dOIl]{2}-?[\dOIl|]", re.sub(r"\s+", "", str(b.get("kode") or "")))]
            g["cbg"] = len(cbg) >= 8 and len(cbg) >= 0.6 * sum(b["jenis"] == "data" for b in g["baris"])
            for b in g["baris"]:
                acara.append((b["y0"], "baris", g, b))
        acara.sort(key=lambda e: e[0])
        for _, jenis, g, b in acara:
            if jenis == "kepala":
                if any(g["kepala"]) or bebas_baru or any(re.search(r"(?i)\b(no|jenis|uraian|pelayanan|tindakan)\b", x) for x in g.get("kiri", [])):
                    tg += 1
                bebas_baru = False
                if g["cara"].startswith("judul s") or any(re.search(r"(?i)jenis|uraian|pelayanan|tindakan", x) for x in g.get("kiri", [])):
                    baris_p.append(("kepala", "NO JENIS PELAYANAN TARIF", None))
                continue
            if b["jenis"] == "catatan":
                continue
            for q in ("induk", "nama"):                 # "D - Dimer", "C - Peptide", "B - hCG": satu istilah, bukan huruf daftar
                b[q] = [HURUF_ISTILAH.sub(r"\1-", x) for x in b.get(q) or []]
            mn = re.match(r"^\W*([IVX]{1,5}|\d{1,2})(?:\s+[A-Za-z]){0,2}\W*$", b["induk"][0]) if g["jenis"] == "tabel" and not b.get("no") and len(b.get("induk") or []) >= 2 and not tabel_kelas(g) else None
            if mn:                                  # kolom nomor yang judulnya tidak terbaca: "I" | "KECIL" | "III"
                b["no"], b["induk"] = mn.group(1), b["induk"][1:]
            bagian = [re.sub(r"^(\W*(?:\d{1,3}|[A-Za-z]))\s*[}\]](?=\s|[A-Z])", r"\1)", x) for x in b.get("induk", []) + b.get("nama", []) if x.strip()]
            while len(bagian) >= 2 and re.fullmatch(r"\W*(?:\d{1,3}\s?[a-z]{0,2}|[A-Za-z]|[ivx]{2,4})(?:\W+(?:\d{1,3}|[A-Za-z]))?\W*", bagian[0]) and re.search(r"[A-Za-z]{2}|[A-Za-z]\d", " ".join(bagian[1:])) and (
                    not hanya_kelas(bagian[0]) or re.fullmatch(r"\W*\d{1,3}\W*", bagian[0])):
                b["no"] = f"{b.get('no', '')} {bagian[0]}".strip()
                bagian = bagian[1:]
            while len(bagian) >= 2 and re.fullmatch(r"\W*(?:[A-Za-z0-9]{1,2}\s*[.)]\s*){2,}\W*", bagian[0]):
                bagian = bagian[1:]                     # sisa kolom huruf daftar yang bergabung ("n. o.")
            while len(bagian) >= 2 and re.fullmatch(r"\W*[IVX]{1,6}(?:\s*[IVX]{1,4})?\W*", bagian[0]) and not re.fullmatch(r"\W*I{1,3}\W*", bagian[0]):
                bagian = bagian[1:]
            no = nomor_rapi(b.get("no", "").split()[-1] if b.get("no", "").split() else "")
            if g["jenis"] == "bebas" and bukan_judul_bebas(b, d):
                continue
            if b["jenis"] == "judul" and g.get("cbg") and not re.match(r"^\W*(?:[IVX]{1,5}|[A-Z])\s*[.)]", " ".join(bagian)):
                continue                                # tabel INA-CBG: kode yang tidak diberi tarif, bukan judul
            if b["jenis"] == "judul":
                if g["jenis"] == "tabel" and len(bagian) >= 2 and re.fullmatch(r"(?i)\W*per\s*(?:tindakan|kali|hari|pemeriksaan|orang|kunjungan|jam)\W*", bagian[-1]):
                    bagian = bagian[:-1]                # isi kolom satuan di baris judul: "Tindakan Paru" | "Per Tindakan"
                t = " ".join(bagian).strip()
                t = re.sub(r"^(\W*\d{1,2})\s*[.,]\s*(\d{1,2})\s*(?=[A-Z]{4})", r"\1.\2 ", t)        # "4,13TARIF TINDAKAN" -> "4.13 TARIF TINDAKAN"
                t = re.sub(r"^(\W*(?:\d{1,2}|[A-Z]))\s?(?=TARI[FP]\b|TINDAKAN\b|PELAYANAN\b|PEMERIKSAAN\b|KLINIK\b|POLI|RADIO|DIAGNOSTIK\b|LABORATORIUM\b|REHABILITASI\b|FARMASI\b|INSTALASI\b)", r"\1. ", t)     # "5TARIF", "ATARIF", "BKLINIK"
                if SEL_HARGA.match(t):
                    continue                            # isi sel harga yang berupa kata: "sesuai harga bahan saat itu"
                if re.search(r"[A-Za-z]{3}", b.get("no", "")) and not re.fullmatch(r"\W*[IVXivx]+\W*", b["no"]) and not JUDUL_KOLOM.match(b["no"]):
                    # judul selebar baris yang terpotong garis kolom nomor: "ODC" | "One Day Care)"
                    t = f"{b['no'].strip()} {'(' if t.count(')') > t.count('(') else ''}{t}"
                    b["no"] = ""
                if g["jenis"] == "tabel" and CATATAN.match(t):   # catatan di dalam kotak tabel; judul berikutnya kadang ikut di ujungnya
                    m = re.search(r"(?:\b\d{1,2}\s*\.?\s+)?\bTARI[FP]\s+[A-Z /,&-]{10,}$", t)
                    if not m:
                        continue
                    t = m.group(0).strip()
                tt = re.sub(r"^\W*\w{1,3}\s*\)", "", t)
                if tt.count(")") > tt.count("("):
                    t = re.sub(r"\s*\)\s*$", "", t)     # "1 | ICU/ICCU/NICU/PICU/SCU)"
                if len(re.sub(r"[^A-Za-z0-9]", "", t)) < 2 or paraf(t) or kepala_kolom(t) or KEPALA_SATU.match(t) or re.fullmatch(r"\W*(?:[A-Za-z]{1,2}\s*[.)]\s*)+\W*", t):
                    continue                            # kotak paraf; sisa kolom huruf daftar ("n. o.")
                baris_p.append(("judul", f"{no} {t}", None))
                if (DERET_KELAS.match(t) and not hanya_kelas(t)) or (g["jenis"] == "tabel" and KALIMAT.search(t) and len(t) > 60 and not besar(t)):
                    continue
                if not BUKAN_TARIF.match(t) and len(re.sub(r"[^A-Za-z]", "", t)) >= 2 and not JUDUL_KOLOM.match(t):
                    bebas_baru = bebas_baru or g["jenis"] == "bebas"
                    urut.append((dict(hal=d["hal"], y=b["y0"], no=b.get("no", ""), teks=t, harga=False, kelas=judul_kelas(t), tg=tg + (g["jenis"] == "bebas"), bebas=g["jenis"] == "bebas" and not b.get("isi_tabel"), x=b.get("x"), xn=b.get("xn"),
                                      pecah=pecahan(bersih_nama(t)), pelaku=bool(PELAKU.match(t))), None))
                kelas_judul = label_kelas(t) if judul_kelas(t) else "" if re.search(r"[A-Za-z]{2}|^\W*[A-Z]\d\W*$", t) else kelas_judul
                if re.search(r"[A-Za-z]{2}|^\W*[A-Z]\d\W*$", t) and not judul_kelas(t) and not re.search(r"(?i)^(catatan|keterangan|ket\b|page|halaman|bupati|walikota|gubernur|lampiran|nomor|tentang|tanggal)", t):
                    judul_akhir = bersih_nama(t)
                continue
            # baris data
            harga = {int(j): h for j, h in b["harga"].items()}
            if g["jenis"] == "bebas":
                art = arti_bebas(harga)
                cara = "bebas"
            else:
                art, cara = g["art"], g["cara"]
                art_y = arti_baris(kep.manual, d["hal"], (b["y0"] + b["y1"]) / 2, len(g["kh"]))
                if art_y:
                    art, cara = art_y, "judul dibaca manual"
            # "000.000" di PDF: tidak ada tarif; "125 %": persentase, bukan harga
            harga = {j: h for j, h in harga.items() if h["v"] > 0 and not (h["v"] < 1000 and "%" in " ".join([str(h["t"])] + [str(h[x][0]) for x in ("m", "l", "s") if h.get(x)]))}
            if g["jenis"] == "tabel":                   # bukti digit depan terpotong: kotak angkanya menempel garis kiri sel
                for j, h in harga.items():
                    h["tepi"] = h["st"] == "terpotong" or (j < len(g["kh"]) and 0 < h["x0"] < g["kh"][j][0] + 2.5)
            if not harga or BUKAN_TARIF.match(" ".join(bagian)) or any(re.search(r"(?i)\bd[il1](?:h|ih|il|l|ii)?apus", x) for x in b.get("ket", [])):
                continue                                # "DIHAPUS": tarif yang dicabut peraturan perubahannya
            kelas_sel = ""
            bg = [x for x in bagian]
            sub = next((u for u in (sub_kelas(bersih_nama(x)) for x in reversed(bagian)) if u), "")
            if len(bg) >= 2 and hanya_kelas(bg[-1]):
                kelas_sel, bg = label_kelas(bg[-1]), bg[:-1]
            elif b.get("kelas"):
                kelas_sel = label_kelas(b["kelas"])
            nama_sel = bersih_nama(" - ".join(bersih_nama(x) if k else x for k, x in enumerate(bg)))
            dari_judul = False
            if g["jenis"] == "tabel" and tabel_kelas(g) and judul_akhir and len(bg) == 1 and nama_sel and not b.get("utuh") and not re.match(r"(?i)\W*(?:biaya|sewa|jasa|tarip|tarif)\b", nama_sel):
                # kolom namanya berjudul "KELAS": tiap baris satu kelas, layanannya judul di atas tabel
                t_ = {"11": "II", "1": "I", "111": "III", "l": "I", "ll": "II"}.get(nama_sel.strip(" ."), rapi_kelas(nama_sel))
                kelas_sel, nama_sel, dari_judul, bg = label_kelas(t_) if hanya_kelas(t_) else t_.title(), judul_akhir, True, []
            if kelas_sel and not dari_judul and re.fullmatch(r"\W*[A-Za-z0-9]{0,2}\W*", nama_sel) and judul_akhir:
                nama_sel, dari_judul = judul_akhir, True
            if len(bg) == 1 and hanya_kelas(nama_sel) and ekor and ekor[0] == tg and not b.get("no"):
                # "ENDOSKOPI ATAS (EGD) II, III, Poliklinik" lalu "I, VIP": baris kelas milik layanan di atasnya
                kelas_sel, nama_sel, bg = label_kelas(nama_sel), ekor[1], [ekor[1]]
            elif len(bg) == 1 and hanya_kelas(nama_sel) and judul_akhir:
                kelas_sel, nama_sel, dari_judul = label_kelas(nama_sel), judul_akhir, True
            elif g["jenis"] == "tabel" and nama_sel and not kelas_sel and not b.get("kelas_manual"):
                k_ = kelas_di_nama(nama_sel)
                if k_:
                    nama_sel, kelas_sel = k_
                ekor = (tg, nama_sel) if k_ and "-" in kelas_sel else None
            else:
                ekor = None
            i = len(data) + 1
            urut.append((dict(hal=d["hal"], y=b["y0"], no=b.get("no", ""), teks=" ".join(bagian), harga=True, kelas=hanya_kelas(" ".join(bagian)), tg=tg, x=b.get("x") if g["jenis"] == "tabel" else None, xn=b.get("xn") if g["jenis"] == "tabel" else None, tanpa_no=g["jenis"] == "tabel" and tabel_kelas(g),
                               pecah=pecahan(bersih_nama(" ".join(bagian))) and not JUMLAH.match(" ".join(bagian))), i))
            if nama_sel:
                tulis = nama_sel if (dari_judul or kelas_sel) else " - ".join(bg)
                baris_p.append(("data", f"{no} {tulis}", i))
            data.append(dict(file=file, halaman=d["hal"], tabel=round(g["y0"]), y=b["y0"], no=no, kode=b.get("kode", ""), satuan=b.get("satuan", ""),
                             sel=bagian, sel_kelas=len(bg) != len(bagian) or dari_judul, nama_sel=nama_sel, kelas_sel=kelas_sel, sub=sub, tujuan=g["jenis"] == "tabel" and tabel_tujuan(g), dari_judul=dari_judul, judul=judul_akhir, kelas_judul=kelas_judul, harga=harga, art=art, cara=cara,
                             sisa=b.get("sisa", {}), tg=tg, tanda=b.get("tanda", []), rinci=b.get("rinci", []), ket=b.get("ket", []), id=i,
                             nama_st=b.get("nama_st", ""), nama_skor=b.get("nama_skor", 0), nama_i=b.get("nama_i", []), utuh=b.get("utuh", False)))
        teks_parser.append((d["hal"], baris_p))
    per, _ = PB.jalankan(teks_parser, file)
    # isi kelompok harga yang berlanjut ke halaman berikutnya dan tertelan kepala tabelnya (dibaca dari gambar); "+ ...": sambungan butir terakhir
    ke = {d["hal"]: i for i, d in enumerate(halaman)}
    for d in halaman:
        for k in sorted((k for k in manual.get((file.split("_")[0], d["hal"]), []) if k.get("isi")), key=lambda k: k["y"]):
            atas = [r for r in data if (ke[r["halaman"]], r["y"]) < (ke[d["hal"]], k["y"])]
            if atas:
                r = atas[-1]
                r["rinci"] = list(r["rinci"][:-1]) + [f"{r['rinci'][-1]} {k['nama'][1:].strip()}"] if k["nama"].startswith("+") and r["rinci"] else list(r["rinci"]) + [k["nama"]]
    isi, lepas = isi_kelompok([u for u, _ in urut])
    for k, v in isi.items():                            # tindakan yang tercakup satu harga kelompok
        data[urut[k][1] - 1]["rinci"] = list(data[urut[k][1] - 1]["rinci"]) + v
    urut = [u for k, u in enumerate(urut) if k not in lepas]
    lepas = daftar_tanpa_harga([u for u, _ in urut])
    urut = [u for k, u in enumerate(urut) if k not in lepas]
    # "8 | Studi banding dari Institusi: 150.000/org" lalu "8 | a. 1 s/d 4 unit kerja": baris berharga yang juga menaungi rincian
    for k in range(len(urut) - 2, -1, -1):
        a, b = urut[k][0], urut[k + 1][0]
        s = satu(b["teks"]) if a["harga"] and b["harga"] and re.search(r":\W*$", a["teks"]) and a.get("tg") == b.get("tg") else None
        if s and s[1] == 1:
            urut.insert(k + 1, (dict(a, harga=False), None))
    hir = {i: h for (_, i), h in zip(urut, susun_induk([u for u, _ in urut])) if i}
    keluar = []
    for r in data:
        p = per.get(r["id"])
        r["hir"] = hir[r["id"]]
        keluar += jadikan(r, p)
    keluar = rapikan_kelas_varian(keluar)
    keluar = seragamkan_saudara(keluar, {r["id"]: r["_judul"] for r in data})
    keluar = bedakan_judul(keluar, {r["id"]: r["_judul"] for r in data})
    keluar = seragamkan_kategori(keluar, {r["id"]: r["_judul"] for r in data})
    return bedakan_kembar(nama_modalitas(tujuan_ambulans(paket_berjumlah(keluar))))


MODALITAS = re.compile(r"(?i)\bct[\s-]*scan\w*|\bms\s?ct\b|\bct\b|\bmri\b|\busg\b|ultraso\w*|doppler|resonance")
KONTRAS = re.compile(r"(?i)\b(?:tanpa|dengan|dg|dgn|non|belum)[\s-]*(?:zat\s+|bahan\s+|media\s+)?kontras")


def nama_modalitas(R):
    """"Kepala" di bawah judul "CT SCAN TANPA KONTRAS", "Cranial" di bawah "USG ORGAN", "CT Scan Kepala" di bawah "Dengan Kontras": bagian
    tubuhnya saja tidak menyebut pemeriksaannya, jadi judulnya ikut menjadi nama."""
    for r in R:
        U = [bersih_nama(u) for u in r["judul_induk"].split(" > ") if not hanya_kelas(u)]
        if r["asal_nama"] == "tangan" or not U or len(U[-1]) > 90:
            continue
        t, n = re.sub(r"^\W*[IVX]{1,4}\s*[-.]\s*", "", U[-1]), r["nama_asli"]
        mt, mn, kt = MODALITAS.search(t), MODALITAS.search(n), KONTRAS.search(t)
        ct = re.search(r"(?i)\bct|\bms\s?ct\b|\bmri\b|resonance", f"{t} {n}")
        if not ((mt and not mn) or (kt and ct and not re.search(r"(?i)kontras", n))) or n.startswith(U[-1]) or n.startswith(t):
            continue
        r["nama_asli"] = f"{t} - {n}"
    return R


KENDARAAN = re.compile(r"(?i)ambul|mobil\s*jena[sz]ah|kereta\s*jena[sz]ah|transportasi|antar\s+obat")
BUKAN_TUJUAN = re.compile(r"(?i)\b(?:tari[fp]|jasa|biaya|sewa|perawat|so?upir|sopir|dokter|visum|surat|tim|paket|ventilator|obat|oksigen|akomodasi|pemakaian|penggunaan|jemput|parkir|formalin|asuransi|observasi|abodemen|abonemen|per\s*(?:km|jam|hari)|"
                          r"forensik|medikolegal|diklat|pendidikan|kain|penitipan|penyimpanan|perawatan|memandikan|pemulasaraan|rekonstruksi|registrasi|administrasi|petugas|pendamping\w*|bbm|tambahan)\b")


def tujuan_ambulans(R):
    """Baris yang hanya berisi nama tempat di bawah judul ambulans/mobil jenazah ("Gedeg", "Denpasar"): diberi judul kendaraannya."""
    for r in R:
        if r["asal_nama"] == "tangan" or len(r["nama_asli"]) > 90 or KENDARAAN.search(r["nama_asli"]) or BUKAN_TUJUAN.search(r["nama_asli"]):
            continue
        U = [bersih_nama(u) for u in r["judul_induk"].split(" > ")]
        k = next((k for k in range(len(U) - 1, -1, -1) if KENDARAAN.search(U[k]) and len(U[k]) <= 90 and not re.search(r"(?i)keterangan|kamar|(?:\bdan\b|&).*jena[sz]ah|jena[sz]ah\s*(?:&|dan)", U[k])), None)
        if k is None or any(BUKAN_TUJUAN.search(re.sub(r"(?i)^\W*(?:tari[fp]|sewa|penggunaan|pemakaian)\b", "", u)) for u in U[k + 1:]):
            continue
        bag = [re.sub(r"(?i)^tari[fp]\s+(?:pelayanan\s+|penggunaan\s+)?", "", U[k])] + [u for u in U[k + 1:] if u and u not in r["nama_asli"]]
        r["nama_asli"] = " - ".join(bag + [r["nama_asli"]])
    for r in R:                                         # "TARIP MOBIL AMBULANCE PASIEN - DALAM KOTA" seragam dengan "MOBIL AMBULANCE PASIEN - DIWEK"
        if KENDARAAN.search(r["nama_asli"]) and " - " in r["nama_asli"]:
            r["nama_asli"] = re.sub(r"(?i)^tari[fp]\s+(?:pelayanan\s+|penggunaan\s+)?(?=[^-]*(?:ambul|mobil|kereta))", "", r["nama_asli"])
    return R


# baris "JUMLAH"/"TOTAL"/"Tarif" di bawah rincian yang dicetak ke bawah
BARIS_JUMLAH = re.compile(r"(?i)^\W*(?:(?:sub|grand)\s*)?(?:jumlah|total|tari[fp])(?:\s+(?:total|tari[fp]|biaya|paket|harga|keseluruhan))?\W*$")
# rincian yang bukan layanan tersendiri: jasa orang, ruang, alat satu tindakan
BARIS_KOMPONEN = re.compile(r"(?i)^\W*(?:dr\b.*|ok\s*\+.*|alat\s+an[ae]st\w*|monitor|rr|ruang(?:an)?|visite\b.*|akomodasi|gizi|makan|observasi(?:\s+dokter)?|triase|penanggung\s*jawab\b.*|pemeriksaan\s+igd|jasa\b.*|asuhan\b.*)\W*$")


def paket_berjumlah(R):
    """Tarif yang rinciannya dicetak ke bawah dan ditutup baris "JUMLAH"/"TOTAL"/"Tarif".
    - rincian berupa jasa/ruang/alat ("dr. Bedah", "OK+Instrumen", "RR"): dilipat menjadi rincian satu baris tarif;
    - rincian berupa layanan (paket medical check up): barisnya tetap, kategorinya memuat nama paket, dan baris jumlahnya bernama paket itu.
    Batas paket ditentukan oleh penjumlahannya sendiri; bila tidak ada yang cocok, oleh judul terdekatnya."""
    per, urut = {}, []
    for r in R:
        k = (r["id_baris"],)
        if k not in per:
            per[k] = []
            urut.append(k)
        per[k].append(r)
    ekor = lambda r: re.split(r"\s+-\s+", r["nama_asli"])[-1]  # noqa: E731
    buang = set()
    for i, k in enumerate(urut):
        T = per[k]
        if not BARIS_JUMLAH.match(ekor(T[0])) or T[0]["nama_asli"] == ekor(T[0]):
            continue
        nama0 = re.sub(r"\s+-\s+[^-]*$", "", T[0]["nama_asli"])
        ttl = {(r["kelas"], r["varian"]): r["harga"] for r in T}
        # mundur sampai jumlahnya tercapai di semua kolom
        jml, n, cocok = dict.fromkeys(ttl, 0), 0, 0
        akar = T[0]["judul_induk"].split(" > ")
        calon = sejudul = 0                         # bila tidak berjumlah: baris yang namanya diawali nama paketnya, atau yang sejudul
        for j in range(i - 1, max(-1, i - 60), -1):
            B = per[urut[j]]
            if BARIS_JUMLAH.match(ekor(B[0])) or B[0]["komponen"] != "total" or B[0]["judul_induk"].split(" > ")[:1] != akar[:1]:
                break
            n += 1
            for r in B:
                if (r["kelas"], r["varian"]) in jml:
                    jml[(r["kelas"], r["varian"])] += r["harga"]
            if B[0]["nama_asli"].startswith(nama0 + " - "):
                calon = n
            if sejudul == n - 1 and len(akar) > 1 and B[0]["judul_induk"] == T[0]["judul_induk"]:
                sejudul = n
            if all(abs(jml[q] - ttl[q]) <= 2 for q in ttl):
                cocok = n
                break
        n = cocok or calon or sejudul
        if not n:                                   # baris "Tarif" tunggal di bawah judulnya
            if re.match(r"(?i)^\W*tari[fp]\W*$", ekor(T[0])):
                for r in T:
                    r["nama_asli"] = nama0
            continue
        isi = [per[urut[j]] for j in range(i - n, i)]
        kunci = lambda r: (r["kelas"], r["varian"])  # noqa: E731
        ada = {q: sum(r["harga"] for B in isi for r in B if kunci(r) == q) for q in ttl}
        lipat = all(BARIS_KOMPONEN.match(ekor(B[0])) for B in isi)
        if not lipat:
            sama = isi[0][0]["judul_induk"].split(" > ")
            for B in isi[1:]:
                u, m = B[0]["judul_induk"].split(" > "), 0
                while m < min(len(u), len(sama)) and u[m] == sama[m]:
                    m += 1
                sama = sama[:m]
            sama = [bersih_nama(x) for x in sama]
            if sama and not GENERIK.match(sama[-1]) and not JUDUL_DOK.match(sama[-1]):
                nama0 = sama[-1]
                if len(sama) > 1 and re.match(r"(?i)^\W*(?:sederhana|dasar|standar|lengkap|eks[ek]*[ue]?kuti[fv]|sedang|bebas\b)", nama0) and not JUDUL_DOK.match(sama[-2]):
                    nama0 = f"{sama[-2]} - {nama0}"
                for r in T:
                    r["kategori_asli"] = sama[-2] if len(sama) > 1 and not JUDUL_DOK.match(sama[-2]) and not GENERIK.match(sama[-2]) else sama[-1]
        for r in T:
            rinc = {}
            for B in isi:
                for x in B:
                    if kunci(x) == kunci(r):
                        nm = ekor(x) if lipat else x["nama_asli"]
                        rinc[nm if nm not in rinc else f"{nm} ({len(rinc) + 1})"] = x["harga"]
            r["nama_asli"], r["rincian"] = nama0, json.dumps(rinc, ensure_ascii=False)
            r["cek_jumlah"] = "cocok" if abs(ada[kunci(r)] - r["harga"]) <= 2 else "beda"
            if not lipat:
                r["rinci"] = "; ".join(rinc)
        if lipat:
            buang |= {id(x) for B in isi for x in B}
        else:
            for B in isi:
                for x in B:
                    if not x["nama_asli"].startswith(nama0):
                        sisa = [bersih_nama(t) for t in x["judul_induk"].split(" > ")]
                        sisa = sisa[len(sama):] if len(sisa) > len(sama) else []
                        x["kategori_asli"] = " - ".join([nama0] + sisa[-1:])
                        for t in (*sisa[-1:], *sama[-1:]):
                            if x["nama_asli"].startswith(t + " - "):
                                x["nama_asli"] = x["nama_asli"][len(t) + 3:]
    return [r for r in R if id(r) not in buang]


KELAS_TUNGGAL = {"I", "II", "III", "VIP", "VVIP", "Utama", "Paviliun"}
RUANG_GABUNG = [("VIP", r"vip"), ("VVIP", r"vvip"), ("I", r"(?:kelas|kls|klas)\s*(?:i|1)"), ("II", r"(?:kelas|kls|klas)\s*(?:ii|2)"), ("III", r"(?:kelas|kls|klas)\s*(?:iii|3)"),
                ("ICU", r"icu"), ("ICCU", r"iccu"), ("NICU", r"nicu"), ("PICU", r"pi\s*cu"), ("HCU", r"hcu"), ("OHDU", r"ohdu"), ("IGD", r"igd|ugd"), ("Isolasi", r"(?:rawat\s+|perawatan\s+)?isolasi"),
                ("Perinatologi", r"perina(?:tolog[iy])?"), ("Stroke Unit", r"sto?r?oke\s*unit"), ("One Day Care", r"one\s*day\s*care(?:\s*/?\s*odc)?|odc"), ("VK", r"vk"), ("Peristi", r"(?:rawat\s+|perawatan\s+)?peristi")]


def kelas_gabungan(t):
    """"VIP/ICU,ICCU, PICU, NICU, OHDU, Perinatologi" -> "VIP-ICU/ICCU-NICU/PICU-OHDU-Perinatologi"; "" bila ada bagian yang bukan ruang."""
    bag = [x.strip(" .()") for x in re.split(r"[/,&+]|\s-\s|(?<=[A-Za-z])-(?=[A-Za-z])", re.sub(r"\(.*?\)", " ", t)) if x.strip(" .()")]
    U = []
    for x in bag:
        k = next((k for k, p in RUANG_GABUNG if re.fullmatch("(?i)" + p, x)), "")
        if not k:
            return ""
        if k not in U:
            U.append(k)
    for a, b in (("ICU", "ICCU"), ("NICU", "PICU")):
        if a in U and b in U:
            U[min(U.index(a), U.index(b))] = f"{a}/{b}"
            U = [x for x in U if x not in (a, b)]
    return "-".join(U)


def rapikan_kelas_varian(R):
    """Ruang gabungan yang tercatat sebagai varian atau kelas bertulisan mentah -> satu bentuk baku di kolom kelas."""
    for r in R:
        v = r["varian"]
        if v and r["kelas"] == "Non-kelas" and kelas_gabungan(v):
            r["kelas"], r["varian"] = kelas_gabungan(v), ""
        elif v == "SUB":                                    # kolom "SUB TOTAL"
            r["varian"] = ""
        elif re.fullmatch(r"(?i)liter", v):
            r["varian"], r["satuan_pdf"] = "", r["satuan_pdf"] or "liter"
        k = r["kelas"]
        if k == "VIP Utama-III":                            # satu sel harga membentang dari kolom VIP sampai III
            r["kelas"] = "Semua kelas"
        elif re.match(r"(?i)level\s+i+\b", k):
            r["kelas"] = re.sub(r"(?i)^level\s+(i+)", lambda m: "Level " + m.group(1).upper(), k)
        elif re.match(r"(?i)observasi\b", k):
            r["kelas"] = k.strip(" )")
        elif not re.fullmatch(r"Non-kelas|Rawat Jalan.*|Semua kelas|I{1,3}|VV?IP|Utama|Paviliun|Non-VIP|(?:I{1,3}-)+I{1,3}|ICU/ICCU-NICU/PICU", k) and re.search(r"(?i)icu|hcu|isolasi|peristi|odc|day care", k):
            r["kelas"] = kelas_gabungan(re.sub(r"(?i)(?<![a-z])(i{1,3})(?![a-z])", r"Kelas \1", k)) or k
    # tabel berkolom >= 3 kelas, tetapi baris ini hanya punya satu harga (sel kelas lainnya kosong): satu tarif untuk semua kelas
    G = {}
    for r in R:
        G.setdefault((r["halaman"], r["tabel"]), {}).setdefault(r["id_baris"], []).append(r)
    for B in G.values():
        if sum(len({x["kelas"] for x in b} & KELAS_TUNGGAL) >= 3 for b in B.values()) >= 3:
            for b in B.values():
                if len(b) == 1 and b[0]["kelas"] in KELAS_TUNGGAL and not b[0]["varian"]:
                    b[0]["kelas"] = "Semua kelas"
    return R


def bedakan_kembar(R):
    """Baris senama, sekelas, sekategori tetapi harganya berbeda: bila kolom keterangan / satuannya berbeda, keterangan itu
    menjadi bagian namanya ("Penelitian D-3 - Instansi Negeri" / "- Instansi Swasta")."""
    per = {}
    for r in R:
        per.setdefault((r["kategori_asli"], r["nama_asli"], r["kelas"], r["varian"], r["komponen"]), []).append(r)
    ganti = {}
    for k, V in per.items():
        if len({r["harga"] for r in V}) < 2:
            continue
        for kol in ("ket", "satuan_pdf"):
            t = [re.sub(r"\s+", " ", r[kol]).strip(" ;,-") for r in V]
            if len(set(t)) > 1 and all(re.search(r"[A-Za-z]{3}", x) and len(x) <= 60 for x in t):
                for r, x in zip(V, t):
                    ganti[r["id_baris"]] = x
                break
    for r in R:
        if r["id_baris"] in ganti:
            r["nama_asli"] = f"{r['nama_asli']} - {ganti[r['id_baris']]}"
    return R


DASAR_SKOR = {"manual": 0.0, "manual_ragu": -2.5, "sepakat3": 0.0, "sepakat2": -1.0, "baca_angka": -1.0, "terpotong": -1.5, "beda": -2.5}


def calon_sel(h):
    """Calon nilai satu sel: nilai terbaca, bacaan tiap mesin, calon bacaan kedua, dan dua galat potong yang umum (digit
    depan hilang, ".000" hilang). -> {nilai: (skor, sebab)}"""
    out = {h["v"]: (DASAR_SKOR.get(h["st"], -1.0), "")}

    def tambah(v, s, sebab):
        if v and 100 <= v <= 500_000_000 and (v not in out or out[v][0] < s):
            out[v] = (s, sebab)
    from struktur_tabel import angka_rapi, harga_dari
    for x in (h.get("m"), h.get("s"), h.get("l")):
        if x:
            v, _ = harga_dari(angka_rapi(x[0]))
            tambah(v, -2.5, "mesin lain")
    for v, s, _ in (h.get("calon") or [])[:6]:
        tambah(int(v), -1.5 + min(0.0, s - h["calon"][0][1]), "bacaan kedua")
    # digit depan terpotong garis sel; "0.043.280" berarti tujuh digit terbaca (10.043.280), bukan lima
    n = max(len(str(h["v"])), len(re.sub(r"\D", "", re.sub(r"[.,]00\s*$", "", str(h.get("t") or "")))))
    for d in range(1, 10) if h.get("tepi") and h["st"] not in ("manual", "manual_ragu") else ():
        tambah(h["v"] + d * 10 ** n, -4.0 - 0.05 * d, "digit depan terpotong")
    tambah(h["v"] * 1000, -4.0, "ribuan terpotong")
    return out


def sekelompok(A, t):
    """Kolom komponen milik kolom total t: kelas dan variannya sama, atau tanpa kelas/varian (berlaku untuk semua total)."""
    tv = {x["varian"] for x in A if x["total"]}
    return [x for x in range(len(A)) if not A[x]["total"] and A[x]["komponen_std"] != "abodemen" and A[x]["kelas"] in ("", A[t]["kelas"])
            and (A[x]["varian"] in ("", A[t]["varian"]) or A[x]["varian"] not in tv)]


def selesaikan(H, A, sisa=None):
    """Pakai jumlah komponen = total untuk memilih calon yang benar. Mengubah H di tempat; menandai sel yang berubah.
    -> {kolom total: 'cocok' | 'dibetulkan' | 'beda' | ''}"""
    hasil = {}
    for t in [j for j in H if A[j]["total"]]:
        semua = sekelompok(A, t)
        kom = [x for x in semua if x in H]
        # satu komponen tidak terbaca utuh ("11.349.79" + angka lipatan yang hilang): dilengkapi dari total dikurangi komponen
        # lain, hanya bila digit yang terbaca memang awal atau akhir dari hasilnya
        hilang = [x for x in semua if x not in H and re.search(r"\d", (sisa or {}).get(str(x), ""))]
        if len(hilang) == 1 and len(kom) == len(semua) - 1 and len(kom) >= 1:
            v = H[t]["v"] - sum(H[x]["v"] for x in kom)
            d = re.sub(r"\D", "", sisa[str(hilang[0])])
            if v >= 100 and len(d) >= 3 and (str(v).startswith(d) or str(v).endswith(d)) and len(str(v)) - len(d) <= 2:
                H[hilang[0]] = dict(v=v, t=sisa[str(hilang[0])], st="diperbaiki_jumlah", i=-98, x0=0, x1=0, yc=H[t]["yc"], m=None, l=None, s=None, calon=None, sebab="digit lipatan")
                kom = [x for x in semua if x in H]
        if len(kom) < 2 and not (len(kom) == 1 == len(semua)):
            hasil[t] = ""
            continue
        if abs(sum(H[x]["v"] for x in kom) - H[t]["v"]) <= 2:            # selisih 1-2 rupiah = pembulatan komponen di PDF
            hasil[t] = "cocok"
            continue
        C = {x: calon_sel(H[x]) for x in kom + [t]}
        # paling banyak dua sel yang berubah; semua pasangan sel dan calonnya dicoba
        nol = {x: C[x][H[x]["v"]][0] for x in C}
        dasar_js = sum(H[x]["v"] for x in kom)
        skor0 = sum(nol.values())
        ganti = [(x, v, sk, sb, (v - H[x]["v"]) * (-1 if x == t else 1)) for x in C for v, (sk, sb) in C[x].items() if v != H[x]["v"]]
        selisih = H[t]["v"] - dasar_js              # jumlah perubahan yang dibutuhkan
        best = None
        for i1, g1 in enumerate(ganti):
            for pil in [(g1,)] + [(g1, g2) for g2 in ganti[i1 + 1:] if g2[0] != g1[0]]:
                # menambah digit ("digit depan terpotong", "ribuan terpotong") hanya boleh pada satu sel dan tanpa perubahan lain:
                # dengan dua sel, hampir semua selisih bisa "dicocokkan"
                if len(pil) == 2 and any("terpotong" in g[3] for g in pil):
                    continue
                if abs(sum(g[4] for g in pil) - selisih) <= 2:
                    sk = skor0 + sum(g[2] - nol[g[0]] for g in pil) - 1.0 * len(pil)
                    if best is None or sk > best[0]:
                        best = (sk, pil)
        # diterima bila mengubah paling banyak dua sel dan skornya tidak mustahil
        if best and best[0] - skor0 > -9.5:
            for x, v, _, sb, _ in best[1]:
                H[x].update(v_awal=H[x]["v"], v=v, st="diperbaiki_jumlah", sebab=sb)
            hasil[t] = "dibetulkan"
        else:
            hasil[t] = "beda"
    return hasil


def arti_bebas(harga):
    n = len(harga)
    vs = [harga[j]["v"] for j in sorted(harga)]
    if n >= 3 and dekat(sum(vs[:-1]), vs[-1]):
        return [dict(arti([]), total=False, komponen=f"komponen {j + 1}", komponen_std="") for j in range(n - 1)] + [arti(["TOTAL"])]
    return [arti([]) for _ in range(n)]


def nama_dan_kelas(r, p):
    """Nama akhir, asalnya, kelas dari konteks (judul kelas di atasnya atau kelas di teks barisnya sendiri), dan kategori
    (judul kelompok terdekat yang tidak ikut menjadi nama)."""
    h = r["hir"]
    kelas_atas = next((t for t, _, k, _ in reversed(h["jalur"]) if k), "")
    kelas = label_kelas(kelas_atas) if kelas_atas else ""
    jalur = [j for j in h["jalur"]]
    if r["dari_judul"]:                             # baris yang hanya berisi kelas: namanya judul terdekat
        J = [j for j in jalur if not j[2]]
        if re.fullmatch(r"[A-Z]\d", r["nama_sel"]):  # "T3", "T4": terlalu pendek untuk masuk susunan judul
            return r["nama_sel"], "judul", kelas, kategori_dari(h, [])
        if J:
            nama, asal, pakai = rangkai(bersih_nama(J[-1][0]), J[:-1])
            return clean_name(nama) or nama, "judul", kelas, kategori_dari(h, pakai + [J[-1][0]])
        return clean_name(r["judul"]) or r["judul"], "judul", kelas, kategori_dari(h, [])
    ns = clean_name(r["nama_sel"]) or r["nama_sel"]
    if h.get("utuh") and not r["sel_kelas"]:        # "D. Dimer", "V. Cervikal": hurufnya bagian nama, bukan penomoran
        ns = re.sub(r"\s+", " ", h["utuh"]).strip(" :;,|_~")
    J = [t for t, b, k, rk in jalur if not k and not JUDUL_DOK.match(t) and not GENERIK.match(t)]
    # "TARIF AMBULANCE/JENAZAH" > "Antar Kecamatan" > "PASIR JAMBU" > "CI BODAS": kelompok tujuannya di antara judul ambulans dan tempatnya
    k = next((k for k in range(len(J) - 1, 0, -1) if re.search(r"(?i)^\W*antar\s*(?:kecamatan|kota|kab\w*|desa)", J[k]) and re.search(r"(?i)ambul|jenazah", J[k - 1])), None)
    if k is not None and len(ns) < 45:
        bag = [re.sub(r"(?i)^tari[fp]\s+", "", f"{bersih_nama(J[k - 1])} {bersih_nama(J[k])}")] + [bersih_nama(x) for x in J[k + 1:]] + [ns]
        return " - ".join(bag), "judul", kelas, kategori_dari(h, J[k:])
    # daftar kota di bawah judul ambulans ("TARIF AMBULANCE/JENAZAH ANTAR KOTA" > "Bandung") walau kolomnya tidak berjudul "tujuan"
    if r["tujuan"] or (J and re.search(r"(?i)ambul|mobil\s*jenazah|kereta\s*jenazah", J[-1]) and re.search(r"(?i)antar\s*(?:kota|daerah)|luar\s*(?:kota|daerah|propinsi|provinsi)|tujuan", J[-1]) and len(ns) < 45
                       and not re.search(r"(?i)ambul|jenazah|mobil|transport|so?upir|sopir|driver|perawat|dokter|pendamping|oksigen|petugas|paramed|\bkm\b|tambah|bbm|jasa|per\b", ns)):
        # tabel ambulans: kolom namanya tujuan, layanannya judul di atas tabel
        if J:
            return f"{bersih_nama(J[-1])} - {ns}", "judul", kelas, kategori_dari(h, [J[-1]])
    nama, asal, pakai = rangkai(ns, jalur, clean_name(h["lipat"]) if h["lipat"] else "", bulir=h["jenis"] == "-" and 0 < h["saudara"] <= 12)
    if r.get("utuh"):
        nama, asal, pakai = ns, "tangan", []
    if not kelas and p and p["kelas"] != "Non-kelas" and not KELAS_GIGI.search(" ".join(r["sel"])) and re.search(r"(?i)\b(kelas|klas|kls|vip|icu|iccu|nicu|picu|hcu|pavil\w*|utama)\b", " ".join(r["sel"])):
        kelas = p["kelas"]                          # kelas tertulis di nama barisnya sendiri
    return nama, asal, kelas, kategori_dari(h, pakai + ([h["lipat"]] if h["lipat"] else []))


JUDUL_UKURAN = re.compile(r"(?i)^\W*(?:tindakan|pemeriksaan|operasi|kategori|katagori|golongan|kelompok|paket|pelayanan)\s+(?:(?:medi[sk]|operatif|non)\s+)*(?:kecil|sedang|besar|khusus|ringan|berat|sederhana|canggih|[ivx]{1,4}|\d)\b.{0,12}$")


def kategori_dari(h, pakai):
    """Judul kelompok terdekat yang tidak ikut menjadi nama (bukan kelas, pelaku, judul generik, atau judul dokumen); sub-judul
    ukuran ("KECIL") yang tidak ikut menjadi nama disambung di belakangnya."""
    J = [t for t, b, k, rk in h["jalur"] if not k and rk != 3 and not PELAKU.match(t)]
    K = [t for t in J if t not in pakai]
    U = [t for t in K if not pecahan(bersih_nama(t))]
    t = next((t for t in reversed(U) if not GENERIK2.match(t) and not JUDUL_DOK.match(t)), "")
    if t and JUDUL_UKURAN.match(bersih_nama(t)):
        # "Tindakan Kecil": tidak berarti tanpa kelompok di atasnya
        atas = [x for x in U[:U.index(t)] if not GENERIK.match(x) and not JUDUL_DOK.match(x)]
        if atas and not huruf(bersih_nama(t)).lower().startswith(huruf(bersih_nama(atas[-1])).lower()):
            t = f"{bersih_nama(atas[-1])} - {bersih_nama(t)}"
    elif t and U.index(t) and JUDUL_UKURAN.match(bersih_nama(U[U.index(t) - 1])):
        # "Tindakan Operatif Besar > Digestif": golongan operasinya membedakan "Digestif" yang berulang di tiap golongan
        t = f"{bersih_nama(U[U.index(t) - 1])} - {bersih_nama(t)}"
    if K and pecahan(bersih_nama(K[-1])) and K[-1] != t and not hanya_kelas(K[-1]):
        t = f"{t} - {bersih_nama(K[-1])}" if t else bersih_nama(K[-1])
    if not t:                                       # satu-satunya judul sudah menjadi bagian nama: tetap itu kelompoknya
        t = next((x for x in reversed(J) if not GENERIK2.match(x) and not JUDUL_DOK.match(x) and not pecahan(bersih_nama(x))), "")
    return re.sub(r"^\d{1,2}\s+(?=[A-Z])", "", bersih_nama(t) or t)


def saudara_judul(r, nama):
    """Kunci judul terdekat dan kelompoknya: dipakai bedakan_judul()."""
    h = r["hir"]
    J = [x for x in h["jalur"] if not x[2] and x[3] != 3]
    r["_judul"] = (J[-1][0], tuple(x[0] for x in J[:-1]), h["saudara"]) if J else ("", (), 0)


def bedakan_judul(R, per_id):
    """Nama yang sama berulang di bawah >= 3 judul sekelompok yang anaknya sedikit ("RSUD Rejang Lebong" di bawah tiap
    "Puskesmas ...") dengan harga berbeda: judulnya menjadi bagian nama."""
    G = {}
    for r in R:
        j, atas, n = per_id[r["id_baris"]]
        if j and 0 < n <= 6 and not GENERIK.match(j) and not JUDUL_DOK.match(j):
            G.setdefault((r["nama_asli"], r["kelas"], r["varian"], r["komponen"], atas), []).append((r, j))
    for V in G.values():
        if len({j for _, j in V}) >= 3 and len({r["harga"] for r, _ in V}) >= 2:
            for r, j in V:
                if huruf(j) not in huruf(r["nama_asli"]):
                    atas = per_id[r["id_baris"]][1]
                    r["nama_asli"] = f"{bersih_nama(j)} - {r['nama_asli']}"
                    if bersih_nama(j) == r["kategori_asli"]:
                        r["kategori_asli"] = next((bersih_nama(a) for a in reversed(atas) if not GENERIK.match(a) and not JUDUL_DOK.match(a)), r["kategori_asli"])
    return R


def seragamkan_saudara(R, per_id):
    """Butir-butir di bawah satu judul dinamai dengan cara yang sama: bila sedikitnya separuh sudah memakai judulnya
    ("Studi kasus - SLTA", "Studi kasus - D4/S1"), sisanya ("Mahasiswa asing/S3") ikut."""
    from collections import Counter
    G = {}
    for r in R:
        j, atas, n = per_id[r["id_baris"]]
        if j and not UNIT.match(j) and not JUDUL_DOK.match(j) and r["asal_nama"] not in ("judul kolom", "tangan"):
            G.setdefault((j, atas), []).append(r)
    for (j, atas), V in G.items():
        a = huruf(bersih_nama(j))
        if len(a) < 3:
            continue
        id_ada = {r["id_baris"]: r for r in V if r["asal_nama"] == "judul" and " - " in r["nama_asli"] and a in huruf(r["nama_asli"].rsplit(" - ", 1)[0])}
        semua = {r["id_baris"] for r in V}
        if not 3 <= len(semua) <= 14 or len(id_ada) < 0.5 * len(semua) or len(id_ada) == len(semua):
            continue
        kata = lambda t: re.findall(r"[a-z]{3,}", t.lower())[:2]  # noqa: E731
        depan = Counter(r["nama_asli"].rsplit(" - ", 1)[0] for r in id_ada.values()).most_common(1)[0][0]
        kat = Counter(r["kategori_asli"] for r in id_ada.values()).most_common(1)[0][0]
        for r in V:
            if r["id_baris"] not in id_ada and a not in huruf(r["nama_asli"]) and kata(r["nama_asli"]) != kata(j):
                r["nama_asli"], r["kategori_asli"], r["asal_nama"] = f"{depan} - {r['nama_asli']}", kat, "judul"
    return R


def seragamkan_kategori(R, per_id):
    """Baris-baris di bawah satu judul memakai kategori yang sama: bila sebagian memakai judul itu sendiri, baris kelasnya
    ("TARIP AKOMODASI KAMAR" @VIP, namanya sudah judul itu) ikut, tidak naik ke judul di atasnya."""
    G = {}
    for r in R:
        j, atas, _ = per_id[r["id_baris"]]
        if j:
            G.setdefault((j, atas), []).append(r)
    for (j, _), V in G.items():
        t = bersih_nama(j)
        if len({r["kategori_asli"] for r in V}) > 1 and any(r["kategori_asli"] == t for r in V):
            for r in V:
                r["kategori_asli"] = t
    return R


def jadikan(r, p):
    """Satu baris tabel -> baris keluaran per kolom total (atau per komponen bila tanpa total)."""
    A, H = r["art"], r["harga"]
    jumlah = selesaikan(H, A, r.get("sisa"))
    nama, asal, kelas_atas, kat = nama_dan_kelas(r, p)
    m = re.match(r"^([1-9]\d?)\s+(?=[A-Z][A-Za-z]{2})(?!\d+\s+(?:jam|hari|bulan|tahun|menit|posisi|kali|orang|jari|film|sisi|gigi|arah|lokasi|macam|jenis)\b)", nama, re.I)
    if m and not r["no"] and nama[m.end():m.end() + 1].isupper():       # "1 Spoeling cateter": nomor butir yang menempel di namanya
        nama, r["no"] = nama[m.end():], m.group(1) + "."
    saudara_judul(r, nama)
    kelas_p = kelas_atas or "Non-kelas"
    dasar = dict(file=r["file"], halaman=r["halaman"], tabel=r["tabel"], y=r["y"], id_baris=r["id"], no=r["no"], kode_pdf=kode_rapi(r["kode"], r["nama_sel"]), satuan_pdf=r["satuan"],
                 kategori_asli=kat or (p["kategori_asli"] if p and not r["hir"]["jalur"] else ""), kategori_parser=p["kategori_asli"] if p else "",
                 judul_induk=" > ".join(t for t, _, _, _ in r["hir"]["jalur"]), kelas_parser=p["kelas"] if p else "", nama_parser=p["nama_asli"] if p else "", nama_asli=nama, nama_sel=r["nama_sel"], asal_nama=asal,
                 nama_st=r["nama_st"], nama_skor=r["nama_skor"], nama_i=r["nama_i"], cara_kolom=r["cara"], flags="|".join(sorted(set((p["_flags"] if p else []) and [f for f in p["_flags"] if f.startswith("nama_dari")]) | set(r["tanda"]))),
                 n_kolom_harga=len(H), komponen_parser=p["komponen"] if p else "total", termasuk_bhp=p.get("termasuk_bhp", "tidak_jelas") if p else "tidak_jelas",
                 sumber_bhp=p.get("sumber_bhp", "") if p else "", rinci="; ".join(r["rinci"]), ket="; ".join(r["ket"])[:200],
                 baris_mentah=" ".join([r["no"]] + r["sel"] + [r["kode"], r["satuan"]] + [h["t"] for _, h in sorted(H.items())]).strip())
    jt = [j for j in H if A[j]["total"]]
    jk = [j for j in sorted(H) if not A[j]["total"]]
    out = []
    for j in (jt or jk):
        a = A[j]
        k = a["kelas"] or r["kelas_sel"] or kelas_p
        if a.get("layanan"):                        # tabel kelas x layanan: nama dari judul kolom, kelas dari barisnya
            tulis = a["layanan"].replace("{baris}", r["nama_sel"])
            tulis = re.sub(r"(?i)\s+-\s+tari[fp]\W*$", "", tulis)          # "Operasi Sedang - TARIF": tarif biasa, di samping "CYTO" dan "GABUNGAN"
            dasar = {**dasar, "nama_asli": tulis, "asal_nama": "judul kolom", "kategori_asli": kategori_dari(r["hir"], []) or dasar["kategori_asli"]}
            k = r["kelas_judul"] or kelas_p if "{baris}" in a["layanan"] else r["kelas_sel"] or (label_kelas(r["nama_sel"]) if hanya_kelas(r["nama_sel"]) else k)
        if a["kelas"] and r["kelas_sel"] and a["kelas"] != r["kelas_sel"]:
            k = f"{r['kelas_sel']} / {a['kelas']}"
        # rincian komponen total ini: sekelas, atau tanpa kelas (berlaku untuk semua)
        rinc = {}
        if j in jt:
            kl = sekelompok(A, j) + [x for x in jk if A[x]["komponen_std"] == "abodemen"]
            nm = [A[x]["komponen"] for x in kl]
            for x in kl:
                if x in H:                          # nama komponen kembar dibedakan dengan variannya ("jasa non medis (RR)")
                    k_ = A[x]["komponen"] + (f" ({A[x]['varian']})" if nm.count(A[x]["komponen"]) > 1 and A[x]["varian"] else "")
                    rinc[k_ if k_ not in rinc else f"{k_} {x + 1}"] = H[x]["v"]
        cek = jumlah.get(j, "")
        h = H[j]
        out.append({**dasar, "kolom": j, "kelas": k, "varian": " ".join(x for x in (a["varian"], r["sub"] if r["sub"] and (r["kelas_sel"] or asal == "judul") else "") if x), "komponen": "total" if j in jt else a["komponen"], "harga": h["v"], "teks_harga": h["t"],
                    "status_mesin": h["st"], "harga_awal": h.get("v_awal", h["v"]), "sebab_ubah": h.get("sebab", ""), "calon": h.get("calon"), "hi": h["i"], "m": h["m"], "l": h["l"], "s": h["s"], "hx0": h["x0"], "hx1": h["x1"], "hy": h["yc"], "judul_kolom": a["teks"],
                    "cek_jumlah": cek, "rincian": json.dumps(rinc, ensure_ascii=False) if rinc and j in jt else ""})
    return out


def main(folder, keluar, awalan=None):
    import multiprocessing as mp

    import pandas as pd
    per = {}
    for g in sorted(os.listdir(folder)):
        if g.endswith(".json") and (not awalan or g.startswith(tuple(awalan.split(",")))):
            d = json.load(open(os.path.join(folder, g), encoding="utf-8"))
            per.setdefault(d["file"], []).append(d)
    job = [(f, sorted(v, key=lambda d: d["hal"])) for f, v in per.items()]
    job.sort(key=lambda j: -len(j[1]))              # dokumen tebal lebih dulu supaya beban merata
    with mp.Pool(min(4, os.cpu_count() or 1)) as pool:
        R = pool.starmap(susun, job, chunksize=1)
    T = pd.DataFrame([r for rs in R for r in rs])
    T.to_pickle(keluar)
    print(len(T), "baris dari", len(job), "file")
    return T


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    _ = (np, SATUAN, KODE)
