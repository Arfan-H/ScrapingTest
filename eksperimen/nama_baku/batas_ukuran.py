"""Batas ukuran di nama layanan: "< 5 cm", "≥ 10 jahitan", "lebih dari 1 regio", "2 botol atau lebih".

"Angkat jahitan < 10" dan "Angkat jahitan > 10" adalah dua layanan dengan tarif berbeda, dan "Amputasi > 1 jari" bukan
"Amputasi 1 jari". Normalisasi nama (pilot/src/normalize.py) membuang ≤ ≥ ˂ ˃ « », dan perbandingan kata membuang < dan >,
jadi batasnya harus dibaca sendiri.

tanda_baku(nama)  ≤ ˂ menjadi "<" dan ≥ ˃ menjadi ">", supaya tandanya tidak hilang saat nama dinormalkan. « dan » (bacaan
                  OCR untuk < dan >) diganti hanya bila diikuti angka dan satuan ("« 5 cm", "(»20)"); selain itu keduanya hiasan
                  atau derau ("»3 Operasi ...").
kode_batas(nama)  batas(nama) sebagai teks: "<5", ">10", "<>5", atau "" bila tidak ada. teks_batas(kode) untuk ditampilkan.
batas(nama)       pasangan (angka, arah), terurut. Arah "<": <, ≤, kurang dari, di bawah, maksimal, sampai dengan. Arah ">":
                  >, ≥, lebih dari, di atas, minimal, atau lebih, ke atas. "<>" bila keduanya ada untuk angka itu.
                  - "<" dan "≤" dianggap searah (begitu juga ">" dan "≥"): RS menulis tingkat yang sama dengan dua cara.
                  - Rentang bukan batas: "> 5 - 10" dan "5 s/d < 10" sama dengan "5 - 10".
                  - Tanda tanpa angka diabaikan ("An<>kat" = "Angkat" yang salah baca), kecuali di ujung nama: "Amputasi jari >"
                    dicatat sebagai batas yang angkanya hilang ("?", ">").
                  - Untuk layanan jahitan, panjang luka bukan jumlah jahitan: "Angkat jahitan > 10 cm" dicatat ("10cm", ">").
                  - Angka salah baca setelah tanda tetap terbaca: "> IO CM" = 10, "< lcm" = 1.
                  - Yang dicatat hanya deret angka pertama ("0,5" -> "0"), karena koma hilang di kunci nama baku. Angka
                    lengkapnya sudah dibandingkan penjaga angka.
"""
import re

_BILANGAN = {"satu": "1", "dua": "2", "tiga": "3", "empat": "4", "lima": "5", "enam": "6", "tujuh": "7", "delapan": "8",
             "sembilan": "9", "sepuluh": "10"}
_SALAH = r"(?:[il!|]o\b|[il!|](?=\s*(?:cm|cc|jam|lokasi|regio)))"           # "> IO CM", "< lcm": angka yang terbaca huruf
_ANGKA = r"(?:\d+(?:[.,]\d+)*|(?:" + "|".join(_BILANGAN) + r")\b|" + _SALAH + ")"
_SATUAN = r"(?:cm2?|mm|[eao]m|km|m|jam|menit|hari|minggu|bulan|bln|tahun|thn|th|ja[hb]i?t\w*|lesi|slide|botol|gr|gram|gm|kg|cc|ml|%|y[oes])"
_AWAL = r"(?<![a-z])"
_SAMPAI = r"(?:s\s*[/.]?\s*d\b\.?|s\s*[il|]d(?=\s*\d)|sampai(?:\s*dengan)?|hingga)"       # s/d, s.d., "s d" (kunci), "sId" (salah baca)
_KURANG = (r"(?:<\s*=?|=\s*<|" + _AWAL + r"(?:lebih\s*kecil(?:\s*dari)?|kurang(?:\s*atau\s*sama\s*dengan|\s*dari)?|di\s*bawah|"
           r"ma(?:ks|x)(?:imal|imum)?\.?|" + _SAMPAI + r"))")
_LEBIH = (r"(?:>\s*=?|=\s*>|" + _AWAL + r"(?:lebih(?:\s*besar)?(?:\s*dari)?|di\s*atas|min(?:imal|imum)?\.?))")
_ISI = r"[\s:ø(]*(?:dari\s*)?"

_RX_KURUNG_SUDUT = re.compile(r"(?<![\d.])\s*([«»‹›])(?=\s*\d{1,4}(?:[.,]\d+)?\s*(?:" + _SATUAN + r"(?![a-z])|ja[hb]|\)|$))", re.I)
_RX_RENTANG = re.compile(rf"(?P<sebelum>{_KURANG}{_ISI}|{_LEBIH}{_ISI})?(?P<a>{_ANGKA})\s*{_SATUAN}?\s*"
                         rf"(?:-|–|—|{_SAMPAI})\s*(?P<tanda>[<>]\s*=?\s*)?(?P<b>{_ANGKA})")
_RX_KURANG = re.compile(_KURANG + _ISI + f"(?P<n>{_ANGKA})")
_RX_LEBIH = re.compile(_LEBIH + _ISI + f"(?P<n>{_ANGKA})")
_RX_JAHIT = re.compile(r"ja[hb]i?t|hea?c?ting")
_KATA2 = r"(?:\s*[a-z%]+){0,2}?\s*\)?\s*"
_RX_LEBIH_AKHIR = re.compile(rf"(?P<n>{_ANGKA}){_KATA2}(?:(?:/|\batau)\s*lebih\b(?!\s*(?:dari\s*|kecil\s*|besar\s*)*\d)|\blebih\s*$|\bke\s*atas\b)")
_RX_KURANG_AKHIR = re.compile(rf"(?P<n>{_ANGKA}){_KATA2}(?:(?:/|\batau)\s*kurang\b|\bke\s*bawah\b)")


def tanda_baku(nama):
    s = str(nama)
    for a, b in (("≤", "<"), ("˂", "<"), ("≥", ">"), ("˃", ">")):
        s = s.replace(a, b)
    return _RX_KURUNG_SUDUT.sub(lambda m: m.group(0)[:-1] + ("<" if m.group(1) in "«‹" else ">"), s)


def _angka(a):
    return _BILANGAN.get(a) or ("10" if re.fullmatch(r"[il!|]o", a) else "1" if re.fullmatch(r"[il!|]", a) else a)


def _nilai(a):
    a = _angka(a)
    return float(re.sub(r"[.,]", "", a)) if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", a) else float(re.match(r"\d+(?:[.,]\d+)?", a).group(0).replace(",", "."))


def _tanpa_rentang(m):
    """Rentang a - b yang wajar (a < b) ditulis ulang tanpa tanda; "< 5 - 10" dan "> 25 - < 25" dibiarkan."""
    seb = m.group("sebelum") or ""
    if _nilai(m.group("a")) >= _nilai(m.group("b")) or re.match(_KURANG, seb) or ">" in (m.group("tanda") or ""):
        return m.group(0)
    return f" {m.group('a')}~{m.group('b')}"


def batas(nama):
    s = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", tanda_baku(nama).split(" | ")[0]).lower()      # "OrangMinimal1" -> "orang minimal1"
    s = re.sub(r"[()\[\]]", lambda m: f" {m.group(0)} ", s)
    s = _RX_RENTANG.sub(_tanpa_rentang, s)
    s = re.sub(_ANGKA + "~" + _ANGKA, " ", s)
    arah, jahit = {}, _RX_JAHIT.search(s)
    for rx, t in ((_RX_KURANG, "<"), (_RX_LEBIH, ">"), (_RX_LEBIH_AKHIR, ">"), (_RX_KURANG_AKHIR, "<")):
        for m in rx.finditer(s):
            n = re.match(r"\d+", _angka(m.group("n"))).group(0)
            if jahit and re.match(r"\s*[ceao]m\b", s[m.end("n"):]):
                n += "cm"
            arah.setdefault(n, set()).add(t)
    m = re.search(r"(?:^|[\s(])([<>])[\s)=]*$", s)
    if m:
        arah.setdefault("?", set()).add(m.group(1))
    return tuple(sorted((n, "<>" if len(t) > 1 else min(t)) for n, t in arah.items()))


def kode_batas(nama):
    return ";".join(t + n for n, t in batas(nama))


def teks_batas(kode):
    """kode_batas untuk dibaca orang: "<10cm" -> "< 10 cm", "<>5" -> "< 5 dan > 5", ">?" -> "> (angka hilang)", "" -> "tanpa batas"."""
    satu = lambda t, n: f"{t} {'(angka hilang)' if n == '?' else n.replace('cm', ' cm')}"  # noqa: E731
    out = []
    for x in filter(None, kode.split(";")):
        t, n = re.fullmatch(r"([<>]+)(.+)", x).groups()
        out.append(" dan ".join(satu(c, n) for c in t))
    return ", ".join(out) or "tanpa batas"
