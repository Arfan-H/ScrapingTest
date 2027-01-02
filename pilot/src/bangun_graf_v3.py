"""Knowledge graph v3 = graf v2 + lapisan KONSEP nama baku v1.4 (hasil awal).

Masukan (hanya dibaca): pilot/out/graf_v2/{nodes,edges}.csv.gz, pilot/out/dataset_v2/tarif_v2.csv.gz,
eksperimen/nama_baku/out_v2/{konsep_v2,varian_v2,anggota_v2}.csv.gz, eksperimen/nama_baku/out/tautan_kode.csv.gz.
Keluaran: pilot/out/graf_v3/ (graf v2 tidak diubah).

Tambahan terhadap v2:
- node `Konsep` (konsep nama baku v1.4): nama = nama_tampil; props nama_baku, kategori, n_rs, n_kunci, n_baris, dan batas bila
  namanya memuat batas ukuran ("<10"). "Angkat jahitan < 10" dan "> 10" adalah dua konsep.
- `ANGGOTA_KONSEP`  Layanan -> Konsep : baris tarif layanan itu yang masuk konsep (n_baris, penanda varian).
- `MENARIFKAN`      RS -> Konsep      : ringkasan per RS (n_baris, n_dokumen, harga min/median/maks untuk
                                        komponen total tanpa penanda varian); jalan pintas untuk membandingkan RS.
- `TAUTAN_KODE`     Konsep -> Kode    : tautan bertipe (atribut tipe = exact / broader / related) dari eksperimen nama baku; untuk konsep
                                        hasil gabungan, gabungan tautan konsep v1 penyusunnya (tipe terkuat dipertahankan). Konsep
                                        yang dipisah karena batas ukurannya mewarisi tautan konsep asalnya (diwarisi = true).
- `KATEGORI`        Konsep -> KategoriStd.
- node `Layanan` yang tandanya hilang di parser dipisah: "Perawatan Jenazah (Usia ≤ 12 Tahun)" dan "(Usia ≥ 12 Tahun)" dulu satu
  node "perawatan jenazah usia 12 tahun"; kini "... usia < 12 tahun" dan "... usia > 12 tahun". Kode item
  di nama dilepas ("ppmpk90 kreatinin" -> "kreatinin"), dan baris yang isinya kode saja ("NOJW04") tidak masuk graf (perbarui_layanan).
- Lapisan turunan (pilot/src/lapisan_turunan.py) diterapkan pada salinan baris sebelum relasi dibuat:
  - label kolom: "kolom k/n (judul tak terbaca)" diganti label dari judul kolom PDF;
  - kelas dari nama: kelas kamar yang nyasar ke nama layanan dipindah ke kolom kelas, dan barisnya masuk ke konsep
    layanannya ("Odontectomy Kelas 1" -> Odontectomy; "Kamar VIP" -> Akomodasi).
  Penggabungan konsep ini hanya di graf; data tabular tidak diubah.
- node `Paket` + `TERDIRI_DARI` Paket -> Konsep, `ADALAH_PAKET` Konsep -> Paket, `HARGA_PAKET` RS -> Paket (pilot/src/paket.py):
  nama layanan yang menggabungkan >= 2 tes laboratorium tunggal ("SGOT, SGPT") dan harga gabungannya per RS. HARGA_PAKET
  berisi harga paket di PDF apa adanya, atau jumlah harga item terpisah di RS yang menarifkan tes itu satu per satu,
  lengkap dengan rinciannya. Penggabungan ini HANYA di graf; data tabular tidak diberi baris jumlahan.
Konsep nama baku, tautan kode, USULAN_KODE, dan KANDIDAT_PADANAN adalah keluaran otomatis yang BELUM divalidasi.
Pemakaian: python -I pilot/src/bangun_graf_v3.py
"""
import json
import multiprocessing as mp
import os
import sys

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
import lapisan_turunan  # noqa: E402
import paket as paket_mod  # noqa: E402
from gabung_ejaan import bersihkan_tampil, hanya_kode, tanpa_kode, tarif_diganti  # noqa: E402
from batas_ukuran import kode_batas, tanda_baku  # noqa: E402  (eksperimen/nama_baku, lewat paket)
from normalize import norm_name  # noqa: E402

G2 = os.path.join(ROOT, "pilot", "out", "graf_v2")
DS2 = os.path.join(ROOT, "pilot", "out", "dataset_v2")
NB = os.path.join(ROOT, "eksperimen", "nama_baku")
OUT = os.path.join(ROOT, "pilot", "out", "graf_v3")
RANK = {"exact": 3, "broader": 2, "related": 1}
VERSI = "nama baku v1.4 (awal, belum divalidasi)"


def js(d):
    return json.dumps({k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in d.items()}, ensure_ascii=False,
                      default=lambda o: o.item() if hasattr(o, "item") else str(o))


def tautan_konsep(A, TK):
    """Tautan kode per konsep nama baku, lewat baris pusat konsep v1. Konsep yang dipisah karena batas ukurannya (id <konsep>-T<n>)
    mewarisi tautan konsep asalnya bila tidak punya sendiri: yang beda ukurannya, bukan tindakannya. -> TK + konsep_v2, diwarisi, rank"""
    pusat = A[A.skor_tempel.isna() & (A.konsep_id == A.konsep_id_v1)].drop_duplicates("konsep_id_v1")
    X = TK.assign(konsep_v2=TK.konsep_id.map(dict(zip(pusat.konsep_id_v1, pusat.konsep_id_v2))), diwarisi=False).dropna(subset=["konsep_v2"])
    P = A[A.konsep_id.str.fullmatch(r"K\d+-T\d+") & ~A.konsep_id_v2.isin(X.konsep_v2)][["konsep_id_v1", "konsep_id_v2"]].drop_duplicates()
    W = TK.merge(P, left_on="konsep_id", right_on="konsep_id_v1").rename(columns={"konsep_id_v2": "konsep_v2"}).assign(diwarisi=True)
    X = pd.concat([X, W[X.columns]], ignore_index=True)
    X["rank"] = X.relasi.map(RANK)
    return X.sort_values(["rank", "skor"], ascending=False).drop_duplicates(["konsep_v2", "kode_sistem", "kode"])


def perbarui_layanan(N, E, T):
    """Node Layanan diberi nama yang benar: tanda ≤ ≥ yang dibuang parser dipulihkan ("jahit luka < 5 cm"), dan kode item dilepas
    ("ppmpk90 kreatinin" -> "kreatinin | laboratorium"). Relasi tarifnya dipindah ke node itu (yang sudah ada, atau node baru dengan
    kategori, bagian, dan usulan kode dari node lama). Baris yang isinya kode saja dibuang dari graf. Node lama yang kosong dibuang
    bersama relasinya. T.layanan_kunci ikut diganti (kosong untuk kode saja). -> (N, E, T, ringkasan)"""
    T = T.copy()
    u = T.nama_asli.dropna().unique()
    diganti = T.tarif_id.isin(tarif_diganti())                  # namanya keliru; baris yang benar ada di lapisan nama pendek
    saja = T.nama_asli.isin({n for n in u if hanya_kode(n)}) | diganti
    tanda = T.nama_asli.isin({n for n in u if tanda_baku(n) != n and kode_batas(n)})
    nn = T.nama_norm.fillna("").astype(str)
    b = nn.copy()
    b[tanda] = [norm_name(tanda_baku(a)) for a in T.nama_asli[tanda]]
    b = b.map({x: tanpa_kode(x) for x in b.unique()})
    m = (b != nn) & ~saja & b.str.contains(r"[a-z].*[a-z]|\b[a-z]\d")
    konteks = T.bagian_kanonik.fillna("").where(lambda s: s != "", T.kategori_std.astype(str).str.lower())
    kunci = lambda x, k: x.where(x.str.count(r"[a-z]{2,}") > 2, x + " | " + k)  # noqa: E731
    cek = (~m) & T.layanan_kunci.notna()
    assert (kunci(nn[cek], konteks[cek]) == T.layanan_kunci[cek]).all(), "aturan layanan_kunci berbeda dari dataset v2"
    lama = T.layanan_kunci[m | saja].astype(str)
    baru = kunci(b[m], konteks[m])
    T["layanan_kunci"] = T.layanan_kunci.mask(saja)
    T.loc[m, "layanan_kunci"] = baru
    asal = dict(zip(baru, lama[m[m | saja]]))
    ke = dict(zip(T.tarif_id[m], "lay:" + baru)) | dict.fromkeys(T.tarif_id[saja], "")
    i = E.index[(E.relasi == "MENETAPKAN_TARIF") & E.target.isin(set("lay:" + lama))]
    E = E.copy()
    E.loc[i, "target"] = [ke.get(json.loads(p)["tarif_id"], t) for p, t in zip(E.props[i], E.target[i])]
    E = E[E.target != ""]
    hit = T[T.layanan_kunci.isin(set(baru) | set(lama))].groupby("layanan_kunci").agg(n_rs=("rs_id", "nunique"), n_baris=("tarif_id", "size"))
    prop = N[N.id.isin(set("lay:" + hit.index) | set("lay:" + lama))].set_index("id")
    nama = T[m].groupby("layanan_kunci").nama_asli.agg(lambda s: bersihkan_tampil(s.mode().iat[0]))
    node = []
    for k in sorted(set(baru) - {x[4:] for x in prop.index}):
        p = json.loads(prop.at["lay:" + asal[k], "props"])
        node.append((f"lay:{k}", "Layanan", nama[k], js({**p, "nama_norm": k.split(" | ")[0]})))
    buang = set("lay:" + lama) - set("lay:" + hit.index)
    sal = E[E.sumber.isin({"lay:" + asal[n[0][4:]] for n in node}) & E.relasi.isin(["KATEGORI", "DI_BAGIAN", "USULAN_KODE"])]
    per = {k: g for k, g in sal.groupby("sumber")}
    tambah = [per["lay:" + asal[n[0][4:]]].assign(sumber=n[0]) for n in node if "lay:" + asal[n[0][4:]] in per]
    E = pd.concat([E[~E.sumber.isin(buang) & ~E.target.isin(buang)]] + tambah, ignore_index=True)
    N = pd.concat([N[~N.id.isin(buang)], pd.DataFrame(node, columns=N.columns)], ignore_index=True)
    j = N.index[N.id.isin(set("lay:" + hit.index))]
    N.loc[j, "props"] = [js({**json.loads(p), "n_rs": int(hit.at[x[4:], "n_rs"]), "n_baris": int(hit.at[x[4:], "n_baris"])})
                         for x, p in zip(N.id[j], N.props[j])]
    return N, E, T, dict(baris=int(m.sum()), kode_saja=int((saja & ~diganti).sum()), diganti=int(diganti.sum()), lama=len(set(lama)), baru=len(node), dibuang=len(buang))


def hitung_paket(C):
    """Paket lab (paket.py) dari baris PDF teks; dijalankan di proses lain bersamaan dengan node dan relasi konsep."""
    V = pd.read_csv(os.path.join(NB, "out_v2", "varian_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "rs_id", "konsep_id_v2", "kunci", "nama_asli", "kelas", "komponen",
                             "varian", "penanda_varian", "harga"])
    A = pd.read_csv(os.path.join(NB, "out_v2", "anggota_v2.csv.gz"), usecols=["kunci", "konsep_id_v2"])
    T = pd.read_csv(os.path.join(DS2, "tarif_v2.csv.gz"), usecols=["tarif_id", "halaman", "judul_bagian"], low_memory=False)
    V = lapisan_turunan.terapkan(V).drop(columns=["catatan_turunan", "pindah_konsep"])
    return paket_mod.bangun(V, A, C, T)


def main():
    os.makedirs(OUT, exist_ok=True)
    N2 = pd.read_csv(os.path.join(G2, "nodes.csv.gz"), keep_default_na=False)
    E2 = pd.read_csv(os.path.join(G2, "edges.csv.gz"), keep_default_na=False)
    T = pd.read_csv(os.path.join(DS2, "tarif_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "rs_id", "layanan_kunci", "nama_asli", "nama_norm", "bagian_kanonik", "kategori_std"])
    n_tarif = int((E2.relasi == "MENETAPKAN_TARIF").sum())
    N2, E2, T, tanda = perbarui_layanan(N2, E2, T)
    assert int((E2.relasi == "MENETAPKAN_TARIF").sum()) >= n_tarif - tanda["kode_saja"] - tanda["diganti"]
    V = pd.read_csv(os.path.join(NB, "out_v2", "varian_v2.csv.gz"), low_memory=False,
                    usecols=["tarif_id", "dokumen_id", "rs_id", "konsep_id_v2", "kelas", "komponen", "varian", "penanda_varian", "harga"])
    V = lapisan_turunan.terapkan(V)
    C = pd.read_csv(os.path.join(NB, "out_v2", "konsep_v2.csv.gz"))
    pool = mp.Pool(1)
    paket = pool.apply_async(hitung_paket, (C,))
    A = pd.read_csv(os.path.join(NB, "out_v2", "anggota_v2.csv.gz"), usecols=["konsep_id", "konsep_id_v1", "konsep_id_v2", "skor_tempel", "batas"])
    batas = A.dropna(subset=["batas"]).drop_duplicates("konsep_id_v2").set_index("konsep_id_v2").batas
    pecah = pd.read_csv(os.path.join(NB, "out_v2", "pisah_batas.csv"))
    TK = pd.read_csv(os.path.join(NB, "out", "tautan_kode.csv.gz"))
    ids = set(N2.id)
    nodes, edges = [], []

    # Konsep
    for r in C.itertuples():
        nodes.append((f"konsep:{r.konsep_id_v2}", "Konsep", r.nama_tampil,
                      js(dict(nama_baku=r.nama_baku, kategori=r.kategori, n_rs=int(r.n_rs), n_kunci=int(r.n_kunci),
                              n_baris=int(r.n_baris), n_konsep_v1=int(r.n_konsep_v1), versi=VERSI,
                              **({"batas": batas[r.konsep_id_v2]} if r.konsep_id_v2 in batas.index else {})))))
        if f"kat:{r.kategori}" in ids:
            edges.append((f"konsep:{r.konsep_id_v2}", f"kat:{r.kategori}", "KATEGORI", "{}"))

    # Layanan -> Konsep (lewat baris tarif)
    X = V.dropna(subset=["konsep_id_v2"]).merge(T, on="tarif_id", how="inner")
    X = X[("lay:" + X.layanan_kunci.astype(str)).isin(ids)]
    g = X.groupby(["layanan_kunci", "konsep_id_v2"])
    agg = g.agg(n_baris=("tarif_id", "size"),
                penanda=("penanda_varian", lambda s: ";".join(sorted(set(";".join(s.dropna()).split(";")) - {""})))).reset_index()
    for r in agg.itertuples():
        edges.append((f"lay:{r.layanan_kunci}", f"konsep:{r.konsep_id_v2}", "ANGGOTA_KONSEP",
                      js(dict(n_baris=int(r.n_baris), penanda_varian=r.penanda or None))))

    # RS -> Konsep (ringkasan)
    Y = V.dropna(subset=["konsep_id_v2"])
    base = Y.groupby(["rs_id", "konsep_id_v2"]).agg(n_baris=("tarif_id", "size"), n_dokumen=("dokumen_id", "nunique"))
    H = Y[(Y.komponen == "total") & Y.varian.isna() & Y.penanda_varian.isna()]
    hp = H.groupby(["rs_id", "konsep_id_v2"]).harga.agg(["min", "median", "max"])
    R = base.join(hp, how="left").reset_index()
    for r in R.itertuples():
        if f"rs:{r.rs_id}" not in ids:
            continue
        p = dict(n_baris=int(r.n_baris), n_dokumen=int(r.n_dokumen))
        if not np.isnan(r.median):
            p.update(harga_min=int(r.min), harga_median=float(r.median), harga_maks=int(r.max))
        edges.append((f"rs:{r.rs_id}", f"konsep:{r.konsep_id_v2}", "MENARIFKAN", js(p)))

    # Konsep -> Kode (tautan bertipe)
    TK = tautan_konsep(A, TK)
    kode_ada = set(N2[N2.label == "Kode"].id)
    for r in TK.drop_duplicates(["kode_sistem", "kode"]).itertuples():
        cid = f"kode:{r.kode_sistem}:{r.kode}"
        if cid not in kode_ada:
            nodes.append((cid, "Kode", r.nama_kode, js(dict(sistem=r.kode_sistem, kode=str(r.kode)))))
    for r in TK.itertuples():
        edges.append((f"konsep:{r.konsep_v2}", f"kode:{r.kode_sistem}:{r.kode}", "TAUTAN_KODE",
                      js(dict(tipe=r.relasi, skor=float(r.skor), modifier=r.modifier if isinstance(r.modifier, str) else None,
                              status="usulan otomatis, belum divalidasi", **({"diwarisi": True} if r.diwarisi else {})))))

    # Paket (lapisan graf saja)
    PK, PP, PJ, PKon, pring = paket.get()
    pool.close()
    for r in PK.itertuples():
        nodes.append((f"paket:{r.paket_id}", "Paket", r.nama,
                      js(dict(isi=r.isi, n_rs_paket_pdf=r.n_rs_pdf, n_rs_jumlah_item=r.n_rs_jumlah, n_baris_pdf=r.n_baris_pdf,
                              n_ambigu=r.n_ambigu, aturan=paket_mod.ATURAN, status="otomatis, belum divalidasi"))))
        for i, c in enumerate(r.isi, start=1):
            edges.append((f"paket:{r.paket_id}", f"konsep:{c}", "TERDIRI_DARI", js(dict(urutan=i))))
    for r in PKon.itertuples():
        edges.append((f"konsep:{r.konsep_id_v2}", f"paket:{r.paket_id}", "ADALAH_PAKET",
                      js(dict(n_baris=int(r.n_baris), porsi_baris_konsep=float(r.porsi)))))
    pdf = (PP.groupby(["paket_id", "rs_id", "dokumen_id", "kelas", "harga"], dropna=False)
           .agg(tarif_id=("tarif_id", list), halaman=("halaman", lambda s: sorted({int(x) for x in s.dropna()})),
                nama_asli=("nama_asli", "first"), per_item=("per_item", "any")).reset_index())
    n_tes = dict(zip(PK.paket_id, PK.isi.map(len)))
    n_hp = 0
    for r in pdf.itertuples():
        if f"rs:{r.rs_id}" not in ids:
            continue
        cat = "harga tercantum untuk nama paket di PDF"
        if r.per_item:
            cat += ("; harga hampir sama dengan satu item: bisa harga per item, atau satu pemeriksaan yang sudah mencakup "
                    "semuanya; cek PDF")
        p = dict(sumber="paket di PDF", dokumen_id=r.dokumen_id, kelas=r.kelas, harga=int(r.harga), nama_asli=r.nama_asli,
                 halaman=r.halaman, tarif_id=r.tarif_id, dugaan_per_item=bool(r.per_item), catatan=cat)
        if r.per_item:          # tafsiran kedua: harga itu berlaku untuk tiap tes
            p["harga_bila_per_item"] = int(r.harga) * n_tes[r.paket_id]
        edges.append((f"rs:{r.rs_id}", f"paket:{r.paket_id}", "HARGA_PAKET", js(p)))
        n_hp += 1
    for r in PJ.itertuples():
        if f"rs:{r.rs_id}" not in ids:
            continue
        edges.append((f"rs:{r.rs_id}", f"paket:{r.paket_id}", "HARGA_PAKET",
                      js(dict(sumber="jumlah item terpisah", dokumen_id=r.dokumen_id, kelas=r.kelas,
                              judul_tabel=r.judul if isinstance(r.judul, str) else None, harga=int(r.harga),
                              rincian=r.rincian, catatan="dijumlahkan dari item terpisah: " + r.catatan,
                              rs_juga_punya_harga_paket=bool(r.juga_ada_pdf)))))
        n_hp += 1

    N = pd.concat([N2, pd.DataFrame(nodes, columns=N2.columns)]).drop_duplicates("id")
    E = pd.concat([E2, pd.DataFrame(edges, columns=E2.columns)], ignore_index=True)
    allid = set(N.id)
    dangling = int((~E.sumber.isin(allid) | ~E.target.isin(allid)).sum())
    assert dangling == 0, f"{dangling} relasi menunjuk node yang tidak ada"
    N.to_csv(os.path.join(OUT, "nodes.csv.gz"), index=False)
    E.to_csv(os.path.join(OUT, "edges.csv.gz"), index=False)

    nomor = pd.Series(np.arange(len(N)), index=N.id)
    a, b = nomor[E.sumber].to_numpy(), nomor[E.target].to_numpy()
    _, komp = connected_components(coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(len(N), len(N))), directed=False)
    wcc = np.bincount(komp)
    lay = N[N.label == "Layanan"].id
    lay_k = set(agg.layanan_kunci.map(lambda x: f"lay:{x}"))
    tarif_tot = int((E2.relasi == "MENETAPKAN_TARIF").sum())
    kon_rs = R.groupby("konsep_id_v2").rs_id.nunique()
    tk = TK.relasi.value_counts().to_dict()
    tks = TK.groupby(["kode_sistem", "relasi"]).size().unstack(fill_value=0)
    # contoh penelusuran: konsep dengan RS terbanyak
    top = C.sort_values("n_rs", ascending=False).head(10)[["konsep_id_v2", "nama_tampil", "kategori", "n_rs", "n_kunci"]]
    md = f"""# Knowledge graph v3 (semua peraturan + lapisan konsep nama baku)

Dibuat oleh `pilot/src/bangun_graf_v3.py`: graf v2 (`pilot/out/graf_v2/`, tidak diubah) ditambah lapisan **Konsep**
dari nama baku v1.4 (`eksperimen/nama_baku/out_v2/`). **Label: AWAL** -- konsep dan tautan kode belum divalidasi
(menunggu `gold_pasangan_v1.xlsx` dan gold set kode).

| | jumlah |
|---|---|
| node | {len(N):,} |
| relasi | {len(E):,} |
| komponen terhubung lemah | {len(wcc):,} (terbesar: {wcc.max():,} node) |

Node per label: {N.label.value_counts().to_dict()}

Relasi per jenis: {E.relasi.value_counts().to_dict()}

## Lapisan konsep
- Konsep: {len(C):,}; konsep yang ditarifkan di >= 2 RS: {int((kon_rs >= 2).sum()):,}; di >= 10 RS: {int((kon_rs >= 10).sum()):,}.
- Node Layanan yang terhubung ke konsep: {len(lay_k & set(lay)):,} dari {len(lay):,}; baris tarif yang masuk konsep:
  {int(agg.n_baris.sum()):,} dari {tarif_tot:,} relasi MENETAPKAN_TARIF.
- `MENARIFKAN` (RS -> Konsep): {len(R):,} pasangan RS-konsep; harga min/median/maks hanya dari komponen total tanpa
  penanda varian (kelas dicampur -- untuk perbandingan per kelas pakai relasi MENETAPKAN_TARIF).
- `TAUTAN_KODE`: {tk}. Konsep yang dilepas penjaga (id berakhiran -L<n>) belum punya tautan kode; konsep yang dipisah karena
  batas ukurannya mewarisi tautan konsep asalnya ({int(TK.diwarisi.sum()):,} relasi, `diwarisi` = true).
- Batas ukuran: {len(batas):,} konsep namanya memuat batas (props `batas`, misalnya "<10"). {pecah.konsep_v12.nunique():,} konsep yang dulu mencampur
  batas dipisah menjadi {pecah.konsep_id_v2.nunique():,} konsep, jadi "Angkat jahitan < 10" tidak lagi bersama "> 10".
- Nama node Layanan dibetulkan untuk {tanda["baris"]:,} baris (tanda ≤ ≥ dipulihkan, kode item dan penomoran dilepas): {tanda["lama"]:,} node lama
  menjadi {tanda["baru"]:,} node baru atau bergabung ke node yang sudah ada; {tanda["dibuang"]:,} node lama yang kosong dibuang.
- {tanda["kode_saja"]:,} baris yang isinya kode item saja tidak masuk graf (`eksperimen/nama_baku/out_v2/kode_item_dibuang.csv`).
- {tanda["diganti"]:,} baris yang namanya tertukar judul di atasnya digantikan baris di lapisan nama pendek (`pilot/out/nama_pendek/`).

{tks.to_markdown()}

## Lapisan turunan yang diterapkan
- Baris dengan kelas/kolom dari judul kolom PDF atau dari nama layanan: {int(V.catatan_turunan.notna().sum()):,}.
- Baris yang dipindah ke konsep layanannya karena kelasnya ada di nama layanan: {int(V.pindah_konsep.sum()):,}.

## Lapisan paket (hanya di graf)
Nama layanan yang menggabungkan >= 2 tes laboratorium tunggal, misalnya "SGOT, SGPT" atau "Fungsi Ginjal (Ureum,
Kreatinin, Asam Urat)". Dibuat oleh `pilot/src/paket.py`. Data tabular tidak diubah dan tidak diberi baris jumlahan.
- Node `Paket`: {len(PK):,} susunan tes. Relasi `TERDIRI_DARI` (Paket -> Konsep tes): {int(PK.isi.map(len).sum()):,}.
  `ADALAH_PAKET` (Konsep paket -> Paket): {len(PKon):,}.
- `HARGA_PAKET` (RS -> Paket): {n_hp:,} relasi.
  - Harga paket di PDF: {len(pdf):,} relasi dari {pring["baris_pdf"]:,} baris. {int(pdf.per_item.sum()):,} di antaranya
    ditandai "harga hampir sama dengan satu item" dan diberi tafsiran kedua `harga_bila_per_item` (harga x jumlah tes).
    Contoh nyata: PMK 94/2024 hlm. 83 menulis "SGOT, SGPT | per pemeriksaan | 40.000", yaitu harga per tes.
  - Jumlah item terpisah: {len(PJ):,} relasi, masing-masing dengan rincian per item (harga, halaman, tarif_id).
    {pring["ambigu"]:,} kombinasi dokumen-kelas dilewati karena satu tes punya lebih dari satu harga.
- Aturan: {paket_mod.ATURAN}.

{PK.head(15)[["paket_id", "nama", "n_rs_pdf", "n_rs_jumlah"]].rename(columns=dict(n_rs_pdf="RS harga paket di PDF", n_rs_jumlah="RS dijumlahkan dari item terpisah")).to_markdown(index=False)}

## 10 konsep dengan RS terbanyak
{top.to_markdown(index=False)}

## Contoh penelusuran
```python
import sys; sys.path.insert(0, "pilot/src")
from bangun_graf_v2 import muat_graf
G = muat_graf("pilot/out/graf_v3")
k = "konsep:K000003"                                   # EKG
rs = [(u, d) for u, _, d in G.in_edges(k, data=True) if d.get("relasi") == "MENARIFKAN"]   # semua RS + ringkasan harga
nama = [u for u, _, d in G.in_edges(k, data=True) if d.get("relasi") == "ANGGOTA_KONSEP"]   # nama layanan anggota
kode = [(v, d["tipe"], d["skor"]) for _, v, d in G.out_edges(k, data=True) if d.get("relasi") == "TAUTAN_KODE"]
```
(jenis relasi ada di atribut `relasi`; tipe tautan kode exact/broader/related di atribut `tipe`.)

Catatan: `USULAN_KODE` (per Layanan) dan `KANDIDAT_PADANAN` dari v2 tetap ada; untuk menghubungkan layanan antar-RS
pakai `ANGGOTA_KONSEP` (konsep nama baku) -- tetap keluaran otomatis sampai gold pasangan dinilai.
"""
    open(os.path.join(OUT, "RINGKASAN_graf_v3.md"), "w", encoding="utf-8").write(md)
    print(md)


if __name__ == "__main__":
    main()
