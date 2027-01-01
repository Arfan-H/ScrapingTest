"""Transkrip tabel yang dibaca langsung dari gambar (pilot/config/transkrip_ocr/<awalan file>.txt) -> baris tarif.

Dipakai untuk halaman yang scannya terlalu kabur bagi mesin OCR atau yang susunannya tidak bisa diurai otomatis.
Isi berkas:
  dokumen lengkap          semua tabel dokumen ini ada di transkrip (baris mesin dokumen ini tidak dipakai sama sekali);
                           tanpa baris ini, yang diganti hanya halaman yang ada di transkrip
  hal N                    halaman PDF
  kategori TEKS            judul kelompok tarif
  judul TEKS               judul induk (ditempel di depan nama); kosong = tanpa induk
  kolom a|b|c              arti kolom untuk baris "- Nama | ..." ("jumlah" = tarif; "kelas X" / "kelas X > jasa sarana" = per kelas)
  untuk X                  kelas bawaan baris "-" berikutnya (sampai kategori baru); "- Nama @X" = kelas khusus baris itu
  - Nama | nilai | ...     satu layanan per baris
  kelas A|B|C              kelas per kolom untuk blok "="
  = Nama                   satu layanan per blok; baris berikutnya: komponen | nilai per kelas; "jumlah" = tarif
Nilai: "~" = sebagian digit pudar (nilai mengikuti penjumlahan / pola kelas), "?" di belakang = bacaan meragukan, kosong / "-" = tidak ada.

python -I pilot/src/transkrip_ocr.py [awalan] [folder kerja OCR]  -> periksa jumlah dan cocokkan tiap angka dengan bacaan mesin
"""
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
MAP = os.path.join(HERE, "..", "config", "transkrip_ocr")


def nilai(s):
    s = s.strip()
    pudar, ragu = s.startswith("~"), s.endswith("?")
    s = s.strip("~?").strip()
    if not s or s == "-":
        return None
    if not re.fullmatch(r"\d{1,3}(\.\d{3})*|\d+", s):
        raise ValueError(f"nilai tidak dikenal: {s!r}")
    return dict(v=int(s.replace(".", "")), pudar=pudar, ragu=ragu)


def baca(p):
    """-> [dict(halaman, kategori, judul, nama, kelas, komponen{nama: nilai}, total nilai|None, baris)]"""
    hal, kat, jud, kolom, kelas, blok, out, untuk = None, "", "", ["jumlah"], [], None, [], ""

    def tutup():
        nonlocal blok
        if blok:
            for j, k in enumerate(blok["kelas"]):
                kom = {c: v[j] for c, v in blok["isi"].items() if c != "jumlah" and j < len(v) and v[j]}
                tot = blok["isi"].get("jumlah", [])
                out.append(dict(halaman=blok["hal"], kategori=blok["kat"], judul=blok["jud"], nama=blok["nama"], kelas=k, komponen=kom,
                                total=tot[j] if j < len(tot) else None, baris=blok["n"]))
            blok = None
    for n, l in enumerate(open(p, encoding="utf-8"), 1):
        l = l.rstrip("\n")
        if not l.strip() or l.startswith("#") or l.strip() == "dokumen lengkap":
            continue
        m = re.match(r"(hal|kategori|judul|kolom|kelas|untuk)\b\s*(.*)$", l)
        if m:
            tutup()
            k, v = m.group(1), m.group(2).strip()
            if k == "hal":
                hal = int(v)
            elif k == "kategori":
                kat, jud, untuk = v, "", ""
            elif k == "judul":
                jud = v
            elif k == "untuk":
                untuk = v
            elif k == "kolom":
                kolom = [x.strip() for x in v.split("|")]
            else:
                kelas = [x.strip() for x in v.split("|")]
        elif l.startswith("- "):
            tutup()
            q = [x.strip() for x in l[2:].split("|")]
            v = [nilai(x) for x in q[1:]]
            if len(v) > len(kolom):
                raise ValueError(f"{os.path.basename(p)}:{n} kolom {len(v)} > {len(kolom)}")
            grup = collections.OrderedDict()
            for j, x in enumerate(v):
                if x is None:
                    continue
                a = [y.strip() for y in kolom[j].split(">")]
                kl = a[0][6:] if a[0].startswith("kelas ") else ""
                km = a[-1] if not (kl and len(a) == 1) else "jumlah"
                grup.setdefault(kl, {})[km] = x
            nama, kl0 = (q[0].split("@", 1) + [""])[:2]
            for kl, g in grup.items():
                out.append(dict(halaman=hal, kategori=kat, judul=jud, nama=nama.strip(), kelas=kl or kl0.strip() or untuk or "Non-kelas",
                                komponen={c: x for c, x in g.items() if c != "jumlah"}, total=g.get("jumlah"), baris=n))
        elif l.startswith("= "):
            tutup()
            blok = dict(hal=hal, kat=kat, jud=jud, nama=l[2:].strip(), kelas=kelas, isi=collections.OrderedDict(), n=n)
        elif blok is not None:
            q = [x.strip() for x in l.split("|")]
            v = [nilai(x) for x in q[1:]]
            if len(v) != len(blok["kelas"]):
                raise ValueError(f"{os.path.basename(p)}:{n} {len(v)} nilai untuk {len(blok['kelas'])} kelas")
            blok["isi"][q[0]] = v
        else:
            raise ValueError(f"{os.path.basename(p)}:{n} baris tidak dikenal: {l}")
    tutup()
    return out


def lengkap(p):
    return any(l.strip() == "dokumen lengkap" for l in open(p, encoding="utf-8"))


def cek_jumlah(r):
    kom = [x["v"] for x in r["komponen"].values()]
    if r["total"] is None or not kom:
        return ""
    return "cocok" if sum(kom) == r["total"]["v"] else "beda"


def main(awalan=None, kerja=None):
    import struktur_tabel as ST
    for p in sorted(glob.glob(os.path.join(MAP, "*.txt"))):
        a = os.path.basename(p)[:-4]
        if awalan and a != awalan:
            continue
        R = baca(p)
        c = collections.Counter(cek_jumlah(r) or "tanpa pembanding" for r in R)
        print(f"== {a}: {len(R)} tarif, jumlah {dict(c)}, pudar {sum(bool(r['total'] and r['total']['pudar']) for r in R)}, ragu {sum(bool(r['total'] and r['total']['ragu']) for r in R)}")
        for r in R:
            if cek_jumlah(r) == "beda":
                print(f"  beda baris {r['baris']} hal {r['halaman']} {r['judul']} {r['nama']} [{r['kelas']}]: {r['total']['v']} vs {sum(x['v'] for x in r['komponen'].values())}")
        if not kerja:
            continue
        # tiap angka transkrip harus pernah dibaca mesin di halaman yang sama (sebanyak kemunculannya)
        per = collections.defaultdict(collections.Counter)
        for r in R:
            for x in [r["total"], *r["komponen"].values()]:
                if x and x["v"]:
                    per[r["halaman"]][x["v"]] += 1
        for hal, c in sorted(per.items()):
            g = glob.glob(os.path.join(kerja, f"{a}*|{hal}.json"))
            if not g:
                print("  halaman", hal, "belum ada OCR")
                continue
            M = collections.Counter()
            for b in ST.kotak(json.load(open(g[0], encoding="utf-8"))):
                for t in {b["t"], b["m"][0] if b["m"] else "", b["s"][0] if b["s"] else ""}:
                    for x in re.findall(r"\d[\d .,:]*", t):
                        d = re.sub(r"\D", "", re.sub(r"[.,]00\s*$", "", x.strip()))
                        if d:
                            M[int(d)] += 1
            kurang = {v: n - M[v] for v, n in c.items() if M[v] < n}
            print(f"  hal {hal}: {sum(c.values())} angka, tidak ditemukan di bacaan mesin: {sum(kurang.values())} -> {sorted(kurang.items())[:40]}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] != "-" else None, sys.argv[2] if len(sys.argv) > 2 else None)
