"""Nama baku v1.4: gabungkan konsep yang terpecah karena varian ejaan, awalan kategori, singkatan, dan daftar ganda, lalu
pisahkan konsep yang mencampur batas ukuran ("< 10" dan "> 10") (awal).

Masukan (hanya dibaca): eksperimen/nama_baku/out/{anggota,konsep,varian}.csv.gz (versi v1; tidak ditimpa karena
gold_pasangan_v1 disusun dari versi itu). Keluaran: eksperimen/nama_baku/out_v2/.

Nama inti (dibandingkan antar-konsep):
- kode dan angka sisa parser dibuang dulu (buang_kode): penomoran di awal ("1 4 .1 4 2 40 ..."), kode bertitik
  ("lb.lak.008"), kode kasus ("j-4-16-iii"), kode huruf+angka di tepi ("notht15"), kode akhir ("lab-46"), harga di akhir
  ("215 000", "26-500"); angka bermakna (2 jam, 5 cm, 64 slice, b12, ns1) tetap.
- nama pusat konsep tanpa konteks bagian; tanda baca -> spasi; kata pengisi (tindakan, pemeriksaan, tarif, biaya,
  operasi, pelayanan) dibuang; awalan kategori di depan nama (laboratorium, lab, kimia klinik, kimia darah,
  hematologi, imunologi, serologi, mikrobiologi, patologi klinik, fungsi/faal hati, fungsi/faal ginjal) dibuang;
  kepanjangan singkatan dibuang (deret kata yang huruf awalnya membentuk singkatan 3-6 huruf di nama yang sama,
  mis. "sgpt serum glutamic pyruvic transaminase" -> "sgpt"); kata yang berulang dibuang.
- tiap kata dinormalkan: ph->f, th->t, kh->k, ch->k, oe->u, ae->e, x->ks, q->k, y->i, ce/ci->se/si, c lain->k, huruf
  ganda dirapatkan, -cti/-ctie/-ctio/-ction -> -ksi, -gram -> -grafi, tio->sio, -ion->-io, -sio->-si (sectie = sectio = section = seksio),
  akhiran -e dibuang pada kata > 5 huruf;
  kata berangka tidak diubah.
Dua konsep sama bila kata intinya berpasangan satu-satu: kata sama persis, atau (kata >= 7 huruf) beda tepat satu huruf
VOKAL (caesaria = caesarea, kolesterol = kolestrol); kata < 7 huruf harus sama persis (ilium != ileum, keloid != koloid).
Kunci kedua: kata inti tanpa spasi (ct scan = ctscan); untuk nama < 6 huruf hurufnya harus persis sama (lpb != l.ppb).
Penggabungan (union-find, dari konsep dengan RS terbanyak) HANYA bila lolos penjaga (bangun_nama_baku.tolak) pada nama
inti. Bila kedua konsep muncul di dokumen yang sama, dokumen itu dianggap KONFLIK bila keduanya ada di halaman yang
sama tanpa satu pun harga yang sama (dua layanan berdampingan di satu tabel). Harga yang sama (daftar ganda, mis. "SGPT"
hlm. 34 dan "Pemeriksaan SGPT" hlm. 25, keduanya Rp 42.000) atau halaman yang berbeda (layanan yang sama di tabel lain,
mis. SGPT di Medical Check Up) bukan konflik. Penggabungan ditolak bila konflik terjadi di >= 30% dokumen bersama
(satu dokumen ganjil di antara 17 tidak menahan "Vena Seksi" dan "Vena Sectie"). Konsep generik (nama | bagian) tidak
digabung lintas bagian.
Langkah 0 (sebelum penggabungan): anggota konsep v1 yang DITOLAK penjaga terbaru terhadap pusat konsepnya dilepas
menjadi konsep sendiri (id <konsep v1>-L<n>). Ini terjadi setelah penjaga diperbarui (mis. 'lat' -> 'lateral', sehingga
'femur ap' tidak lagi bersatu dengan 'femur ap lat'). Daftarnya: out_v2/lepas_penjaga.csv.

Batas ukuran (v1.3, batas_ukuran.py). Sampai v1.2 tanda < dan > dibuang saat nama dibandingkan, dan ≤ ≥ sudah hilang sejak nama
dinormalkan, jadi "Angkat jahitan < 10" bisa satu konsep dengan "> 10".
- perbarui_kunci: baris yang tandanya hilang diberi kunci baru yang memuat < atau > ("lepas jahitan < 10").
- pisahkan_batas: konsep v1 dipecah menurut batasnya. Pecahan dengan RS terbanyak memakai id lama; yang lain <konsep>-T<n>.
  Nama tanpa tanda juga berdiri sendiri: "Amputasi 1 jari" bukan "Amputasi > 1 jari", dan tanda yang hilang tidak ditebak.
- gabungkan: penggabungan ejaan hanya di antara konsep dengan batas yang sama.
Pembagian v1.2 dihitung ulang di skrip ini sebagai pembanding: konsep yang batasnya tidak bercampur harus tetap sama persis
(diperiksa dengan assert). Konsep yang pecah: out_v2/pisah_batas.csv.

Kode item (v1.4, pilot/config/awalan_kode_item.txt): sebagian buku tarif menulis nomor item di nama ("PPMPK90 Kreatinin", "LAB 12
G6PD"). Kodenya dilepas dari kunci, sehingga barisnya masuk ke konsep layanannya. Baris yang isinya kode saja ("NOJW04", "P-8-07-II")
tidak punya konsep dan tidak masuk graf: out_v2/kode_item_dibuang.csv. nama_asli dan dataset tidak diubah.
Pemakaian: python -I eksperimen/nama_baku/gabung_ejaan.py
"""
import multiprocessing as mp
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "acuan_normalisasi"))
from bangun_nama_baku import bersih, kunci_nama, tolak  # noqa: E402
from batas_ukuran import kode_batas, tanda_baku  # noqa: E402
from normalisasi import norm_name_v2  # noqa: E402
import bangun_acuan as BA  # noqa: E402
from ambil_nama_pendek import PENDEK_LAB  # noqa: E402  (pilot/src, lewat bangun_nama_baku)

IN = os.path.join(HERE, "out")
OUT = os.path.join(HERE, "out_v2")
PENGISI = {"tindakan", "pemeriksaan", "tarif", "biaya", "operasi", "pelayanan"}
AWALAN = sorted((tuple(x.split()) for x in ["laboratorium", "lab", "kimia klinik", "kimia darah", "hematologi", "imunologi",
                                           "imunoserologi", "serologi", "mikrobiologi", "patologi klinik", "fungsi hati",
                                           "faal hati", "fungsi ginjal", "faal ginjal"]), key=len, reverse=True)
VOKAL = set("aeiou")
# sisa nama yang terlalu umum untuk berdiri sendiri: awalan kategori tidak dibuang bila yang tersisa hanya kata ini
SISA_UMUM = {"rutin", "lengkap", "sederhana", "sedang", "besar", "kecil", "khusus", "analyzer", "analizer", "manual",
             "otomatis", "paket", "darah", "urine", "urin", "feses", "cairan", "lainnya", "lain", "biasa", "umum", "cito"}


def kata_fonetik(t):
    if re.search(r"\d", t) or re.fullmatch(r"[ivx]+", t):    # angka dan angka Romawi tidak diubah (iii tetap iii)
        return t
    t = re.sub(r"cti(e|o|on)?$", "ksi", t)      # sectie = secti = sectio = section -> seksi; punctie -> punksi
    t = re.sub(r"(?<=...)gram$", "grafi", t)    # elektrokardiogram = elektrokardiografi, mammogram = mamografi
    for a, b in [("ph", "f"), ("th", "t"), ("kh", "k"), ("ch", "k"), ("oe", "u"), ("ae", "e"), ("x", "ks"), ("q", "k"), ("y", "i")]:
        t = t.replace(a, b)
    t = re.sub(r"c(?=[ei])", "s", t)
    t = t.replace("c", "k")
    t = re.sub(r"(.)\1+", r"\1", t)
    t = t.replace("tio", "sio")
    t = re.sub(r"ion$", "io", t)
    t = re.sub(r"sio$", "si", t)
    if len(t) > 5 and t.endswith("e"):
        t = t[:-1]
    return t


SATUAN = {"jam", "hari", "kali", "menit", "detik", "cm", "mm", "ml", "cc", "lembar", "posisi", "parameter", "gram", "gr", "mg",
          "minggu", "bulan", "tahun", "porsi", "buah", "sesi", "slice", "film", "lapang", "titik", "lokasi", "jari", "ruas",
          "kantong", "unit", "botol", "ampul", "tablet", "kapsul", "orang", "pasien", "km", "kg", "liter", "lt", "x"}


def _penomoran(t):
    return bool(re.fullmatch(r"[\d.,:;\-)(/]+", t) or re.fullmatch(r"[a-z][.)]", t) or re.fullmatch(r"[ivx]+[.)]", t))


_AWALAN = "|".join(sorted((w for ln in open(os.path.join(ROOT, "pilot", "config", "awalan_kode_item.txt"), encoding="utf-8")
                           if not ln.startswith("#") for w in ln.split()), key=len, reverse=True))
_RX_KODE_MENEMPEL = re.compile(rf"(?:{_AWALAN})[.\-]{{0,2}}\d{{1,3}}(?:\.\d{{1,2}})*[.)]?")      # ppmpk90, okl.06, em.02.1
_RX_KODE_TERPISAH = re.compile(rf"(?:{_AWALAN})[.\-]?")                                       # lab 12
_RX_KODE_CBG = re.compile(r"\W*(?=[^\d]*\d)[a-z]{1,2}(?:\s?-\s?[a-z\d]{1,3}){3}\W*")           # kode INA-CBG telanjang: p-8-07-ii


# "H. Pylori", "E. coli": huruf itu singkatan nama kuman, bukan huruf daftar
KUMAN = {"pylori", "pylory", "pilori", "phylori", "pyilori", "coli", "typhi", "typhii", "tuberculosis", "difficile", "pertussis", "histolytica", "gonorrhoeae", "influenzae"}


def awalan_kode(toks):
    """Banyaknya kata di depan yang berupa kode item buku tarif ("ppmpk90", "lab 12"); 0 bila bukan kode ("ok 3 jam", "tk. 1 dan 2")."""
    t = re.sub(r"^\W+", "", toks[0]) if toks else ""
    n = 1 if _RX_KODE_MENEMPEL.fullmatch(t) else 0
    if not n and len(toks) > 1 and _RX_KODE_TERPISAH.fullmatch(t) and re.fullmatch(r"\d{1,3}[.)]?", toks[1]):
        n = 2
    return 0 if n and len(toks) > n and (toks[n] in SATUAN or toks[n] in {"dan", "s", "sd", "s/d", "-", "/", "%"}) else n


def _berarti(t):
    """Kata pendek yang masih nama: dua huruf atau lebih, atau huruf dengan angka ("g6pd", "t3")."""
    return len(re.sub(r"[^a-z]", "", t)) >= 2 or bool(re.fullmatch(r"[a-z]\d{1,2}", t))


def hanya_kode(nama):
    """Nama yang isinya kode item saja ("NOJW04", "LAB 118", "P-8-07-II"), tanpa nama layanan."""
    toks = str(nama).lower().split()
    n = awalan_kode(toks)
    return bool(_RX_KODE_CBG.fullmatch(" ".join(toks))) or (n > 0 and not any(_berarti(t) for t in toks[n:]))


def _kode(t, posisi_tepi):
    if re.fullmatch(r"[a-z]{1,6}(?:\.[a-z]{1,6})*\.\d{2,4}", t):          # gm.68, kk.14, lb.lak.008
        return True
    if re.fullmatch(r"[a-z]{1,3}(?:-[0-9ivx]{1,4}){2,}", t):               # j-4-16-iii, u-3-11-0, n-1-12-1
        return True
    return posisi_tepi and bool(re.fullmatch(r"[a-z]{5,}\d{2,}", t))      # notht15, pdrdb102 (hanya di awal/akhir nama)


def buang_kode(toks):
    """Indeks kata yang dipertahankan setelah kode dan angka sisa parser dibuang (kata dalam huruf kecil).

    Dibuang: awalan kode item (awalan_kode_item.txt: "ppmpk90", "lab 12"), penomoran di awal ("1 4 .1 4 2 40", "a.", "iv."; angka sebelum satuan seperti "2 jam" tetap), kode bertitik,
    kode kasus berantai, kode huruf+angka panjang di awal/akhir, kode akhir tiga huruf ("lab-46", "fis-11"), dan harga
    yang terbawa di akhir ("215 000", "26-500", "247.00 0 r p"). Bila tak tersisa kata huruf >= 3, nama tidak diubah."""
    n = len(toks)
    keep = list(range(n))
    j = awalan_kode(toks)
    while j < n - 1 and toks[j + 1] not in KUMAN and (_penomoran(toks[j]) or (re.fullmatch(r"[ivx]+", toks[j]) and _penomoran(toks[j + 1]))):
        j += 1
    if j > 0 and j < n and toks[j] in SATUAN and re.search(r"\d", toks[j - 1]):
        j -= 1                                                            # "2 jam pp": angka sebelum satuan tetap
        if j > 1 and toks[j - 1] == "-" and toks[j - 2].isdigit():        # "1 - 2 tahun"
            j -= 2
    elif j > 0 and j < n and re.fullmatch(r"(?:\d[.)])?\d{1,3}-\d{1,4}", toks[j - 1]):
        j -= 1                                                            # "1-30 kuisioner": rentang jumlah tetap
    keep = keep[j:]
    keep = [i for i in keep if not _kode(toks[i], i in (keep[0], keep[-1]) if keep else False)]
    for _ in range(4):                                                    # harga dan sisa "rp" di akhir nama
        if len(keep) < 2:
            break
        a, b = toks[keep[-2]], toks[keep[-1]]
        if b == "p" and a == "r" and len(keep) >= 3 and re.search(r"\d", toks[keep[-3]]):
            keep = keep[:-2]
        elif b in {"rp", "rp.", "r", "p"} and re.search(r"\d", a):
            keep.pop()
        elif re.fullmatch(r"0{3}", b) and re.fullmatch(r"\d{1,3}", a):
            keep = keep[:-2]
        elif re.fullmatch(r"\d{1,3}(?:[.,:\-]\d{3})+", b):
            keep.pop()
        elif re.fullmatch(r"\d", b) and re.fullmatch(r"\d{1,3}[.,]\d{2}", a):
            keep = keep[:-2]
        elif re.fullmatch(r"[a-z]{3}-\d{2}", b):
            keep.pop()
        else:
            break
    if not any(re.fullmatch(r"[a-z]{3,}", toks[i]) for i in keep):
        m = awalan_kode(toks)                                             # "lab 12 g6pd" -> "g6pd"
        return list(range(m, n)) if m and any(_berarti(t) for t in toks[m:]) else list(range(n))
    return keep


def bersihkan_tampil(s):
    """Nama tampil/nama baku tanpa kode dan angka sisa parser (huruf besar-kecil asli dipertahankan)."""
    if not isinstance(s, str):
        return s
    t = s.split()
    return " ".join(t[i] for i in buang_kode([w.lower() for w in t])) or s


def tanpa_awalan_kode(nama):
    """Nama tanpa awalan kode item saja ("lab 12 g6pd" -> "g6pd"); penomoran dan sisanya tidak diubah."""
    t = nama.split()
    return " ".join(t[awalan_kode([w.lower() for w in t]):]) or nama


def unik(xs):
    out = []
    for x in xs:
        if x not in out:
            out.append(x)
    return out


def buang_kepanjangan(toks):
    """Buang deret kata yang huruf awalnya membentuk singkatan (3-6 huruf) yang ada di nama yang sama."""
    for i, t in enumerate(toks):
        if not (3 <= len(t) <= 6 and t.isalpha()):
            continue
        k = len(t)
        for j in range(len(toks) - k + 1):
            if j <= i < j + k:
                continue
            run = toks[j:j + k]
            if all(w.isalpha() and len(w) > 1 for w in run) and "".join(w[0] for w in run) == t:
                return toks[:j] + toks[j + k:]
    return toks


def inti(nama):
    """Kata inti nama (sebelum normalisasi bunyi): tanpa bagian, pengisi, awalan kategori, kepanjangan singkatan."""
    mentah = nama.split(" | ")[0].lower().split()
    bersih = " ".join(mentah[i] for i in buang_kode(mentah))
    toks = [w for w in re.findall(r"[a-z0-9]+", bersih) if w not in PENGISI]
    for aw in AWALAN:
        if len(toks) > len(aw) and tuple(toks[:len(aw)]) == aw:
            sisa = toks[len(aw):]
            if any(w not in SISA_UMUM and not w.isdigit() for w in sisa):    # "hematologi rutin" tetap utuh
                toks = sisa
            break
    wakil, lihat = [], set()
    for w in buang_kepanjangan(toks):      # satu kata mentah per bunyi (seksio dan sectio dihitung sekali)
        f = kata_fonetik(w)
        if f not in lihat:
            lihat.add(f)
            wakil.append(w)
    return wakil


def fon(toks):
    return [kata_fonetik(w) for w in toks]


def selaraskan(ia, ib):
    """Ganti kata ib dengan pasangan ejaannya di ia (kolestrol -> kolesterol) supaya penjaga hanya melihat beda nyata."""
    fa, pakai, out = fon(ia), set(), []
    for w in ib:
        f = kata_fonetik(w)
        j = next((i for i, x in enumerate(fa) if i not in pakai and mirip_kata(x, f)), None)
        if j is None:
            out.append(w)
        else:
            pakai.add(j)
            out.append(ia[j])
    return out


def rapat_sama(ia, ib):
    """Hanya beda spasi: bunyi tanpa spasi sama; untuk nama pendek (< 6 huruf) hurufnya harus persis sama (lpb != l.ppb)."""
    ra, rb = "".join(fon(ia)), "".join(fon(ib))
    if ra != rb or len(ra) < 3:
        return False
    angka = lambda ts: sorted(t for t in ts if re.search(r"\d", t))  # noqa: E731
    if angka(ia) != angka(ib):              # "1 5" bukan "15" (aff hecting 1-5 != aff hecting >15)
        return False
    return len(ra) >= 6 or "".join(ia) == "".join(ib)


def alasan_penjaga(ia, ib):
    if "".join(ia) == "".join(ib):          # hanya beda spasi
        return ""
    return tolak(" ".join(ia), " ".join(selaraskan(ia, ib)))


def skelet(w):
    return w if len(w) < 6 or any(c.isdigit() for c in w) else w[0] + "".join(c for c in w[1:] if c not in VOKAL)


def mirip_kata(a, b):
    """Sama persis, atau beda tepat satu huruf vokal: ganti (kata >= 7 huruf) atau sisip/hapus (kata terpanjang >= 7)."""
    if a == b:
        return True
    if max(len(a), len(b)) < 7 or min(len(a), len(b)) < 6 or re.search(r"\d", a + b):
        return False
    if len(a) == len(b):
        if len(a) < 7:                       # ganti vokal hanya pada kata >= 7 huruf (keloid != koloid)
            return False
        d = [(x, y) for x, y in zip(a, b) if x != y]
        return len(d) == 1 and d[0][0] in VOKAL and d[0][1] in VOKAL
    if abs(len(a) - len(b)) == 1:
        s, lg = (a, b) if len(a) < len(b) else (b, a)
        return any(lg[i] in VOKAL and lg[:i] + lg[i + 1:] == s for i in range(len(lg)))
    return False


def cocok(ta, tb):
    """Kata inti (hasil fon) berpasangan satu-satu menurut mirip_kata."""
    if len(ta) != len(tb):
        return False
    sisa = list(tb)
    for w in sorted(ta, key=len, reverse=True):
        j = next((i for i, x in enumerate(sisa) if mirip_kata(w, x)), None)
        if j is None:
            return False
        sisa.pop(j)
    return True


def sama(a, b):
    """Dua nama dianggap layanan yang sama oleh aturan ejaan dan batas ukuran (tanpa cek dokumen)."""
    if kode_batas(a) != kode_batas(b):
        return False
    ia, ib = inti(a), inti(b)
    fa, fb = fon(ia), fon(ib)
    ok = cocok(fa, fb) or rapat_sama(ia, ib)
    return ok and not alasan_penjaga(ia, ib)


def kunci_inti(k):
    """Bunyi kata inti + batas ukuran: kunci untuk mencari konsep dengan nama yang hanya beda ejaan."""
    b = kode_batas(k)
    return " ".join(fon(inti(k))) + (" #" + b if b else "")


def lepas_ditolak(A):
    """Langkah 0: lepas anggota yang ditolak penjaga terhadap pusat konsepnya (selain karena batas ukuran: pisahkan_batas)."""
    A = A.copy()
    A["konsep_id_v1"] = A.konsep_id
    pus = A[A.skor_tempel.isna()].set_index("konsep_id").kunci
    mem = A.skor_tempel.notna().to_numpy()
    why = np.array([""] * len(A), dtype=object)
    why[mem] = [tolak(k.split(" | ")[0], pus[c].split(" | ")[0]) for k, c in zip(A.kunci[mem], A.konsep_id[mem])]
    lepas = np.array([bool(w) and not w.startswith("batas ukuran") for w in why])
    A.loc[lepas, "konsep_id"] = A.konsep_id[lepas] + "-L" + pd.Series(np.arange(lepas.sum()), index=A.index[lepas]).astype(str)
    A.loc[lepas, "skor_tempel"] = np.nan
    L0 = A.loc[lepas, ["kunci", "konsep_id_v1", "konsep_id", "n_rs", "n_baris"]].assign(
        pusat_v1=A.konsep_id_v1[lepas].map(pus).to_numpy(), alasan=why[lepas])
    return A, L0


def tanpa_kode(nn):
    """Nama ternormalisasi tanpa kode item dan penomoran. Satu angka atau satu huruf di depan bisa berarti ("2 sisi", "v. jugularis",
    "h. pylori"), jadi dibiarkan."""
    t = nn.split()
    ix = buang_kode(t)
    return nn if not t or ix == list(range(1, len(t))) and re.fullmatch(r"\d+|[a-z][.)]", t[0]) else " ".join(t[i] for i in ix)


def tarif_diganti():
    """tarif_id dataset v2 yang namanya keliru (nama pendek tertukar judul di atasnya); digantikan baris pilot/out/nama_pendek/."""
    p = os.path.join(ROOT, "pilot", "out", "nama_pendek", "tarif_nama_pendek.csv.gz")
    P = pd.read_csv(p, usecols=["kelompok", "menggantikan"]).dropna()
    return {t for x in P.menggantikan[P.kelompok == "siap_pakai"] for t in x.split("|")}


def perbarui_kunci(A, V, hal):
    """Kunci baris dibuat ulang bila (1) tandanya hilang saat normalisasi (≤ ≥ ˂ ˃ « »): ditulis < atau >; (2) namanya membawa kode item
    atau penomoran ("ppmpk90 kreatinin" -> "kreatinin"). Kunci baru yang sudah ada mengikuti konsepnya; yang belum ada ikut konsep kunci
    lamanya dulu (pisahkan_batas memisahkan batas yang berbeda). Kunci lama tanpa baris dibuang. Baris yang isinya kode saja tidak diberi
    konsep. Pengaman: bila dua nama berkode di satu halaman menjadi sama padahal harganya tidak ada yang sama, kodenya dipertahankan.
    -> (A, V, topeng baris bertanda, topeng baris berkode, topeng baris kode saja)"""
    A, V = A.copy(), V.copy()
    u = [n for n in V.nama_asli.dropna().unique() if re.search("[≤≥˂˃«»‹›]", n)]
    tanda = V.nama_asli.isin({n for n in u if tanda_baku(n) != n and kode_batas(n)}) & V.kunci.notna()
    saja = V.nama_asli.isin({n for n in V.nama_asli.dropna().unique() if hanya_kode(n)}) & V.kunci.notna()
    T = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "judul_bersih", "bagian_kanonik"]).fillna("").set_index("tarif_id").loc[V.tarif_id]
    nn = V.nama_norm_v2.copy()
    nn[tanda] = [norm_name_v2(tanda_baku(n), j)[0] for n, j in zip(V.nama_asli[tanda], T.judul_bersih[tanda.to_numpy()])]
    bersih_ = {x: tanpa_kode(x) for x in nn.dropna().unique()}
    berkode = nn.map(bersih_).ne(nn) & V.kunci.notna() & ~saja
    lama = V.kunci.copy()

    def pasang(m, n):
        V.loc[m, "nama_norm_v2"] = n[m]
        V.loc[m, "kunci"] = [kunci_nama(a, b, k) for a, b, k in zip(n[m], T.bagian_kanonik[m.to_numpy()], V.kategori_std_v2[m])]
    pasang(tanda, nn)
    asal, nn0 = V.kunci.copy(), V.nama_norm_v2.copy()
    pasang(berkode, nn.map(bersih_))
    # pemeriksaan bernama pendek: "t4 tindakan", "lab 97 t4", dan "pemeriksaan t4" satu kunci dengan "T4" di lapisan nama pendek
    pendek = {x: "".join(inti(x)).upper() for x in V.nama_norm_v2[~saja].dropna().unique() if len(x) <= 40}
    pendek = V.nama_norm_v2.map({x: k.lower() + " | laboratorium" for x, k in pendek.items() if k in PENDEK_LAB}).where(V.kunci.notna() & ~saja)
    V["kunci"] = pendek.fillna(V.kunci)
    berkode |= pendek.notna()
    berkode &= (V.kunci != asal) & (V.kunci != "")
    X = pd.DataFrame(dict(d=V.dokumen_id, h=V.tarif_id.map(hal), k=V.kunci, a=asal, harga=V.harga, m=berkode)).dropna(subset=["k"])
    X = X[X.k.isin(set(V.kunci[berkode & pendek.isna()]))]
    X = X[X.groupby(["d", "h", "k"]).a.transform("nunique") > 1]
    bentrok = [(d, h, k) for (d, h, k), g in X.groupby(["d", "h", "k"]) if not set.intersection(*g.groupby("a").harga.agg(set))]
    tahan = berkode & pd.MultiIndex.from_arrays([V.dokumen_id, V.tarif_id.map(hal), V.kunci]).isin(bentrok)
    kb = V.nama_asli[V.kunci.isin(set(V.kunci[berkode]))].map(lambda n: kode_batas(n) if isinstance(n, str) else "")
    tahan |= berkode & V.kunci.isin(set(kb.groupby(V.kunci[kb.index]).nunique().loc[lambda x: x > 1].index))      # batasnya jadi tidak tunggal
    V["kunci"], V["nama_norm_v2"] = V.kunci.where(~tahan & (V.kunci != ""), asal), V.nama_norm_v2.where(~tahan, nn0)
    berkode &= ~tahan
    V.loc[saja | V.tarif_id.isin(tarif_diganti()), ["kunci", "konsep_id"]] = np.nan
    m = (V.kunci != lama) & V.kunci.notna()
    P = pd.DataFrame(dict(lama=lama[m], baru=V.kunci[m])).value_counts().reset_index(name="n")
    ada = V.kunci.value_counts()
    pos = dict(zip(A.kunci, A.index))
    tambah = []
    for r in P.drop_duplicates("baru").itertuples():          # asal kunci baru: kunci lama dengan baris terbanyak
        if r.baru in pos:
            continue
        x = A.loc[pos[r.lama]].copy()
        x["kunci"], x["nama_konsep"] = r.baru, r.baru.split(" | ")[0]
        x["skor_tempel"] = 1.0 if np.isnan(x.skor_tempel) else x.skor_tempel
        tambah.append(x)
    A = pd.concat([A, pd.DataFrame(tambah)], ignore_index=True)
    kena_konsep = set(A.konsep_id_v1[A.kunci.isin(set(P.lama) | set(P.baru))])
    A = A[A.kunci.isin(ada.index)].reset_index(drop=True)
    kena = A.kunci.isin(set(P.lama) | set(P.baru))
    hit = V[V.kunci.isin(set(A.kunci[kena]))].groupby("kunci").agg(n_rs=("rs_id", "nunique"), n_baris=("tarif_id", "size"))
    A.loc[kena, ["n_rs", "n_baris"]] = hit.reindex(A.kunci[kena]).to_numpy()
    hilang = set(A.konsep_id) - set(A.konsep_id[A.skor_tempel.isna()])                 # pusatnya hilang: anggota terbaik menggantikan
    for _, g in A[A.konsep_id.isin(hilang)].groupby("konsep_id"):
        A.loc[_terbaik(g), "skor_tempel"] = np.nan
    print(f"kunci diperbarui: bertanda {int(tanda.sum()):,}, berkode {int(berkode.sum()):,} baris (ditahan karena bentrok {int(tahan.sum()):,}), kode saja {int(saja.sum()):,}", flush=True)
    return A, V, tanda, berkode, saja, kena_konsep


def _terbaik(g):
    """Indeks anggota dengan RS terbanyak, kata paling bersih, lalu nama terpendek (aturan nama baku v1)."""
    nama = g.kunci.str.split(" | ", regex=False).str[0]
    return pd.DataFrame(dict(r=-g.n_rs, b=-nama.map(bersih), p=nama.str.len())).sort_values(["r", "b", "p"], kind="stable").index[0]


def batas_kunci(V):
    """Batas ukuran per kunci, dibaca dari nama asli (rentang "> 5 - 10" kehilangan garisnya di kunci)."""
    u = V.loc[V.kunci.notna(), ["kunci", "nama_asli"]].drop_duplicates()
    u["b"] = u.nama_asli.map(kode_batas)
    ganda = u.groupby("kunci").b.nunique()
    assert (ganda == 1).all(), f"kunci dengan lebih dari satu batas: {list(ganda.index[ganda > 1][:5])}"
    return dict(zip(u.kunci, u.b))


def pisahkan_batas(A, V):
    """Konsep dipecah menurut batas ukuran anggotanya. Pecahan dengan RS terbanyak memakai id lama; yang lain <konsep>-T<n>
    dengan pusat sendiri."""
    A = A.copy()
    A["batas"] = A.kunci.map(batas_kunci(V))
    campur = A.groupby("konsep_id").batas.transform("nunique") > 1
    rs = V[V.kunci.isin(set(A.kunci[campur]))].groupby("kunci").rs_id.agg(set)
    n = 0
    for kid, g in A[campur].groupby("konsep_id", sort=False):
        pusat = g.index[g.skor_tempel.isna()][0]
        bagian = [list(h.index) for _, h in g.groupby("batas", sort=False)]
        urut = sorted(bagian, key=lambda ix: (-len(set().union(*[rs[k] for k in A.kunci[ix]])), pusat not in ix, ix[0]))
        antre = [(ix, j == 0) for j, ix in enumerate(urut)]                  # (anggota, memakai id lama)
        while antre:
            ix, id_lama = antre.pop(0)
            p = pusat if pusat in ix else _terbaik(A.loc[ix])
            keluar = [i for i in ix if p not in (pusat, i) and tolak(A.kunci[i].split(" | ")[0], A.kunci[p].split(" | ")[0])]
            A.loc[p, "skor_tempel"] = np.nan
            if not id_lama:
                A.loc[[i for i in ix if i not in keluar], "konsep_id"] = f"{kid}-T{n}"
                n += 1
            if keluar:                                                       # tidak cocok dengan pusat barunya: berdiri sendiri
                antre.append((keluar, False))
    return A, set(A.konsep_id_v1[campur])


def tabel_konsep(A, C, V, berubah=()):
    """Ringkasan per konsep. Nama konsep v1 dipakai apa adanya, kecuali untuk konsep yang anggotanya berubah: namanya dipilih lagi
    dari anggota yang tersisa (aturan v1) supaya tandanya sesuai isinya."""
    st = A.groupby("konsep_id").agg(n_kunci=("kunci", "size"), n_baris=("n_baris", "sum"),
                                    alias=("kunci", lambda x: " ;; ".join(sorted(x)))).reset_index()
    info = C[["konsep_id", "nama_baku", "nama_tampil", "kategori", "generik"]].set_index("konsep_id")
    lama = st.konsep_id.isin(info.index) & ~st.konsep_id.isin(A.konsep_id[A.konsep_id_v1.isin(berubah)])
    G = A[A.konsep_id.isin(set(st.konsep_id[~lama]))]
    ix = [_terbaik(h) for _, h in G.groupby("konsep_id")]
    B = A.loc[ix, ["konsep_id", "kunci", "kategori", "konsep_id_v1"]].set_index("konsep_id")
    B["nama_baku"] = B.kunci.str.split(" | ", regex=False).str[0]
    asli = V[V.kunci.isin(set(B.kunci[B.konsep_id_v1.isin(berubah)]))].groupby("kunci").nama_asli.agg(lambda x: x.mode().iat[0])
    B["nama_tampil"] = B.kunci.map(asli).fillna(B.nama_baku)          # anggota yang dilepas penjaga (-L) tetap memakai kuncinya
    B["generik"] = B.kunci.str.contains(" | ", regex=False)
    singkat = B.kunci.map({k.lower() + " | laboratorium": n for k, n in PENDEK_LAB.items()})
    B["nama_tampil"], B["kategori"] = singkat.fillna(B.nama_tampil), B.kategori.mask(singkat.notna(), "Laboratorium")
    info = pd.concat([info[info.index.isin(st.konsep_id[lama])], B[["nama_baku", "nama_tampil", "kategori", "generik"]]])
    C = st.merge(info, left_on="konsep_id", right_index=True, how="left")
    C["n_rs"] = C.konsep_id.map(V.dropna(subset=["konsep_id"]).groupby("konsep_id").rs_id.nunique()).fillna(0).astype(int)
    return C


def gabungkan(A, C, V, hal):
    """Penggabungan konsep yang namanya hanya beda ejaan, di antara konsep dengan batas ukuran yang sama. -> (peta id, C, log)"""
    # harga dan halaman per (konsep, dokumen): untuk membedakan daftar ganda (harga sama) dari layanan lain di dokumen yang sama
    trip = {}
    for k, d, h, pg in zip(V.konsep_id, V.dokumen_id, V.harga, V.tarif_id.map(hal)):
        if isinstance(k, str):
            e = trip.setdefault(k, {}).setdefault(d, [set(), set()])
            e[0].add(h)
            e[1].add(pg)
    pusat = A[A.skor_tempel.isna()].set_index("konsep_id")                  # kunci pusat per konsep
    C["pusat_kunci"] = C.konsep_id.map(pusat.kunci)
    C["batas"] = C.konsep_id.map(pusat.batas)
    C = C.dropna(subset=["pusat_kunci"]).sort_values(["n_rs", "n_baris"], ascending=False).reset_index(drop=True)
    C["generik_kunci"] = C.pusat_kunci.str.contains(" | ", regex=False)
    C["inti"] = C.pusat_kunci.map(inti)
    C["fon"] = C.inti.map(fon)
    C["ttd"] = C.fon.map(lambda ts: " ".join(sorted(set(skelet(w) for w in ts))))
    C["rapat"] = C.fon.map(lambda ts: "".join(ts))
    C["dibersihkan"] = [" ".join(i) != " ".join(re.findall(r"[a-z0-9]+", p.split(" | ")[0].lower())) for i, p in zip(C.inti, C.pusat_kunci)]

    induk = {k: k for k in C.konsep_id}
    grup_trip = {k: trip.get(k, {}) for k in C.konsep_id}
    nama_grup = dict(zip(C.konsep_id, C.pusat_kunci))
    inti_of = dict(zip(C.konsep_id, C.inti))
    fon_of = dict(zip(C.konsep_id, C.fon))
    bersih_of = dict(zip(C.konsep_id, C.dibersihkan))

    def akar(x):
        while induk[x] != x:
            induk[x] = induk[induk[x]]
            x = induk[x]
        return x

    def bentrok(ra, rb):
        """'' bila di tiap dokumen bersama ada harga yang sama (daftar ganda) atau halamannya berbeda (tabel lain)."""
        da, db = grup_trip[ra], grup_trip[rb]
        if len(da) > len(db):
            da, db = db, da
        co = [d for d in da if d in db]
        konflik = sum(1 for d in co if not (da[d][0] & db[d][0]) and (da[d][1] & db[d][1]))
        if konflik and konflik >= 0.3 * len(co):
            return "muncul di halaman yang sama dengan harga berbeda", len(co)
        return "", len(co)

    def gabung(ra, rb):
        induk[rb] = ra
        g = dict(grup_trip[ra])
        for d, (s_, p_) in grup_trip[rb].items():
            a_ = g.get(d, [set(), set()])
            g[d] = [a_[0] | s_, a_[1] | p_]
        grup_trip[ra] = g

    log = []
    for kol in ["ttd", "rapat"]:
        sub = C[~C.generik_kunci & (C.rapat.str.len() >= 3)]
        for (key, _), g in sub.groupby([kol, "batas"], sort=False):
            if len(g) < 2:
                continue
            ids = list(g.konsep_id)          # sudah urut RS terbanyak
            wakil = []                       # konsep pertama tiap sub-kelompok di dalam grup ini
            for b in ids:
                cocok_ke = None
                for r in wakil:
                    ra, rb = akar(r), akar(b)
                    if ra == rb:
                        cocok_ke = r
                        break
                    sama_kata = cocok(fon_of[r], fon_of[b]) if kol == "ttd" else rapat_sama(inti_of[r], inti_of[b])
                    if not sama_kata:
                        continue
                    why = alasan_penjaga(inti_of[r], inti_of[b])
                    nco = 0
                    if not why:
                        why, nco = bentrok(ra, rb)
                    jenis = ("ejaan sama" if fon_of[r] == fon_of[b] or sorted(fon_of[r]) == sorted(fon_of[b]) else "ejaan mirip (vokal)") if kol == "ttd" else "tanpa spasi"
                    log.append(dict(kunci=key, jenis_kunci=jenis, konsep_a=ra, nama_a=nama_grup[r], konsep_b=rb, nama_b=nama_grup[b],
                                    inti_a=" ".join(inti_of[r]), inti_b=" ".join(inti_of[b]),
                                    dibersihkan=bool(bersih_of[r] or bersih_of[b]), dokumen_bersama=nco,
                                    digabung=not why, alasan_tolak=why))
                    if not why:
                        gabung(ra, rb)
                        cocok_ke = r
                    break
                if cocok_ke is None:
                    wakil.append(b)
    peta = {k: akar(k) for k in induk}
    return peta, C, log


_DATA = {}


def _tugas(nama):
    return gabungkan(*_DATA[nama])


def _ukur(kol, nama):
    return BA.ukur(_DATA["V"], kol, nama=nama)


def main():
    os.makedirs(OUT, exist_ok=True)
    A0 = pd.read_csv(os.path.join(IN, "anggota.csv.gz"))
    C0 = pd.read_csv(os.path.join(IN, "konsep.csv.gz"))
    V0 = pd.read_csv(os.path.join(IN, "varian.csv.gz"), low_memory=False)
    V0["konsep_id_v1"] = V0.konsep_id
    hal = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), usecols=["tarif_id", "halaman"],
                      low_memory=False).set_index("tarif_id").halaman
    pasang = lambda A, V: V.assign(konsep_id=V.kunci.map(A.set_index("kunci").konsep_id).fillna(V.konsep_id))  # noqa: E731
    A0, L0 = lepas_ditolak(A0)
    L0.to_csv(os.path.join(OUT, "lepas_penjaga.csv"), index=False)
    V0 = pasang(A0, V0)
    A, V, tanda, berkode, saja, berubah = perbarui_kunci(A0, V0, hal)
    A0, V0 = A, pasang(A, V)                          # pembanding: kunci yang sama, tanpa memperhatikan batas ukuran
    lama = (A0.assign(batas=""), tabel_konsep(A0, C0, V0, berubah), V0, hal)
    A, campur = pisahkan_batas(A, V)
    berubah |= campur
    V = pasang(A, V)
    V.loc[saja, ["tarif_id", "dokumen_id", "nama_asli", "harga"]].to_csv(os.path.join(OUT, "kode_item_dibuang.csv"), index=False)
    _DATA.update(lama=lama, baru=(A, tabel_konsep(A, C0, V, berubah), V, hal))
    with mp.Pool(2) as pool:
        (peta0, _, _), (peta, C, log) = pool.map(_tugas, ["lama", "baru"], chunksize=1)
    L = pd.DataFrame(log)
    L.to_csv(os.path.join(OUT, "penggabungan_ejaan.csv.gz"), index=False)

    A["konsep_id_v2"] = A.konsep_id.map(peta).fillna(A.konsep_id)
    V["konsep_id_v2"] = V.konsep_id.map(peta).fillna(V.konsep_id)
    A.to_csv(os.path.join(OUT, "anggota_v2.csv.gz"), index=False)
    V.to_csv(os.path.join(OUT, "varian_v2.csv.gz"), index=False)
    C2 = C.assign(konsep_id_v2=C.konsep_id.map(peta)).groupby("konsep_id_v2").agg(
        nama_baku=("nama_baku", "first"), nama_tampil=("nama_tampil", "first"), kategori=("kategori", "first"),
        n_konsep_v1=("konsep_id", "size"), n_kunci=("n_kunci", "sum"), n_baris=("n_baris", "sum"),
        alias=("alias", lambda s: " ;; ".join(s))).reset_index()
    C2["n_rs"] = C2.konsep_id_v2.map(V.dropna(subset=["konsep_id_v2"]).groupby("konsep_id_v2").rs_id.nunique())
    C2["nama_tampil_asli"] = C2.nama_tampil
    C2["nama_tampil"] = C2.nama_tampil.map(bersihkan_tampil)
    C2["nama_baku"] = C2.nama_baku.map(bersihkan_tampil)
    assert set(V.konsep_id_v2.dropna()) == set(C2.konsep_id_v2) and not A[A.skor_tempel.isna()].konsep_id.duplicated().any()
    C2.sort_values("n_baris", ascending=False).to_csv(os.path.join(OUT, "konsep_v2.csv.gz"), index=False)

    # konsep v1.2 yang pecah karena batas ukuran; yang batasnya seragam tidak boleh pecah
    B = pd.DataFrame(dict(konsep_v12=V0.konsep_id.map(peta0).fillna(V0.konsep_id), konsep_id_v2=V.konsep_id_v2, kunci=V.kunci, rs_id=V.rs_id))
    B = B.dropna(subset=["kunci"]).assign(batas=lambda x: x.kunci.map(dict(zip(A.kunci, A.batas))))
    pecah = B.groupby("konsep_v12").konsep_id_v2.nunique()
    pecah = B[B.konsep_v12.isin(pecah.index[pecah > 1])]
    P = pecah.groupby(["konsep_v12", "konsep_id_v2", "batas"]).agg(n_rs=("rs_id", "nunique"), n_baris=("rs_id", "size")).reset_index()
    P["nama_tampil"] = P.konsep_id_v2.map(C2.set_index("konsep_id_v2").nama_tampil)
    P = P.sort_values(["konsep_v12", "n_rs", "n_baris"], ascending=[True, False, False], kind="stable")
    P.to_csv(os.path.join(OUT, "pisah_batas.csv"), index=False)
    assert (P.groupby("konsep_v12").batas.nunique() > 1).all(), "konsep yang batasnya seragam ikut pecah"
    cek = B.groupby("konsep_id_v2").batas.nunique()
    assert (cek == 1).all(), f"masih ada konsep yang mencampur batas: {list(cek.index[cek > 1][:5])}"
    assert not V[saja].konsep_id_v2.notna().any()
    pindah = B[~B.konsep_v12.isin(set(P.konsep_v12)) & (B.konsep_v12 != B.konsep_id_v2)]
    arah = lambda t: {x.lstrip("<>"): x[:len(x) - len(x.lstrip("<>"))] for x in t.split(";") if x}  # noqa: E731
    lawan = P.groupby("konsep_v12").batas.agg(lambda bs: any(a.get(n, t) != t for a in map(arah, bs) for b in map(arah, bs) for n, t in b.items()))
    ringkas = dict(pecah=P.konsep_v12.nunique(), lawan=int(lawan.sum()), jadi=P.konsep_id_v2.nunique(), baris=len(pecah),
                   pindah_konsep=pindah.konsep_v12.nunique(), pindah_baris=len(pindah), tanda=int(tanda.sum()), berkode=int(berkode.sum()), kode_saja=int(saja.sum()))
    print(ringkas, flush=True)

    # ukuran: v1, v1.2, v1.3
    V["nama_norm"] = V.nama_norm_v2
    V["konsep_v12"] = V0.konsep_id.map(peta0).fillna(V0.konsep_id)
    _DATA["V"] = V
    with mp.Pool(3) as pool:
        R = pd.DataFrame(pool.starmap(_ukur, [("konsep_id_v1", "nama baku v1"), ("konsep_v12", "tanpa pemisahan batas ukuran"),
                                              ("konsep_id_v2", "nama baku v1.4 (+ batas ukuran, kode item)")]))
    R.to_csv(os.path.join(OUT, "pengukuran_v2.csv"), index=False)

    # sampel tinjau: pasangan yang digabung, hanya nama dari dokumen pengembangan
    dev = set(pd.read_csv(os.path.join(ROOT, "pilot", "eval", "gold", "dokumen_dikecualikan.csv")).dokumen_id)
    boleh = set(V[V.dokumen_id.isin(dev)].kunci.dropna())
    L["aturan"] = np.select([L.dokumen_bersama > 0, L.dibersihkan, L.jenis_kunci == "ejaan mirip (vokal)", L.jenis_kunci == "tanpa spasi"],
                            ["muncul bersama di dokumen yang sama (harga sama atau tabel lain)", "pengisi/awalan/singkatan dibuang", "ejaan mirip (vokal)", "tanpa spasi"],
                            "ejaan sama")
    G = L[L.digabung & L.nama_a.isin(boleh) & L.nama_b.isin(boleh)]
    parts = [x.sample(min(12, len(x)), random_state=7) for _, x in G.groupby("aturan")]
    S = (pd.concat(parts) if parts else G)[["nama_a", "nama_b", "aturan"]].sample(frac=1, random_state=7).head(60)
    ps, id_v2 = os.path.join(OUT, "sampel_tinjau_gabung_ejaan.csv"), dict(zip(A.kunci, A.konsep_id_v2))
    lama = pd.read_csv(ps) if os.path.exists(ps) else None
    if lama is not None and all(id_v2.get(a) is not None and id_v2.get(a) == id_v2.get(b) for a, b in zip(lama.nama_a, lama.nama_b)):
        S = lama                                     # lembar yang mungkin sedang dinilai tidak diacak ulang
    else:
        S.assign(sama_layanan="", catatan="").to_csv(ps, index=False)
    tol = L[~L.digabung].alasan_tolak.str.split(":").str[0].value_counts().to_dict() if len(L) else {}
    per_aturan = L[L.digabung].aturan.value_counts().to_dict()
    contoh = "\n\n".join("**" + a + "**\n\n" + G[G.aturan == a].head(8)[["nama_a", "nama_b"]].to_markdown(index=False)
                          for a in sorted(G.aturan.unique()))
    nd = set(C2.konsep_id_v2[C2.nama_tampil_asli.isin(set(V[V.dokumen_id.isin(dev)].nama_asli))])     # contoh hanya dari dokumen pengembangan
    Pd = P[P.konsep_id_v2.isin(nd) & P.konsep_v12.isin(lawan.index[lawan])].sort_values("n_rs", ascending=False)
    Pd = Pd[Pd.groupby("konsep_v12").konsep_id_v2.transform("nunique") > 1]
    tabel_pecah = "\n".join(f"- {' | '.join(f'{r.nama_tampil} ({r.n_rs} RS)' for r in P[P.konsep_v12.eq(k) & P.konsep_id_v2.isin(nd)].itertuples())}"
                            for k in Pd.konsep_v12.drop_duplicates().head(15))
    md = f"""# Nama baku v1.4: lepas anggota yang ditolak penjaga, lepas kode item, pisahkan batas ukuran, gabung konsep yang terpecah (HASIL AWAL)

Versi v1 (`out/`) tidak diubah; `gold_pasangan_v1.xlsx` tetap merujuk v1. Ketepatan penggabungan belum diukur:
`sampel_tinjau_gabung_ejaan.csv` ({len(S)} pasangan dari dokumen pengembangan) perlu dinilai manusia.

- Pasangan kandidat yang diperiksa: {len(L):,}; digabung: {int(L.digabung.sum()) if len(L) else 0:,}; ditolak: {tol}.
- Penggabungan per aturan (satu pasangan dihitung pada aturan pertama yang berlaku): {per_aturan}.
- Langkah 0: {len(L0):,} anggota ({int(L0.n_baris.sum()):,} baris, {L0.konsep_id_v1.nunique():,} konsep v1) dilepas karena ditolak
  penjaga terbaru terhadap pusatnya: {L0.alasan.str.split(':').str[0].value_counts().to_dict()}. Daftar: `lepas_penjaga.csv`.
- Konsep: v1 {len(C0):,} -> tanpa pemisahan batas {len(set(peta0.values())):,} -> v1.4 {C2.konsep_id_v2.nunique():,}; konsep terbesar: {int(C2.n_konsep_v1.max())} konsep v1.

## Kode item (baru di v1.4)
- {ringkas["berkode"]:,} baris namanya membawa kode item atau penomoran; kuncinya kini tanpa kode ("ppmpk90 kreatinin" -> "kreatinin").
- {ringkas["kode_saja"]:,} baris isinya kode saja dan tidak masuk graf (`kode_item_dibuang.csv`).

## Batas ukuran (v1.3)
"Angkat jahitan < 10" dan "Angkat jahitan > 10" adalah dua layanan. Sampai v1.2 tandanya dibuang saat nama dibandingkan.
- {ringkas["tanda"]:,} baris yang tandanya sudah hilang di kuncinya (≤ ≥ ˂ ˃, atau « » hasil OCR) diberi kunci baru dengan < atau >.
- {ringkas["pecah"]:,} konsep ({ringkas["baris"]:,} baris) dipecah karena batasnya. {ringkas["lawan"]:,} di antaranya berisi batas yang berlawanan; sisanya mencampur
  nama bertanda dengan nama tanpa tanda ("Amputasi > 1 jari" dan "Amputasi 1 jari") atau "> 10 cm" dengan "> 10 jahitan".
- Konsep lain tidak pecah. {ringkas["pindah_konsep"]:,} konsep ({ringkas["pindah_baris"]:,} baris) berganti id karena kini bersatu dengan pecahan yang batasnya sama.
- Daftar lengkap: `pisah_batas.csv`. Contoh (dokumen pengembangan):

{tabel_pecah}

## Ukuran (semua baris)
{R.to_markdown(index=False)}

## Contoh penggabungan per aturan (dokumen pengembangan)
{contoh}

Catatan: menjalankan ulang uji banding encoder dengan label v1.2 tidak bisa dipakai sebagai bukti perbaikan, karena
labelnya sendiri yang berubah. Bukti yang sah datang dari penilaian manusia.
"""
    open(os.path.join(OUT, "LAPORAN_v2.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
