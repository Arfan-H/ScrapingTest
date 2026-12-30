"""Nama baku v1.2: gabungkan konsep yang terpecah karena varian ejaan, awalan kategori, singkatan, dan daftar ganda (awal).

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
Pemakaian: python -I eksperimen/nama_baku/gabung_ejaan.py
"""
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "acuan_normalisasi"))
from bangun_nama_baku import tolak  # noqa: E402
import bangun_acuan as BA  # noqa: E402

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


def _kode(t, posisi_tepi):
    if re.fullmatch(r"[a-z]{1,6}(?:\.[a-z]{1,6})*\.\d{2,4}", t):          # gm.68, kk.14, lb.lak.008
        return True
    if re.fullmatch(r"[a-z]{1,3}(?:-[0-9ivx]{1,4}){2,}", t):               # j-4-16-iii, u-3-11-0, n-1-12-1
        return True
    return posisi_tepi and bool(re.fullmatch(r"[a-z]{5,}\d{2,}", t))      # notht15, pdrdb102 (hanya di awal/akhir nama)


def buang_kode(toks):
    """Indeks kata yang dipertahankan setelah kode dan angka sisa parser dibuang (kata dalam huruf kecil).

    Dibuang: penomoran di awal ("1 4 .1 4 2 40", "a.", "iv."; angka sebelum satuan seperti "2 jam" tetap), kode bertitik,
    kode kasus berantai, kode huruf+angka panjang di awal/akhir, kode akhir tiga huruf ("lab-46", "fis-11"), dan harga
    yang terbawa di akhir ("215 000", "26-500", "247.00 0 r p"). Bila tak tersisa kata huruf >= 3, nama tidak diubah."""
    n = len(toks)
    keep = list(range(n))
    j = 0
    while j < n - 1 and (_penomoran(toks[j]) or (re.fullmatch(r"[ivx]+", toks[j]) and _penomoran(toks[j + 1]))):
        j += 1
    if j > 0 and j < n and toks[j] in SATUAN and re.search(r"\d", toks[j - 1]):
        j -= 1                                                            # "2 jam pp": angka sebelum satuan tetap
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
        return list(range(n))
    return keep


def bersihkan_tampil(s):
    """Nama tampil/nama baku tanpa kode dan angka sisa parser (huruf besar-kecil asli dipertahankan)."""
    if not isinstance(s, str):
        return s
    t = s.split()
    return " ".join(t[i] for i in buang_kode([w.lower() for w in t])) or s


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
    """Untuk uji unit: dua nama dianggap layanan yang sama oleh aturan v1.2 (tanpa cek dokumen)."""
    ia, ib = inti(a), inti(b)
    fa, fb = fon(ia), fon(ib)
    ok = cocok(fa, fb) or rapat_sama(ia, ib)
    return ok and not alasan_penjaga(ia, ib)


def lepas_ditolak(A, C, V):
    """Langkah 0: lepas anggota yang ditolak penjaga terbaru terhadap pusat konsepnya."""
    A = A.copy()
    A["konsep_id_v1"] = A.konsep_id
    pus = A[A.skor_tempel.isna()].set_index("konsep_id").kunci
    mem = A.skor_tempel.notna().to_numpy()
    why = np.array([""] * len(A), dtype=object)
    why[mem] = [tolak(k.split(" | ")[0], pus[c].split(" | ")[0]) for k, c in zip(A.kunci[mem], A.konsep_id[mem])]
    lepas = why != ""
    A.loc[lepas, "konsep_id"] = A.konsep_id[lepas] + "-L" + pd.Series(np.arange(lepas.sum()), index=A.index[lepas]).astype(str)
    A.loc[lepas, "skor_tempel"] = np.nan
    A.loc[lepas, "nama_konsep"] = A.kunci[lepas]
    L0 = A.loc[lepas, ["kunci", "konsep_id_v1", "konsep_id", "n_rs", "n_baris"]].assign(
        pusat_v1=A.konsep_id_v1[lepas].map(pus).to_numpy(), alasan=why[lepas])
    V = V.copy()
    V["konsep_id_v1"] = V.konsep_id
    V["konsep_id"] = V.kunci.map(A.set_index("kunci").konsep_id).fillna(V.konsep_id)
    st = A.groupby("konsep_id").agg(n_kunci=("kunci", "size"), n_baris=("n_baris", "sum"),
                                    alias=("kunci", lambda x: " ;; ".join(sorted(x)))).reset_index()
    baru = A[lepas].assign(nama_baku=A.kunci[lepas].str.split(" | ", regex=False).str[0], generik=False)
    baru["nama_tampil"] = baru.nama_baku
    info = pd.concat([C[["konsep_id", "nama_baku", "nama_tampil", "kategori", "generik"]],
                      baru[["konsep_id", "nama_baku", "nama_tampil", "kategori", "generik"]]])
    C = st.merge(info, on="konsep_id", how="left")
    C["n_rs"] = C.konsep_id.map(V.dropna(subset=["konsep_id"]).groupby("konsep_id").rs_id.nunique()).fillna(0).astype(int)
    return A, C, V, L0


def main():
    os.makedirs(OUT, exist_ok=True)
    A = pd.read_csv(os.path.join(IN, "anggota.csv.gz"))
    C = pd.read_csv(os.path.join(IN, "konsep.csv.gz"))
    V = pd.read_csv(os.path.join(IN, "varian.csv.gz"), low_memory=False)
    A, C, V, L0 = lepas_ditolak(A, C, V)
    L0.to_csv(os.path.join(OUT, "lepas_penjaga.csv"), index=False)
    # harga per (konsep, dokumen): untuk membedakan daftar ganda (harga sama) dari layanan lain di dokumen yang sama
    hal = pd.read_csv(os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz"), usecols=["tarif_id", "halaman"],
                      low_memory=False).set_index("tarif_id").halaman
    trip = {}
    for k, d, kl, km, h, pg in zip(V.konsep_id, V.dokumen_id, V.kelas.fillna(""), V.komponen.fillna(""), V.harga, V.tarif_id.map(hal)):
        if isinstance(k, str):
            e = trip.setdefault(k, {}).setdefault(d, [set(), set()])
            e[0].add(h)
            e[1].add(pg)
    pusat = A[A.skor_tempel.isna()].set_index("konsep_id").kunci            # kunci pusat per konsep
    C["pusat_kunci"] = C.konsep_id.map(pusat)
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
        for key, g in sub.groupby(kol, sort=False):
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
    C2.sort_values("n_baris", ascending=False).to_csv(os.path.join(OUT, "konsep_v2.csv.gz"), index=False)

    # ukuran: v1 vs v2
    V["nama_norm"] = V.nama_norm_v2
    rows = [BA.ukur(V, "konsep_id_v1", nama="nama baku v1"), BA.ukur(V, "konsep_id", nama="v1 + lepas anggota yang ditolak penjaga terbaru"),
            BA.ukur(V, "konsep_id_v2", nama="nama baku v1.2 (lepas + gabung)")]
    R = pd.DataFrame(rows)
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
    S.assign(sama_layanan="", catatan="").to_csv(os.path.join(OUT, "sampel_tinjau_gabung_ejaan.csv"), index=False)
    tol = L[~L.digabung].alasan_tolak.str.split(":").str[0].value_counts().to_dict() if len(L) else {}
    per_aturan = L[L.digabung].aturan.value_counts().to_dict()
    contoh = "\n\n".join("**" + a + "**\n\n" + G[G.aturan == a].head(8)[["nama_a", "nama_b"]].to_markdown(index=False)
                          for a in sorted(G.aturan.unique()))
    md = f"""# Nama baku v1.2: lepas anggota yang ditolak penjaga + gabung konsep yang terpecah (HASIL AWAL)

Versi v1 (`out/`) tidak diubah; `gold_pasangan_v1.xlsx` tetap merujuk v1. Ketepatan penggabungan belum diukur:
`sampel_tinjau_gabung_ejaan.csv` ({len(S)} pasangan dari dokumen pengembangan) perlu dinilai manusia.

- Pasangan kandidat yang diperiksa: {len(L):,}; digabung: {int(L.digabung.sum()) if len(L) else 0:,}; ditolak: {tol}.
- Penggabungan per aturan (satu pasangan dihitung pada aturan pertama yang berlaku): {per_aturan}.
- Langkah 0: {len(L0):,} anggota ({int(L0.n_baris.sum()):,} baris, {L0.konsep_id_v1.nunique():,} konsep v1) dilepas karena ditolak
  penjaga terbaru terhadap pusatnya: {L0.alasan.str.split(':').str[0].value_counts().to_dict()}. Daftar: `lepas_penjaga.csv`.
- Konsep: v1 {A.konsep_id_v1.nunique():,} -> setelah lepas {C.konsep_id.nunique():,} -> v1.2 {C2.konsep_id_v2.nunique():,}; konsep terbesar v1.2: {int(C2.n_konsep_v1.max())} konsep v1.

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
