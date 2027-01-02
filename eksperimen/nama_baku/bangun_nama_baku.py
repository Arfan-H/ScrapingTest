"""EKSPERIMEN: nama baku per layanan + tautan antar-RS (model bintang, lapis konsep + lapis varian).

Rencana: /root/.claude/plans/async-bubbling-owl.md (disetujui Arfan). Terpisah dari pipeline utama: hanya MEMBACA
pilot/out/dataset_v2/tarif_v2.csv.gz, pilot/out/pemetaan/v2/pemetaan_kode_v2.csv.gz, dan menulis ke
eksperimen/nama_baku/out/. Parser beku, tarif.csv.gz, dan gold set ekstraksi tidak disentuh.

Langkah:
1. nama_norm_v2: normalisasi berkonteks (normalisasi.py; SC/DC), kategori_std dihitung ulang untuk baris yang berubah.
2. Lapis konsep vs varian: penanda varian (cito, elektif, luar jam, WNA, ...) dilepas dari nama konsep dan disimpan
   sebagai atribut; nama radiologi tanpa modalitas di bagian CT/MRI/USG diberi modalitasnya; nama GENERIK
   (kecil/sedang/besar, visite, dokter umum, ...) digabung bagiannya. Daftar generik ditulis untuk ditinjau.
3. Kandidat: 10 tetangga terdekat embedding e5 (kueri = nama + kamus v3), semua kategori (blok lunak).
4. Skor = 0,6 x kosinus e5 + 0,4 x kosinus TF-IDF huruf - 0,05 bila kategori beda - 0,03 bila harga relatif dalam RS
   sangat beda (|selisih log| > 1,5) + 0,03 bila sama-sama LOINC kuat dengan kode sama. Penjaga (tolak keras): angka
   beda, kata kontras, kata satu sisi, GTT/Gamma GT, muncul bersama di dokumen yang sama (dengan pusat ATAU anggota
   lain konsep itu).
5. Model bintang: kunci diproses dari yang dipakai paling banyak RS; menempel ke PUSAT terbaik bila skor >= AMBANG dan
   lolos penjaga; tidak pernah menempel ke anggota (tanpa rantai); selain itu menjadi pusat baru ("tidak ada padanan").
6. Nama baku: anggota dengan RS terbanyak, kata paling bersih (kosakata_tarif), lalu terpendek; lainnya alias.
7. Tautan kode bertipe per konsep (LOINC exact/related; ICD-9-CM broader/exact/related) + modifier, dari pemetaan v2.
Ukuran sama dengan eksperimen acuan_normalisasi (cakupan baris, median per RS, tabrakan, % beda harga).

Bobot dan AMBANG ditetapkan di depan (SEMENTARA); dikalibrasi nanti dengan gold set pasangan.
Pemakaian: E5_DIR=<folder model> python -I eksperimen/nama_baku/bangun_nama_baku.py <folder cache embedding>
"""
import os
import re
import sys

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize as l2

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "pilot", "src"))
sys.path.insert(0, os.path.join(ROOT, "eksperimen", "acuan_normalisasi"))
from normalisasi import norm_name_v2, std_category  # noqa: E402
from batas_ukuran import kode_batas  # noqa: E402
from kamus_alias import translate_v3  # noqa: E402
from petakan_kode_bpk import embed_store  # noqa: E402
import bangun_acuan as BA  # noqa: E402

OUT = os.path.join(HERE, "out")
DS2 = os.path.join(ROOT, "pilot", "out", "dataset_v2", "tarif_v2.csv.gz")
PM = os.path.join(ROOT, "pilot", "out", "pemetaan", "v2", "pemetaan_kode_v2.csv.gz")
VOCAB = {w.strip() for w in open(os.path.join(ROOT, "pilot", "config", "kosakata_tarif.txt"), encoding="utf-8")
         if w.strip() and not w.startswith("#")}
AMBANG, W_E5, W_TF, PEN_KAT, PEN_HARGA, BON_LOINC = 0.90, 0.6, 0.4, 0.05, 0.03, 0.03
KNN = 10

VARIAN = [("cito", r"\bcito\b|\bemergen\w*|\bemergency\b|\bsegera\b"), ("elektif", r"\belektif\b|\belective\b|terencana"),
          ("luar_jam", r"luar jam|\bon ?call\b|\boncall\b|hari libur|\blibur\b|\bmalam\b"),
          ("wna", r"\bwna\b|warga negara asing|\basing\b"), ("eksekutif", r"eksekutif|executive|\bvip\b")]
GENERIK_KATA = set("""kecil sedang besar khusus canggih sederhana kompleks ringan berat minor mayor biasa tindakan operasi
pemeriksaan jasa sewa paket visite visit konsultasi konsul dokter dr umum spesialis sp perawat bidan askep asuhan
keperawatan perawatan pelayanan layanan administrasi adm kartu karcis i ii iii iv v a b c d golongan gol kelompok
kategori level tingkat lain lainnya dll""".split())
MODALITAS = {"ct scan": "ct scan", "mri": "mri", "usg": "ultrasonografi"}
RX_MODAL = re.compile(r"\bct\b|ct.?scan|\bmri\b|ultrasonografi|\busg\b|\bfoto\b|x.?ray|rontgen")
BERTENTANGAN_EXTRA = [{"gtt", "ggt", "gamma"}]
# tindakan tambahan: bila hanya ada di satu nama, itu layanan gabungan yang lain (SC + MOW bukan SC)
SATU_SISI_EXTRA = {"mow", "tubektomi", "sterilisasi", "steril", "ligasi", "miomektomi", "histerektomi", "kistektomi",
                   "apendektomi", "appendektomi"}


def bersih(nama):
    t = [w for w in re.findall(r"[a-z]{3,}", nama)]
    return sum(w in VOCAB for w in t) / len(t) if t else 0.0


def rapat(nama):
    """Rapatkan kata/frasa yang berulang berurutan ('elektrokardiografi elektrokardiografi' -> 'elektrokardiografi')."""
    s = re.sub(r"\b(\w+(?: \w+){0,3})(?: \1\b)+", r"\1", nama)
    return re.sub(r"\s+", " ", s).strip()


def lepas_varian(nama):
    nama = rapat(nama)
    tags = [lab for lab, rx in VARIAN if re.search(rx, nama)]
    s = nama
    for _, rx in VARIAN:
        s = re.sub(rx, " ", s)
    s = rapat(re.sub(r"\s+", " ", re.sub(r"(?:^|\s)[/\-.]+(?=\s|$)", " ", s)).strip(" /-."))
    if len(re.sub(r"[^a-z]", "", s)) < 3:
        return nama, ";".join(tags)
    return s, ";".join(tags)


def generik(nama):
    toks = re.findall(r"[a-z0-9]+", nama)
    return bool(toks) and all(t in GENERIK_KATA or t.isdigit() for t in toks)


def kunci_nama(nama_norm_v2, bagian, kategori):
    """Kunci konsep untuk satu nama (aturan langkah 2): penanda varian dilepas, modalitas ditambahkan, nama generik berkonteks."""
    k = lepas_varian(nama_norm_v2)[0]
    if bagian in MODALITAS and not RX_MODAL.search(k):
        k = MODALITAS[bagian] + " " + k
    if len(re.sub(r"[^a-z]", "", k)) < 3:
        return ""
    return k + " | " + (bagian or kategori.lower()) if generik(k) else k


ANALIT = set("""na k cl ca mg fe p zn cu igg igm iga ige urine serum plasma feses darah sputum csf hbsag hbeag ns1 t3 t4
ft3 ft4 tsh ldl hdl vldl sgot sgpt""".split())


# 'lat' = lateral (posisi foto) KECUALI dalam konteks lain yang ditemukan di data: latihan (rehab medik),
# latissimus (flap), 'alat' terpotong OCR (dialisis).
LAT_BUKAN_LATERAL = re.compile(r"\b(?:fisik|aktivitas|tens|mwd|irr|latihan|s[ck]oliosis|ndt|pnf|dialisis|flap|"
                               r"isimusdorsi|latissimus|dorsi|capo)\b")


def seragam(s):
    """Seragamkan token sebelum dibandingkan: 'ig g'/'lg m' -> igg/igm, urin -> urine, 'ci' (OCR) -> cl,
    'lat' -> lateral (kecuali konteks latihan/latissimus/alat)."""
    s = re.sub(r"\b[il]g ?([gmade])\b", r"ig\1", s)
    s = re.sub(r"\burin\b", "urine", s)
    if not LAT_BUKAN_LATERAL.search(s):
        s = re.sub(r"\blat\b", "lateral", s)
    return re.sub(r"\bci\b", "cl", s)


def tolak(a, b):
    a, b = seragam(a), seragam(b)
    ta, tb = BA.toks(a), BA.toks(b)
    one = ((ta - tb) | (tb - ta)) & ANALIT
    if one:
        return "analit/spesimen satu sisi: " + "/".join(sorted(one))
    r = BA.bertentangan(a, b)
    if r:
        return r
    one = ((ta - tb) | (tb - ta)) & SATU_SISI_EXTRA
    if one:
        return "kata satu sisi: " + "/".join(sorted(one))
    ta, tb = BA.toks(a), BA.toks(b)
    for g in BERTENTANGAN_EXTRA:
        if (ta & g) != (tb & g) and ((ta - tb) & g or (tb - ta) & g):
            return "kata kontras: " + "/".join(sorted(((ta - tb) | (tb - ta)) & g))
    ba, bb = kode_batas(a), kode_batas(b)
    if ba != bb:
        return f"batas ukuran berbeda: {ba or 'tanpa batas'} / {bb or 'tanpa batas'}"
    return ""


def main(cache):
    os.makedirs(OUT, exist_ok=True)
    T = pd.read_csv(DS2, low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "rs_id", "nama_asli", "nama_norm", "kategori_asli", "judul_bersih",
                             "kategori_std", "bagian_kanonik", "kelas", "komponen", "varian", "jenis_rawat", "satuan",
                             "termasuk_bhp", "harga", "layanan_kunci"])
    T["nama_norm"] = T.nama_norm.fillna("")

    # ---- 1. normalisasi berkonteks ----
    m = T.nama_norm.str.contains(r"\bsectio caesarea\b|\bdower kateter\b|(?:^|\s)(?:sc|dc)(?:\s|$)") | \
        T.nama_asli.fillna("").str.lower().str.contains(r"(?:^|[^a-z])(?:sc|dc)(?:$|[^a-z])")
    T["nama_norm_v2"], T["alasan_norm"] = T.nama_norm, ""
    res = [norm_name_v2(n, j) for n, j in zip(T.loc[m, "nama_asli"].fillna(""), T.loc[m, "judul_bersih"].fillna(""))]
    T.loc[m, "nama_norm_v2"] = [r[0] for r in res]
    T.loc[m, "alasan_norm"] = [r[1] for r in res]
    ch = T.nama_norm_v2 != T.nama_norm
    T["kategori_std_v2"] = T.kategori_std
    T.loc[ch, "kategori_std_v2"] = [std_category(k if isinstance(k, str) else "", n)
                                    for k, n in zip(T.loc[ch, "kategori_asli"], T.loc[ch, "nama_norm_v2"])]
    n_norm = dict(baris_berubah=int(ch.sum()), rs_berubah=int(T[ch].rs_id.nunique()),
                  kategori_berubah=int((T.kategori_std_v2 != T.kategori_std).sum()),
                  alasan=T[ch].alasan_norm.replace("", "ekspansi berkonteks").value_counts().to_dict())
    print("1) normalisasi:", n_norm, flush=True)

    # ---- 2. lapis konsep vs varian ----
    lv = T.nama_norm_v2.map(lepas_varian)
    T["nama_konsep"], T["penanda_varian"] = [x[0] for x in lv], [x[1] for x in lv]
    bag = T.bagian_kanonik.fillna("")
    nomod = ~T.nama_konsep.str.contains(RX_MODAL)
    for b, pref in MODALITAS.items():
        mm = (bag == b) & nomod
        T.loc[mm, "nama_konsep"] = pref + " " + T.loc[mm, "nama_konsep"]
    gen = T.nama_konsep.map(generik)
    ctx = np.where(bag != "", bag, T.kategori_std_v2.str.lower())
    ok = T.nama_konsep.str.replace(r"[^a-z]", "", regex=True).str.len() >= 3
    T["kunci"] = np.where(gen, T.nama_konsep + " | " + ctx, T.nama_konsep)
    T.loc[~ok, "kunci"] = ""
    T[gen & ok].groupby("nama_konsep").agg(n_baris=("tarif_id", "size"), n_rs=("rs_id", "nunique"),
                                         bagian=("kunci", lambda s: s.nunique())).sort_values("n_baris", ascending=False) \
        .to_csv(os.path.join(OUT, "daftar_generik_untuk_ditinjau.csv"))
    print(f"2) kunci unik: {T.kunci[T.kunci != ''].nunique():,} | nama generik: {T[gen].nama_konsep.nunique():,} "
          f"({gen.mean():.1%} baris)", flush=True)

    # ---- per kunci: ringkasan, dokumen, harga relatif, LOINC kuat ----
    L = T[T.kunci != ""]
    K = L.groupby("kunci").agg(nama=("nama_konsep", "first"), kategori=("kategori_std_v2", lambda s: s.mode().iat[0]),
                               judul=("judul_bersih", lambda s: s.fillna("").mode().iat[0]), n_rs=("rs_id", "nunique"),
                               n_baris=("tarif_id", "size")).reset_index()
    K["bersih"] = K.nama.map(bersih)
    K = K.sort_values(["n_rs", "bersih", "n_baris"], ascending=False).reset_index(drop=True)
    idx = {k: i for i, k in enumerate(K.kunci)}
    docs = L.groupby("kunci").dokumen_id.agg(frozenset)
    H = L[(L.komponen == "total") & L.varian.isna() & (L.harga > 0)].copy()
    H["lr"] = np.log(H.harga) - np.log(H.harga).groupby([H.rs_id, H.kategori_std_v2, H.kelas]).transform("median")
    ih = H.groupby("kunci").lr.median()
    M = pd.read_csv(PM, low_memory=False, usecols=["layanan_kunci", "kode_sistem", "usulan_top1", "keputusan"])
    lo = M[(M.kode_sistem == "LOINC") & (M.keputusan == "usulan_kuat")].set_index("layanan_kunci").usulan_top1.str.split(" | ", regex=False).str[0]
    kl = L.assign(lo=L.layanan_kunci.map(lo)).dropna(subset=["lo"]).groupby("kunci").lo.agg(lambda s: s.mode().iat[0])

    # ---- 3. kandidat: kNN embedding ----
    K["query"] = [re.sub(r"\s+", " ", f"{n} {translate_v3(n, j, k)[0]}").strip() for n, j, k in zip(K.nama, K.judul, K.kategori)]
    E = embed_store(list(K["query"]), cache).astype(np.float32)
    nb_i, nb_s = [], []
    for s in range(0, len(K), 250):  # potongan kecil: matriks 250 x n float32 + indeks, tanpa salinan
        S = E[s:s + 250] @ E.T
        S[np.arange(S.shape[0]), np.arange(s, s + S.shape[0])] = -1
        p = np.argpartition(S, -KNN, axis=1)[:, -KNN:]
        nb_i.append(p.astype(np.int32))
        nb_s.append(np.take_along_axis(S, p, 1))
        del S, p
    nb_i, nb_s = np.vstack(nb_i), np.vstack(nb_s)
    print("3) kandidat kNN selesai", flush=True)
    tf = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)).fit(K.nama)
    X = l2(tf.transform(K.nama))

    # ---- 4+5. skor, penjaga, model bintang ----
    kat = K.kategori.to_numpy()
    nama = K.nama.to_numpy()
    kunci = K.kunci.to_numpy()
    dl = [docs[k] for k in kunci]
    iha = K.kunci.map(ih).to_numpy(dtype=float)
    kla = K.kunci.map(kl).to_numpy(dtype=object)
    pusat = np.full(len(K), -1)           # indeks pusat konsep untuk tiap kunci
    skor_tempel = np.full(len(K), np.nan)
    doc_konsep = {}                       # pusat -> gabungan dokumen semua anggota
    log_tolak, log_bawah = [], []
    for i in range(len(K)):
        best, bj = -1.0, -1
        if " | " in kunci[i]:          # kunci generik (nama + bagian) tidak ditempel ke kunci lain
            pusat[i] = i
            doc_konsep[i] = dl[i]
            continue
        cand = [(j, e) for j, e in zip(nb_i[i], nb_s[i]) if pusat[j] == j and " | " not in kunci[j]]
        for j, e in cand:
            tfs = float(X[i].multiply(X[j]).sum())
            sc = W_E5 * float(e) + W_TF * tfs
            if kat[i] != kat[j]:
                sc -= PEN_KAT
            a, b = iha[i], iha[j]
            if not (np.isnan(a) or np.isnan(b)) and abs(a - b) > 1.5:
                sc -= PEN_HARGA
            la, lb = kla[i], kla[j]
            if isinstance(la, str) and la == lb:
                sc += BON_LOINC
            if sc < AMBANG - 0.05:
                continue
            why = tolak(nama[i].split(" | ")[0], nama[j].split(" | ")[0])
            if not why and dl[i] & doc_konsep[j]:
                why = "muncul bersama di dokumen yang sama"
            if why:
                log_tolak.append((kunci[i], kunci[j], round(sc, 4), why))
                continue
            if sc < AMBANG:
                log_bawah.append((kunci[i], kunci[j], round(sc, 4)))
            if sc > best:
                best, bj = sc, j
        if bj >= 0 and best >= AMBANG:
            pusat[i] = bj
            skor_tempel[i] = round(best, 4)
            doc_konsep[bj] = doc_konsep[bj] | dl[i]
        else:
            pusat[i] = i
            doc_konsep[i] = dl[i]
    K["pusat"] = pusat
    K["skor_tempel"] = skor_tempel
    K["konsep_id"] = ["K" + str(p).zfill(6) for p in pusat]
    print(f"5) konsep: {len(set(pusat)):,} dari {len(K):,} kunci | ditempel: {(pusat != np.arange(len(K))).sum():,}", flush=True)

    # ---- 6. nama baku ----
    g = K.groupby("konsep_id")
    nb = g.apply(lambda d: d.sort_values(["n_rs", "bersih", "nama"], ascending=[False, False, True],
                                         key=lambda c: c.str.len() if c.name == "nama" else c).nama.iat[0], include_groups=False)
    C = g.agg(n_kunci=("kunci", "size"), n_rs=("n_rs", "sum"), n_baris=("n_baris", "sum"),
              kategori=("kategori", lambda s: s.mode().iat[0]),
              alias=("kunci", lambda s: " ;; ".join(s))).reset_index()
    C["nama_baku"] = C.konsep_id.map(nb)
    tampil = L.groupby("nama_konsep").nama_asli.agg(lambda s: s.mode().iat[0])
    C["nama_tampil"] = C.nama_baku.str.split(" | ", regex=False).str[0].map(tampil)
    C["generik"] = C.nama_baku.map(generik)
    T["konsep_id"] = T.kunci.map(dict(zip(K.kunci, K.konsep_id))).fillna("")
    C["n_rs"] = C.konsep_id.map(T[T.konsep_id != ""].groupby("konsep_id").rs_id.nunique())

    # ---- 7. tautan kode bertipe per konsep (dari pemetaan v2) ----
    Ml = pd.read_csv(PM, low_memory=False, usecols=["layanan_kunci", "kode_sistem", "usulan_top1", "skor_akhir", "keputusan"])
    Ml = Ml[Ml.keputusan.isin(["usulan_kuat", "usulan_lemah"])]
    Z = T[T.konsep_id != ""][["konsep_id", "layanan_kunci", "nama_konsep"]].merge(Ml, on="layanan_kunci")
    Z = Z.groupby(["konsep_id", "kode_sistem", "usulan_top1"]).agg(n=("layanan_kunci", "size"), skor=("skor_akhir", "max"),
                                                                    kuat=("keputusan", lambda s: (s == "usulan_kuat").any()),
                                                                    nama=("nama_konsep", "first")).reset_index()
    Z = Z.sort_values("n", ascending=False).drop_duplicates(["konsep_id", "kode_sistem"])
    Z["kode"] = Z.usulan_top1.str.split(" | ", regex=False).str[0]
    Z["nama_kode"] = Z.usulan_top1.str.split(" | ", n=1, regex=False).str[1]
    Z["modifier"] = Z.nama.map(BA.modifier)
    resid = Z.nama_kode.fillna("").str.contains(BA.RESIDUAL)
    Z["relasi"] = np.select([(Z.kode_sistem == "LOINC") & Z.kuat, Z.kode_sistem == "LOINC", resid,
                             Z.kuat & (Z.modifier == ""), Z.kuat], ["exact", "related", "broader", "exact", "broader"],
                            default="related")
    Z[["konsep_id", "kode_sistem", "kode", "nama_kode", "relasi", "skor", "modifier"]].to_csv(
        os.path.join(OUT, "tautan_kode.csv.gz"), index=False)

    # ---- keluaran ----
    C[["konsep_id", "nama_baku", "nama_tampil", "kategori", "generik", "n_rs", "n_kunci", "n_baris", "alias"]].sort_values(
        "n_baris", ascending=False).to_csv(os.path.join(OUT, "konsep.csv.gz"), index=False)
    K.assign(nama_pusat=K.nama.to_numpy()[K.pusat]).rename(columns={"nama": "nama_konsep"})[
        ["kunci", "nama_konsep", "kategori", "n_rs", "n_baris", "konsep_id", "nama_pusat", "skor_tempel"]].to_csv(
        os.path.join(OUT, "anggota.csv.gz"), index=False)
    pd.DataFrame(log_tolak, columns=["kunci", "pusat", "skor", "alasan"]).to_csv(os.path.join(OUT, "ditolak_penjaga.csv.gz"), index=False)
    pd.DataFrame(log_bawah, columns=["kunci", "pusat", "skor"]).to_csv(os.path.join(OUT, "di_bawah_ambang.csv.gz"), index=False)
    T[["tarif_id", "dokumen_id", "rs_id", "konsep_id", "kunci", "nama_asli", "nama_norm_v2", "alasan_norm", "kategori_std_v2",
       "kelas", "komponen", "varian", "penanda_varian", "jenis_rawat", "satuan", "termasuk_bhp", "harga"]].to_csv(
        os.path.join(OUT, "varian.csv.gz"), index=False)

    # ---- ukuran ----
    T["nama_norm"] = T.nama_norm_v2          # tabrakan dihitung atas nama yang dinormalisasi v2
    T["id_nama"] = np.where(ok, T.nama_norm_v2, "")
    T["id_var"] = np.where(T.konsep_id != "", T.konsep_id + "|" + T.kelas.fillna("") + "|" + T.komponen.fillna("") + "|" +
                           T.penanda_varian.fillna(""), "")
    rows = [BA.ukur(T, "id_nama", nama="nama_norm_v2 saja"), BA.ukur(T, "kunci", nama="kunci (lepas varian + generik)"),
            BA.ukur(T, "konsep_id", nama="KONSEP model bintang"),
            BA.ukur(T, "id_var", nama="konsep + kelas + komponen + penanda varian")]
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(OUT, "pengukuran.csv"), index=False)
    size = C.n_kunci.describe()
    big = C.sort_values("n_kunci", ascending=False).head(10)[["nama_baku", "nama_tampil", "n_kunci", "n_rs", "n_baris"]]
    rej = pd.Series([w.split(":")[0] for *_, w in log_tolak]).value_counts().to_dict()
    md = f"""# Hasil eksperimen nama baku (model bintang, dua lapis)

Bobot dan ambang SEMENTARA (ambang {AMBANG}; e5 {W_E5}, TF-IDF {W_TF}; penalti kategori {PEN_KAT}, harga {PEN_HARGA};
bonus LOINC {BON_LOINC}). Ketepatan belum diukur: menunggu gold set pasangan (`gold_pasangan_v1.xlsx`).

## 1. Normalisasi berkonteks
{n_norm}

## 2-5. Konsep
- Kunci unik: {len(K):,}; konsep: {len(C):,}; kunci yang ditempel ke pusat lain: {int((K.pusat != np.arange(len(K))).sum()):,}.
- Ukuran konsep (jumlah kunci): median {size['50%']:.0f}, maks {int(size['max'])}; konsep >= 2 kunci: {int((C.n_kunci >= 2).sum()):,}.
- Penempelan ditolak penjaga (kandidat di sekitar ambang): {rej}.
- Nama generik digabung bagian: daftar untuk ditinjau di `daftar_generik_untuk_ditinjau.csv`.

Konsep terbesar:
{big.to_markdown(index=False)}

## Pengukuran (semua baris, {len(T):,})
{R.to_markdown(index=False)}

Catatan: tabrakan konsep = satu konsep tertaut ke >= 2 nama berbeda di satu dokumen. Model bintang menolak anggota
yang muncul bersama di dokumen yang sama, jadi tabrakan berasal dari kunci generik/lepas-varian yang sama.
"""
    open(os.path.join(OUT, "LAPORAN.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main(sys.argv[1])
